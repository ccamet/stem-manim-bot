"""Draws the voiceless 'lesson' on top of rendered 3D frames: title, timed captions, pop-up badges, an equation
card, labels that follow objects on screen, a progress timeline and live graphs.

A scene's build() returns these in its info dict (all times in seconds):
  beats:    [{"t0", "t1", "style": "caption"|"badge"|"equation"|"end", "text", "sub"?}]
  labels:   [{"obj", "t0", "t1", "kind": "text"|"counter", "text"?, "rate"?, "dx"?, "dy"?, "color"?}]
            (counter shows floor(rate * t); positions come from output/tracks.json)
  timeline: {"t0", "t1", "length", "ticks": [[t, "label"], ...]}
  graph:    {"t0", "t1", "title", "series": [{"color": "#hex", "values": [...]}], "readout": {...}}
  readouts: [{"t0", "t1", "values": [one per frame], "fmt", "y", "x"?, "size"?, "color"?, "label"?,
              "highlight"?: {"value", "color"}}]  big live numbers with no box (minimal scenes)
  minimal:  true = title only during the intro (no compact title after it); "kicker" beats are short words
            with a soft shadow and no box.
Follow line and series (Caleb, Dec 22 2026, all channels): env SERIES_NO puts "UNIVERSE QUESTION #N" over the
intro question; env NEXT_UP ("How Do Spinning Circles Draw Pi?") shows one small line, no box, about halfway in
("NEXT QUESTION · FOLLOW" over the title), for ~2.2 s from info["follow_t"] (default 52% of the video), centred
on info["follow_y"] (default 740 px, under the top readouts and clear of the kickers at ~1500).
"""
import json
import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
HANDLE = os.environ.get("WATERMARK_TEXT") or "@visual..universe"  # channel handle (Caleb, Dec 21 2026)
# finish composes once without the handle and stamps one handle per copy (TikTok / YouTube) while encoding
if os.environ.get("STEM_HANDLE_OFF") == "1":
    HANDLE = ""
TOP_SAFE, BOTTOM_SAFE = 275, 265
FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/inter"]
_FONT_CACHE = {}


def font(weight, size):
    from PIL import ImageFont
    key = (weight, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    names = {"black": ["InterDisplay-Black.otf", "Inter-Black.otf"],
             "bold": ["InterDisplay-Bold.otf", "Inter-Bold.otf"],
             "semi": ["Inter-SemiBold.otf", "InterDisplay-SemiBold.otf", "Inter-Bold.otf"]}[weight]
    f = None
    for d in FONT_DIRS:
        for n in names:
            p = Path(d) / n
            if p.exists():
                f = ImageFont.truetype(str(p), size)
                break
        if f:
            break
    if f is None:
        dv = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        f = ImageFont.truetype(dv, size) if Path(dv).exists() else ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def hexrgb(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def wrap(draw, text, fnt, max_w):
    out = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            trial = (cur + " " + w).strip()
            if draw.textlength(trial, font=fnt) <= max_w or not cur:
                cur = trial
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out


def fade(t, t0, t1, fin=0.3, fout=0.3):
    if t < t0 or t > t1:
        return 0.0
    a = min(1.0, (t - t0) / fin) if fin > 0 else 1.0
    b = min(1.0, (t1 - t) / fout) if fout > 0 else 1.0
    a, b = max(0.0, a), max(0.0, b)
    return min(a, b)


def ease_out_back(x):
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def with_alpha(im, a):
    if a >= 0.999:
        return im
    r, g, b, al = im.split()
    al = al.point(lambda v: int(v * a))
    return Image.merge("RGBA", (r, g, b, al))


def text_block(lines, fnt, fill=(255, 255, 255, 255), pad=(34, 20), bg=(8, 12, 24, 200), radius=30,
               line_gap=1.18, stroke=0, stroke_fill=(0, 0, 0, 255)):
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    widths = [tmp.textlength(l, font=fnt) for l in lines]
    lh = int(fnt.size * line_gap)
    w = int(max(widths) + pad[0] * 2)
    h = int(lh * len(lines) + pad[1] * 2 - (lh - fnt.size) + 6)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if bg:
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=bg)
    y = pad[1] - 4
    for l, lw in zip(lines, widths):
        d.text(((w - lw) / 2, y), l, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        y += lh
    return im


class Composer:
    def __init__(self, plan, tracks):
        self.plan = plan
        self.info = plan["info"]
        self.fps = self.info["fps"]
        self.text = plan["text"]
        self.tracks = tracks or {}
        self.intro_end = float(self.info.get("intro_end", 3.6))
        d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))

        # big title card (intro) and compact title (rest of the video)
        self.scrim = self._scrim(820, 190)
        self.scrim_small = self._scrim(560, 150)
        tf = font("black", 80)
        lines = wrap(d, self.text["title"], tf, W - 140)
        if len(lines) > 2:
            tf = font("black", 66)
            lines = wrap(d, self.text["title"], tf, W - 120)
        self.big_title = text_block(lines, tf, bg=None, pad=(10, 6), stroke=0)
        hf = font("bold", 38)
        hook = self.text.get("hook", "").upper()
        self.hook = text_block([hook], hf, fill=(186, 230, 253, 255), bg=(56, 189, 248, 60), pad=(30, 14),
                               radius=32) if hook else None
        sf = font("black", 46)
        slines = wrap(d, self.text["title"], sf, W - 180)[:2]
        self.small_title = text_block(slines, sf, bg=None, pad=(8, 4))
        self.title_shadow = self.big_title.filter(ImageFilter.GaussianBlur(10))
        # hook-first scenes ("intro": "question"): no title card, just the question over the payoff shot
        self.question = None
        if self.info.get("intro") == "question":
            qf = font("black", 74)
            q = self.text["title"].strip()
            qlines = wrap(d, q, qf, W - 150)
            if len(qlines) > 2:
                qf = font("black", 62)
                qlines = wrap(d, q, qf, W - 130)
            self.question = self._shadowed(text_block(qlines, qf, bg=None, pad=(16, 8)), blur=14, alpha=0.95)

        # captions / badges / equation pre-rendered once
        self.beats = []
        for b in self.info.get("beats", []):
            style = b.get("style", "caption")
            if style == "caption":
                f = font("bold", 50)
                im = text_block(wrap(d, b["text"], f, W - 200), f, bg=(6, 10, 22, 205))
            elif style in ("badge", "end"):
                f = font("black", 92 if len(b["text"]) <= 14 else 76)
                big = text_block(wrap(d, b["text"], f, W - 120), f, bg=None, pad=(16, 8), stroke=8,
                                 fill=hexrgb(b.get("color", "#FDE047")), stroke_fill=(10, 10, 16, 255))
                if b.get("sub"):
                    sf2 = font("bold", 40)
                    sub = text_block(wrap(d, b["sub"], sf2, W - 220), sf2, bg=(6, 10, 22, 190), pad=(26, 14))
                    im = Image.new("RGBA", (max(big.width, sub.width), big.height + sub.height + 6), (0, 0, 0, 0))
                    im.alpha_composite(big, ((im.width - big.width) // 2, 0))
                    im.alpha_composite(sub, ((im.width - sub.width) // 2, big.height + 6))
                else:
                    im = big
            elif style == "kicker":
                f = font("black", 70 if len(b["text"]) <= 16 else 58)
                im = self._shadowed(text_block(wrap(d, b["text"], f, W - 160), f, bg=None, pad=(24, 14),
                                               fill=hexrgb(b.get("color", "#FFFFFF"))))
            elif style == "equation":
                im = self._equation(b.get("text") or (plan.get("meta") or {}).get("equation", ""))
            else:
                continue
            self.beats.append((b, style, im))
        self.timeline = self.info.get("timeline")
        self.graph = self.info.get("graph")
        self.labels = self.info.get("labels", [])
        self.minimal = bool(self.info.get("minimal"))
        self.handle = None
        if HANDLE.strip():
            hf = font("semi", 30)
            self.handle = with_alpha(self._shadowed(text_block([HANDLE.strip()], hf, bg=None, pad=(10, 4),
                                                               fill=(255, 255, 255, 255)), blur=6), 0.6)
        self.readouts = []
        for r in self.info.get("readouts", []):
            lab = None
            if r.get("label"):
                lf = font("bold", 34)
                lab = self._shadowed(text_block([r["label"]], lf, bg=None, pad=(14, 6),
                                                fill=(255, 255, 255, 190)), blur=6)
            self.readouts.append((r, lab, {}))
        self.label_font = font("bold", 28)
        self.series = None
        if os.environ.get("SERIES_NO", "").strip():
            sf3 = font("bold", 36)
            self.series = self._shadowed(text_block([f"UNIVERSE QUESTION #{os.environ['SERIES_NO'].strip()}"], sf3,
                                                    bg=None, pad=(12, 6), fill=hexrgb("#7DD3FC")), blur=8)
        self.follow = None
        nxt = os.environ.get("NEXT_UP", "").strip()
        if nxt:
            kf, tf2 = font("bold", 32), font("black", 42)
            top = text_block(["NEXT QUESTION \u00b7 FOLLOW"], kf, bg=None, pad=(10, 2), fill=hexrgb("#7DD3FC"))
            body = text_block(wrap(d, nxt, tf2, W - 180), tf2, bg=None, pad=(10, 2), fill=(255, 255, 255, 255))
            im = Image.new("RGBA", (max(top.width, body.width), top.height + body.height), (0, 0, 0, 0))
            im.alpha_composite(top, ((im.width - top.width) // 2, 0))
            im.alpha_composite(body, ((im.width - body.width) // 2, top.height))
            self.follow = self._shadowed(im, blur=8)
            dur = self.info.get("frames", 0) / self.fps
            self.follow_t = float(self.info.get("follow_t", 0.52 * dur))

    # ---------------------------------------------------------------- pieces
    def _scrim(self, height, top_alpha):
        g = Image.new("L", (1, height))
        for y in range(height):
            g.putpixel((0, y), int(top_alpha * (1 - y / height) ** 1.5))
        layer = Image.new("RGBA", (W, height), (2, 4, 10, 255))
        layer.putalpha(g.resize((W, height)))
        return layer

    @staticmethod
    def _shadowed(im, blur=10, alpha=0.85):
        """Text with a soft dark glow behind it so it reads on any background without a box."""
        pad = blur * 3
        out = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
        a = im.split()[3].point(lambda v: int(v * alpha))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 255))
        sh.putalpha(a)
        out.alpha_composite(sh, (pad, pad + 3))
        out = out.filter(ImageFilter.GaussianBlur(blur))
        out.alpha_composite(im, (pad, pad))
        return out

    def _draw_readouts(self, layer, t, fidx):
        for r, lab, cache in self.readouts:
            a = fade(t, r["t0"], r["t1"], 0.35, 0.35)
            if a <= 0:
                continue
            v = r["values"][min(len(r["values"]) - 1, fidx)]
            txt = r["fmt"].format(v)
            col = r.get("color", "#FFFFFF")
            hl = r.get("highlight")
            if hl and abs(float(v) - float(hl["value"])) < 1e-6:
                col = hl["color"]
            key = (txt, col)
            if key not in cache:
                f = font("black", int(r.get("size", 120)))
                cache[key] = self._shadowed(text_block([txt], f, bg=None, pad=(16, 4), fill=hexrgb(col)), blur=12)
            im = cache[key]
            cx = int(r.get("x", W // 2))
            y = int(r.get("y", TOP_SAFE + 40))
            if lab is not None:
                layer.alpha_composite(with_alpha(lab, a), (cx - lab.width // 2, y - 8))
                y += lab.height - 40
            layer.alpha_composite(with_alpha(im, a), (cx - im.width // 2, y))

    def _equation(self, eq):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import io
        matplotlib.rcParams["mathtext.fontset"] = "stix"
        fig = plt.figure(figsize=(9, 1.6), dpi=150)
        fig.patch.set_alpha(0)
        fig.text(0.5, 0.5, eq, fontsize=40, color="white", ha="center", va="center")
        buf = io.BytesIO()
        fig.savefig(buf, transparent=True, bbox_inches="tight", pad_inches=0.06, format="png")
        plt.close(fig)
        buf.seek(0)
        e = Image.open(buf).convert("RGBA")
        s = min(1.0, 820 / e.width, 140 / e.height)
        e = e.resize((max(1, int(e.width * s)), max(1, int(e.height * s))), Image.LANCZOS)
        card = Image.new("RGBA", (e.width + 80, e.height + 56), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle((0, 0, card.width - 1, card.height - 1), radius=28, fill=(6, 10, 22, 190),
                             outline=(255, 255, 255, 70), width=2)
        card.alpha_composite(e, (40, 28))
        return card

    def _draw_timeline(self, layer, t):
        tl = self.timeline
        a = fade(t, tl["t0"], tl["t1"], 0.4, 0.4)
        if a <= 0:
            return
        x0, x1, y = 150, W - 150, TOP_SAFE + 150
        L = float(tl["length"])
        p = max(0.0, min(1.0, t / L))
        im = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((x0, 40, x1, 52), radius=6, fill=(255, 255, 255, 60))
        d.rounded_rectangle((x0, 40, x0 + (x1 - x0) * p, 52), radius=6, fill=(56, 189, 248, 230))
        tf = font("bold", 26)
        for tt, lab in tl.get("ticks", []):
            x = x0 + (x1 - x0) * tt / L
            hit = t >= tt - 0.05
            d.ellipse((x - 9, 37, x + 9, 55), fill=(253, 224, 71, 255) if hit else (255, 255, 255, 140))
            lw = d.textlength(lab, font=tf)
            d.text((x - lw / 2, 62), lab, font=tf, fill=(255, 255, 255, 230 if hit else 140))
        sec = font("semi", 26)
        txt = f"{min(t, L):4.1f} s"
        d.text((x0, 2), txt, font=sec, fill=(255, 255, 255, 200))
        d.text((x1 - d.textlength(f"{L:g} s", font=sec), 2), f"{L:g} s", font=sec, fill=(255, 255, 255, 140))
        layer.alpha_composite(with_alpha(im, a), (0, y))

    def _draw_graph(self, layer, t, fidx):
        g = self.graph
        a = fade(t, g["t0"], g["t1"], 0.5, 0.5)
        if a <= 0:
            return
        gx, gy, gw, gh = g.get("rect", [90, 1040, 900, 330])
        im = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, gw - 1, gh - 1), radius=26, fill=(6, 10, 22, 190), outline=(255, 255, 255, 60),
                            width=2)
        tf = font("bold", 28)
        d.text((26, 16), g.get("title", ""), font=tf, fill=(255, 255, 255, 230))
        px0, py0, px1, py1 = 30, 64, gw - 30, gh - 26
        d.line((px0, (py0 + py1) / 2, px1, (py0 + py1) / 2), fill=(255, 255, 255, 40), width=2)
        series = g["series"]
        allv = [v for s in series for v in s["values"]]
        lo, hi = min(allv), max(allv)
        span = (hi - lo) or 1.0
        n = len(series[0]["values"])
        upto = max(1, min(n, fidx + 1))
        step = max(1, upto // 700)
        for s in series:
            vals = s["values"][:upto:step] + [s["values"][upto - 1]]
            pts = [(px0 + (px1 - px0) * (i * step if i < len(vals) - 1 else upto - 1) / max(1, n - 1),
                    py1 - (py1 - py0) * (v - lo) / span) for i, v in enumerate(vals)]
            if len(pts) > 1:
                d.line(pts, fill=hexrgb(s["color"]), width=5, joint="curve")
            x, y = pts[-1]
            d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(255, 255, 255, 255))
        ro = g.get("readout")
        if ro:
            v = ro["values"][min(len(ro["values"]) - 1, fidx)]
            txt = ro["fmt"].format(v)
            rw = d.textlength(txt, font=tf)
            d.text((gw - 26 - rw, 16), txt, font=tf, fill=hexrgb(ro.get("color", "#FDE047")))
        layer.alpha_composite(with_alpha(im, a), (gx, gy))

    def _draw_labels(self, layer, t, fidx):
        d = ImageDraw.Draw(layer)
        for lab in self.labels:
            a = fade(t, lab["t0"], lab["t1"], 0.35, 0.35)
            if a <= 0:
                continue
            tr = self.tracks.get(lab["obj"])
            if not tr:
                continue
            x, y, z = tr[min(len(tr) - 1, fidx)]
            if z <= 0:
                continue
            if lab.get("kind") == "counter":
                txt = str(int(math.floor(lab["rate"] * t + 1e-6)))
            else:
                txt = lab["text"]
            x += lab.get("dx", 0)
            y += lab.get("dy", -46)
            tw = d.textlength(txt, font=self.label_font)
            col = hexrgb(lab.get("color", "#FFFFFF"), int(255 * a))
            d.rounded_rectangle((x - tw / 2 - 12, y - 20, x + tw / 2 + 12, y + 20), radius=14,
                                fill=(6, 10, 22, int(200 * a)))
            d.text((x - tw / 2, y - 17), txt, font=self.label_font, fill=col)

    # ---------------------------------------------------------------- frame
    def frame(self, base, fidx):
        t = fidx / self.fps
        img = base.convert("RGBA")
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))

        # title: big during the intro, compact afterwards
        big_a = fade(t, -1, self.intro_end, 0.0, 0.45)
        small_a = fade(t, self.intro_end - 0.3, 1e9, 0.45, 0.0)
        if self.question is not None:
            if big_a > 0:
                layer.alpha_composite(with_alpha(self.question, big_a),
                                      ((W - self.question.width) // 2, TOP_SAFE + 70))
            if big_a > 0 and self.series is not None:
                layer.alpha_composite(with_alpha(self.series, big_a),
                                      ((W - self.series.width) // 2, TOP_SAFE + 70 - self.series.height - 4))
            big_a = 0.0
        if big_a > 0:
            layer.alpha_composite(with_alpha(self.scrim, big_a), (0, 0))
            x = (W - self.big_title.width) // 2
            layer.alpha_composite(with_alpha(self.title_shadow, 0.8 * big_a), (x, TOP_SAFE + 30))
            layer.alpha_composite(with_alpha(self.big_title, big_a), (x, TOP_SAFE + 22))
            if self.hook:
                layer.alpha_composite(with_alpha(self.hook, big_a),
                                      ((W - self.hook.width) // 2, TOP_SAFE + 36 + self.big_title.height))
        if small_a > 0 and not self.minimal:
            layer.alpha_composite(with_alpha(self.scrim_small, small_a), (0, 0))
            layer.alpha_composite(with_alpha(self.small_title, small_a),
                                  ((W - self.small_title.width) // 2, TOP_SAFE + 6))
        if self.timeline:
            self._draw_timeline(layer, t)
        if self.graph:
            self._draw_graph(layer, t, fidx)
        if self.labels:
            self._draw_labels(layer, t, fidx)
        if self.readouts:
            self._draw_readouts(layer, t, fidx)
        if self.handle is not None:
            layer.alpha_composite(self.handle, ((W - self.handle.width) // 2, H - BOTTOM_SAFE - 20 - self.handle.height))

        for b, style, im in self.beats:
            a = fade(t, b["t0"], b["t1"], 0.28, 0.28)
            if a <= 0:
                continue
            if style == "caption":
                rise = (1 - min(1.0, (t - b["t0"]) / 0.28)) * 24
                y = H - BOTTOM_SAFE - 40 - im.height + rise
                layer.alpha_composite(with_alpha(im, a), ((W - im.width) // 2, int(y)))
            elif style == "kicker":
                rise = (1 - min(1.0, (t - b["t0"]) / 0.3)) * 18
                y = b.get("y", 1500) - im.height / 2 + rise
                layer.alpha_composite(with_alpha(im, a), ((W - im.width) // 2, int(y)))
            elif style == "equation":
                y = H - BOTTOM_SAFE - 40 - 200 - im.height
                layer.alpha_composite(with_alpha(im, a), ((W - im.width) // 2, int(y)))
            else:  # badge / end: pop in with a little overshoot
                k = min(1.0, (t - b["t0"]) / 0.35)
                sc = 0.55 + 0.45 * ease_out_back(k)
                w, h = max(1, int(im.width * sc)), max(1, int(im.height * sc))
                pim = im.resize((w, h), Image.BILINEAR) if abs(sc - 1) > 0.01 else im
                cy = b.get("y", 760)
                layer.alpha_composite(with_alpha(pim, a), ((W - w) // 2, int(cy - h / 2)))
        if self.follow is not None:
            a = fade(t, self.follow_t, self.follow_t + 2.2, 0.3, 0.3)
            if a > 0:
                y = self.info.get("follow_y", 740) - self.follow.height / 2  # under the top readouts, clear of kickers
                layer.alpha_composite(with_alpha(self.follow, a), ((W - self.follow.width) // 2, int(y)))
        img.alpha_composite(layer)
        return img.convert("RGB")


# ------------------------------------------------------------------ multiprocessing helpers
_C = None


def _init(plan_path, tracks_path):
    global _C
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    tracks = json.loads(Path(tracks_path).read_text(encoding="utf-8")) if Path(tracks_path).exists() else {}
    _C = Composer(plan, tracks)


def _work(args):
    path, fidx = args
    base = Image.open(path).convert("RGB")
    if base.size != (W, H):
        base = base.resize((W, H), Image.LANCZOS)
    return _C.frame(base, fidx).tobytes()


def handle_layer(text, path):
    """A transparent full frame with just the channel handle, placed exactly where Composer draws it."""
    hf = font("semi", 30)
    h = with_alpha(Composer._shadowed(text_block([text.strip()], hf, bg=None, pad=(10, 4),
                                                 fill=(255, 255, 255, 255)), blur=6), 0.6)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer.alpha_composite(h, ((W - h.width) // 2, H - BOTTOM_SAFE - 20 - h.height))
    layer.save(path)
    return path

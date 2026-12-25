"""Send the finished STEM video to Discord, then the caption as its own message (easy to copy).

Discord webhooks only take ~10 MB files, and a 64 s full-quality video is ~35 MB. So:
  - the full-quality MP4 is attached to a GitHub release (public link, downloadable on a phone), and
  - Discord gets a smaller preview (two-pass encode to fit), plus the full-quality link.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import requests

LIMIT = 9_500_000  # bytes; stay under Discord's 10 MB webhook limit
webhook = os.environ["DISCORD_WEBHOOK_URL"]
out = Path(os.environ.get("STEM_OUTPUT", "output")).resolve()
mp4 = out / "stem_episode.mp4"
caption = (out / "caption.txt").read_text(encoding="utf-8").strip() if (out / "caption.txt").exists() else ""
title = (out / "title.txt").read_text(encoding="utf-8").strip() if (out / "title.txt").exists() else "New STEM video"
plan = json.loads((out / "plan.json").read_text(encoding="utf-8")) if (out / "plan.json").exists() else {}
info = plan.get("info", {})
secs = info.get("frames", 0) / max(1, info.get("fps", 24)) if info else 0
manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
when = "Made on request: post it whenever you're ready." if manual else "Post it any time today."


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or secs or 60)


def full_quality_link(src=None, suffix=""):
    """Upload a full-quality MP4 to the run's GitHub release and return its download URL (or '')."""
    src = src or mp4
    repo, run = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("SOURCE_RUN_ID") or os.environ.get("GITHUB_RUN_ID")
    if not (repo and run and os.environ.get("GH_TOKEN")):
        return ""
    tag = f"stem-{run}"
    name = "".join(c if c.isalnum() else "-" for c in title).strip("-")[:60] or "stem-video"
    asset = out / f"{name}{os.environ.get('ASSET_SUFFIX', '')}{suffix}.mp4"
    asset.write_bytes(src.read_bytes())
    r = subprocess.run(["gh", "release", "view", tag, "-R", repo], capture_output=True, text=True)
    if r.returncode != 0:
        subprocess.run(["gh", "release", "create", tag, str(asset), "-R", repo, "--title", title,
                        "--notes", caption or title], check=True)
    else:
        subprocess.run(["gh", "release", "upload", tag, str(asset), "-R", repo, "--clobber"], check=True)
    return f"https://github.com/{repo}/releases/download/{tag}/{asset.name}"


def preview_copy():
    """Two-pass encode that fits under the Discord limit."""
    dur = duration(mp4)
    total_kbps = int(LIMIT * 8 / 1000 / dur * 0.94)
    v_kbps = max(400, total_kbps - 96)
    prev = out / "stem_preview.mp4"
    common = ["-c:v", "libx264", "-preset", "medium", "-b:v", f"{v_kbps}k", "-pix_fmt", "yuv420p"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), *common, "-pass", "1", "-an", "-f", "mp4",
                    os.devnull], check=True, cwd=str(out))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4), *common, "-pass", "2", "-c:a", "aac",
                    "-b:a", "96k", "-movflags", "+faststart", str(prev)], check=True, cwd=str(out))
    return prev


# one copy per channel, each with its own handle (copies.json from finish; older runs have only the TikTok copy)
copies = json.loads((out / "copies.json").read_text(encoding="utf-8")) if (out / "copies.json").exists() else \
    [{"file": mp4.name, "handle": ""}]
yt = next((c for c in copies if c["file"] == "stem_youtube.mp4" and (out / c["file"]).exists()), None)
size = mp4.stat().st_size
link = full_quality_link() if (size > LIMIT or yt) else ""
yt_link = full_quality_link(out / yt["file"], "-YouTube") if yt else ""
send = preview_copy() if size > LIMIT else mp4
lines = [f"🧪 **{title}**",
         f"{plan.get('scene', '')} · {duration(mp4):.0f}s · 1080x1920 Cycles render",
         when]
if link:
    tag = f" ({copies[0]['handle']})" if copies[0].get("handle") else ""
    lines.append(f"⬇️ TikTok copy{tag}, full quality ({size / 1e6:.0f} MB): {link}")
if yt_link:
    lines.append(f"▶️ YouTube copy ({yt['handle']}), full quality: {yt_link}")
if send is not mp4:
    lines.append("(The video below is a smaller preview of the TikTok copy so it fits in Discord.)")
# where it's going (Caleb, Dec 22 2026): accounts from the copies' handles, plus the planned slot if known
handles = {c["file"]: c.get("handle", "") for c in copies}
dest = []
if yt and handles.get("stem_youtube.mp4"):
    dest.append(f"YouTube {handles['stem_youtube.mp4']}")
if handles.get(mp4.name):
    dest.append(f"TikTok {handles[mp4.name]}")
if dest:
    slot = os.environ.get("POST_AT", "").strip()
    lines.append(f"📅 Posting to {' and '.join(dest)}{', ' + slot if slot else ''}. Tell Claude if you want to stop it.")
lines.append("Caption is in the next message 👇")
with send.open("rb") as f:
    r = requests.post(webhook, data={"content": "\n".join(lines)}, files={"file": (send.name, f, "video/mp4")},
                      timeout=300)
if r.status_code >= 300:
    print(r.status_code, r.text[:500])
    sys.exit(1)
if caption:
    requests.post(webhook, json={"content": caption}, timeout=60).raise_for_status()
print(f"[OK] sent to Discord (video {send.stat().st_size / 1e6:.1f} MB + caption){' + full-quality link' if link else ''}")

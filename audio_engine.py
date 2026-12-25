import wave
import numpy as np

SR = 44100


def _env_pad(t: np.ndarray, start: float, dur: float, fade: float = 1.6) -> np.ndarray:
    env = np.zeros_like(t)
    mask = (t >= start) & (t <= start + dur)
    tm = t[mask] - start
    f = min(fade, max(0.1, dur * 0.45))
    a = np.clip(tm / f, 0.0, 1.0)
    r = np.clip((dur - tm) / f, 0.0, 1.0)
    env[mask] = 0.5 - 0.5 * np.cos(np.pi * np.minimum(a, r))
    return env


def _add_pad_voice(
    left: np.ndarray,
    right: np.ndarray,
    t: np.ndarray,
    freq: float,
    amp: float,
    env: np.ndarray,
    detune: float = 0.42,
) -> None:
    lfo_l = 0.86 + 0.14 * np.sin(2.0 * np.pi * 0.22 * t)
    lfo_r = 0.86 + 0.14 * np.cos(2.0 * np.pi * 0.26 * t)
    sig_l = (
        np.sin(2.0 * np.pi * (freq - detune) * t)
        + 0.24 * np.sin(2.0 * np.pi * (freq * 2.0 - detune * 1.4) * t)
        + 0.07 * np.sin(2.0 * np.pi * (freq * 3.0) * t)
    )
    sig_r = (
        np.sin(2.0 * np.pi * (freq + detune) * t)
        + 0.24 * np.sin(2.0 * np.pi * (freq * 2.0 + detune * 1.4) * t)
        + 0.07 * np.sin(2.0 * np.pi * (freq * 3.0) * t)
    )
    left += sig_l * env * lfo_l * amp
    right += sig_r * env * lfo_r * amp


def _add_pluck(
    left: np.ndarray,
    right: np.ndarray,
    t: np.ndarray,
    start: float,
    freq: float,
    amp: float = 0.15,
    decay: float = 1.4,
    pan: float = 0.0,
    woody: bool = False,
) -> None:
    mask = t >= start
    tm = t[mask] - start
    attack = np.clip(tm / 0.012, 0.0, 1.0)
    env = attack * np.exp(-tm / decay)
    if woody:
        sig = (
            np.sin(2.0 * np.pi * freq * tm)
            + 0.18 * np.sin(2.0 * np.pi * (freq * 4.0) * tm) * np.exp(-tm / 0.08)
        ) * env * amp
    else:
        sig = (
            np.sin(2.0 * np.pi * freq * tm)
            + 0.30 * np.sin(2.0 * np.pi * (freq * 2.0) * tm) * np.exp(-tm / (decay * 0.45))
            + 0.10 * np.sin(2.0 * np.pi * (freq * 3.0) * tm) * np.exp(-tm / (decay * 0.25))
        ) * env * amp
    l_gain = np.sqrt(0.5 * (1.0 - pan))
    r_gain = np.sqrt(0.5 * (1.0 + pan))
    left[mask] += sig * l_gain
    right[mask] += sig * r_gain


# ---------------- drums and hits for the beat-driven recipes (our own sounds) ----------------
def _add_kick(left, right, t, start, amp=0.5, low=45.0, high=120.0, decay=0.22):
    mask = (t >= start) & (t < start + decay * 6)
    tm = t[mask] - start
    f = low + (high - low) * np.exp(-tm / 0.035)
    ph = 2.0 * np.pi * np.cumsum(f) / SR
    sig = np.sin(ph) * np.exp(-tm / decay) * np.clip(tm / 0.002, 0, 1) * amp
    left[mask] += sig
    right[mask] += sig


def _noise(n, seed):
    return np.random.default_rng(seed).standard_normal(max(n, 8))[:n] if n > 0 else np.zeros(0)


def _add_snare(left, right, t, start, amp=0.22, seed=1):
    mask = (t >= start) & (t < start + 0.5)
    tm = t[mask] - start
    nz = _noise(tm.size, seed)
    if nz.size < 8:
        return
    nz = nz - np.convolve(nz, np.ones(6) / 6.0, mode="same")  # brighter
    sig = (0.7 * nz * np.exp(-tm / 0.09) + 0.5 * np.sin(2 * np.pi * 190 * tm) * np.exp(-tm / 0.05)) * amp
    left[mask] += sig
    right[mask] += sig


def _add_tick(left, right, t, start, amp=0.06, pan=0.0, seed=2):
    mask = (t >= start) & (t < start + 0.06)
    tm = t[mask] - start
    nz = _noise(tm.size, seed)
    if nz.size < 8:
        return
    nz = nz - np.convolve(nz, np.ones(3) / 3.0, mode="same")
    sig = nz * np.exp(-tm / 0.008) * amp
    left[mask] += sig * np.sqrt(0.5 * (1 - pan))
    right[mask] += sig * np.sqrt(0.5 * (1 + pan))


def _add_hit(left, right, t, start, weight=1.0):
    """Impact: bigger weight = lower, longer, louder."""
    w = max(0.3, float(weight))
    _add_kick(left, right, t, start, amp=0.35 + 0.25 * min(w, 2.0), low=60.0 / (0.7 + 0.3 * w), high=160.0,
              decay=0.12 + 0.12 * min(w, 3.0))
    mask = (t >= start) & (t < start + 1.5)
    tm = t[mask] - start
    nz = _noise(tm.size, int(start * 1000) % 9999)
    k = max(2, int(4 * w))
    if nz.size < 8:
        return
    nz = np.convolve(nz, np.ones(k) / k, mode="same")
    sig = nz * np.exp(-tm / (0.05 + 0.06 * w)) * 0.18
    left[mask] += sig
    right[mask] += sig


def _note(semis_from_a4):
    return 440.0 * 2.0 ** (semis_from_a4 / 12.0)


def generate_soundtrack(out_wav: str, duration_sec: float = 8.0, mood: str = "deep_space", accents=None, cues=None) -> None:
    """cues (optional, from the scene): {"hits": [[t, weight], ...], "levels": [[t, n], ...], "bell": t, "steps": [t, ...]}"""
    cues = cues or {}
    n = int(SR * duration_sec)
    t = np.linspace(0.0, duration_sec, n, endpoint=False)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    mood_key = (mood or "deep_space").strip().lower()
    d = float(duration_sec)
    e1 = _env_pad(t, 0.0, d * 0.65, fade=d * 0.20)
    e2 = _env_pad(t, d * 0.38, d * 0.62, fade=d * 0.20)

    if mood_key == "parade":
        # 156 bpm, F minor, half-time drums, fast quiet 8ths; one hit exactly on each new thing (races, rankings)
        beat = 60.0 / 156.0
        prog = [(-16, -13, -9), (-20, -16, -13), (-18, -14, -11), (-17, -13, -10)]  # Fm, Db, Eb, C (A4 = 0)
        bar = 4 * beat
        for b in range(int(d / bar) + 1):
            ch = prog[b % 4]
            st = b * bar
            if st >= d:
                break
            env = _env_pad(t, st, bar * 1.02, fade=0.08)
            for s_ in ch:
                _add_pad_voice(left, right, t, _note(s_ - 12), 0.07, env, detune=0.6)
            _add_kick(left, right, t, st, amp=0.42)
            _add_snare(left, right, t, st + 2 * beat, amp=0.16, seed=b)
            for k in range(8):
                _add_pluck(left, right, t, st + k * beat / 2, _note(ch[k % 3] + 12), amp=0.045, decay=0.12,
                           pan=(-0.3 if k % 2 else 0.3), woody=True)
        for h in cues.get("hits", []):
            _add_hit(left, right, t, float(h[0]), float(h[1]) if len(h) > 1 else 1.0)
        accents = []

    elif mood_key == "race":
        # Racing: rumble + riser before the start, beep-beep-beep-GO lights, a 172 bpm driving beat with a
        # pumping saw bass, rising wind whooshes while riders are moving, finish-line hits and a crowd roar.
        # cues: countdown [t..], go [t..], runs [[t0, t1]..], finish [[t, w]..], cheer [t..], drop [[t0, t1]..]
        beat = 60.0 / 172.0
        go = sorted(float(x) for x in cues.get("go", [])) or [0.0]
        drops = [tuple(map(float, x)) for x in cues.get("drop", [])]
        start = go[0]
        in_drop = lambda x: any(a <= x < b for a, b in drops)  # noqa: E731
        # pre-start: low rumble and a riser into the first GO
        rum = np.convolve(_noise(n, 5), np.ones(400) / 400.0, mode="same")
        rum /= np.max(np.abs(rum)) + 1e-9
        pre = np.clip(t / max(start, 0.1), 0, 1) * (t < start + 0.3)
        left += rum * pre * 0.10
        right += np.roll(rum, 600) * pre * 0.10
        riser_m = (t > start - 2.2) & (t < start)
        tr = t[riser_m] - (start - 2.2)
        rs = _noise(tr.size, 9)
        if rs.size >= 8:
            rs = rs - np.convolve(rs, np.ones(8) / 8.0, mode="same")
            left[riser_m] += rs * (tr / 2.2) ** 2 * 0.12
            right[riser_m] += rs * (tr / 2.2) ** 2 * 0.12
        # countdown beeps (start-light style) and GO tones
        for c in cues.get("countdown", []):
            m = (t >= c) & (t < c + 0.16)
            tm = t[m] - c
            sig = np.sign(np.sin(2 * np.pi * 784 * tm)) * 0.10 * np.clip(tm / 0.004, 0, 1) * np.clip((0.16 - tm) / 0.02, 0, 1)
            left[m] += sig
            right[m] += sig
        for g in go:
            m = (t >= g) & (t < g + 0.55)
            tm = t[m] - g
            sig = np.sign(np.sin(2 * np.pi * 1568 * tm)) * 0.09 * np.clip(tm / 0.004, 0, 1) * np.clip((0.55 - tm) / 0.08, 0, 1)
            left[m] += sig
            right[m] += sig
        # engines revving on the line: detuned saw drones whose pitch climbs and wobbles until GO
        m = t < start + 0.25
        tm = t[m]
        for k, (f0, amp) in enumerate(((55.0, 0.07), (82.5, 0.05), (110.0, 0.035))):
            rev = f0 * (1.0 + 0.55 * (tm / max(start, 0.1)) ** 1.5 + 0.08 * np.sin(2 * np.pi * (1.3 + 0.4 * k) * tm) ** 2)
            ph = 2 * np.pi * np.cumsum(rev) / SR
            saw = 2 * ((ph / (2 * np.pi)) % 1.0) - 1
            env = np.clip((start + 0.25 - tm) / 0.25, 0, 1)
            left[m] += saw * amp * env
            right[m] += np.roll(saw, 200 + 90 * k) * amp * env
        _add_hit(left, right, t, 0.0, 1.2)
        for g in go:
            _add_hit(left, right, t, g, 1.6)
        # driving beat from the very first frame (lighter before GO), full after
        bass_line = [-41, -41, -29, -41, -38, -38, -26, -36]  # E1 E1 E2 E1 G1 G1 G2 A1 (A4 = 0)
        b0 = -int(start / beat)
        nb = int((d - start) / beat) + 1
        for b in range(b0, nb):
            st = start + b * beat
            if st < 0 or st >= d or in_drop(st):
                continue
            pre = 0.7 if st < start else 1.0
            _add_kick(left, right, t, st, amp=0.40 * pre, decay=0.16)
            if b % 2 == 1:
                _add_snare(left, right, t, st, amp=0.15 * pre, seed=b % 997)
            _add_tick(left, right, t, st + beat / 2, amp=0.07 * pre, pan=0.25, seed=b % 997)
            _add_tick(left, right, t, st + beat / 4, amp=0.03 * pre, pan=-0.25, seed=b % 997 + 7)
            for half in (0, 1):
                s0 = st + half * beat / 2
                m = (t >= s0) & (t < s0 + beat / 2)
                tm = t[m] - s0
                f = 440.0 * 2 ** (bass_line[(2 * b + half) // 2 % 8 if b >= 0 else 0] / 12.0)
                saw = 2 * ((f * tm) % 1.0) - 1
                env = np.exp(-tm / 0.11) * np.clip(tm / 0.003, 0, 1)
                sig = (0.6 * saw + 0.5 * np.sin(2 * np.pi * f * tm)) * env * 0.09 * pre
                left[m] += sig
                right[m] += sig
        # beat dropouts (slow motion): a low drone instead
        for a, b in drops:
            env = _env_pad(t, a, b - a, fade=0.25)
            _add_pad_voice(left, right, t, _note(-41), 0.10, env, detune=0.4)
            _add_pad_voice(left, right, t, _note(-34), 0.05, env, detune=0.6)
        # wind whoosh while riders move: noise that brightens and swells through each run
        for a, b in cues.get("runs", []):
            a, b = float(a), float(b)
            m = (t >= a) & (t < b + 0.6)
            tm = t[m] - a
            if tm.size < 64:
                continue
            nz = _noise(tm.size, int(a * 100))
            lo = np.convolve(nz, np.ones(60) / 60.0, mode="same")
            hi = np.convolve(nz, np.ones(6) / 6.0, mode="same")
            u = np.clip(tm / max(b - a, 0.1), 0, 1)
            sig = (lo * (1 - u) * 2.2 + hi * u * 0.9) * (0.15 + 0.85 * u) * np.clip((b + 0.6 - a - tm) / 0.6, 0, 1)
            left[m] += sig * 0.11
            right[m] += np.roll(sig, 300) * 0.11
        for h in cues.get("finish", []):
            _add_hit(left, right, t, float(h[0]), float(h[1]) if len(h) > 1 else 1.0)
            _add_pluck(left, right, t, float(h[0]), _note(7), amp=0.05, decay=0.4, pan=0.0)
        # crowd roar: many band-limited noise layers that swell and fade
        for c in cues.get("cheer", []):
            c = float(c)
            m = (t >= c) & (t < c + 3.0)
            tm = t[m] - c
            if tm.size < 64:
                continue
            nz = _noise(tm.size, int(c * 10))
            band = np.convolve(nz, np.ones(5) / 5.0, mode="same") - np.convolve(nz, np.ones(40) / 40.0, mode="same")
            wob = 1 + 0.35 * np.sin(2 * np.pi * 3.1 * tm) * np.sin(2 * np.pi * 0.7 * tm)
            env = np.clip(tm / 0.25, 0, 1) * np.exp(-np.maximum(tm - 0.6, 0) / 0.9)
            left[m] += band * env * wob * 0.16
            right[m] += np.roll(band, 700) * env * wob * 0.16
        for h in cues.get("hits", []):
            _add_hit(left, right, t, float(h[0]), float(h[1]) if len(h) > 1 else 1.0)
        accents = []

    elif mood_key == "counting_up":
        # 84 bpm, A minor, dry tick on every 8th, low note each bar, a new layer each time the count steps up
        beat = 60.0 / 84.0
        bar = 4 * beat
        levels = sorted(cues.get("levels", [[0.0, 1]]))
        _add_hit(left, right, t, 0.0, 1.0)
        def level_at(x):
            n = 2
            for tt, nn in levels:
                if x >= tt:
                    n = nn
            return n
        roots = [-12, -16, -19, -14]  # A, F, D, G (A4 = 0)
        step = 0
        steps = sorted(cues.get("steps", []))
        for b in range(int(d / bar) + 2):
            st = b * bar
            if st >= d:
                break
            n = max(3, level_at(st))
            step = sum(1 for x in steps if x <= st)
            root = roots[b % 4] + min(step, 7)
            _add_pluck(left, right, t, st, _note(root - 24), amp=0.20, decay=1.2)
            for k in range(8):
                _add_tick(left, right, t, st + k * beat / 2, amp=0.05 if k % 2 else 0.08, pan=(-0.2 if k % 2 else 0.2),
                          seed=k)
            if n >= 2:
                env = _env_pad(t, st, bar * 1.05, fade=0.3)
                for s_ in (0, 3, 7):
                    _add_pad_voice(left, right, t, _note(root + s_ - 12), 0.05, env, detune=0.5)
            if n >= 3:
                for k in (0, 3, 6):
                    _add_pluck(left, right, t, st + k * beat / 2, _note(root + 12 + (0, 7, 12)[k // 3]), amp=0.07,
                               decay=0.35, pan=0.25)
            if n >= 4:
                _add_kick(left, right, t, st, amp=0.35)
                _add_kick(left, right, t, st + 2 * beat, amp=0.30)
            if n >= 5:
                for k in range(4):
                    _add_pluck(left, right, t, st + k * beat + beat / 2, _note(root + 19), amp=0.05, decay=0.25,
                               pan=-0.3)
        for h in cues.get("hits", []):
            _add_hit(left, right, t, float(h[0]), float(h[1]) if len(h) > 1 else 1.0)
        accents = []

    elif mood_key == "weightless":
        # no beat: two wide chords, 12-15 s each, dipping through the middle; one long bell at the reveal
        chords = [(-31, -19, -12, -7, -3, 2), (-31, -14, -10, -7, -2, 5)]  # D, G/D
        span = 13.5
        for k in range(int(d / span) + 1):
            st = k * span - 1.0
            env = _env_pad(t, max(0.0, st), span + 2.0, fade=3.0)
            if k == 0:
                env = np.where(t < (span + 2.0) / 2, 1.0, env)  # no fade-in: sound from the first frame
            for i, s_ in enumerate(chords[k % 2]):
                _add_pad_voice(left, right, t, _note(s_), 0.11 if i < 2 else 0.07, env, detune=0.55)
                _add_pad_voice(left, right, t, _note(s_ + 12), 0.03, env, detune=0.9)
        shape = 1.0 - 0.45 * np.exp(-((t - d * 0.5) / (d * 0.2)) ** 2)
        left *= shape
        right *= shape
        for b in [0.0] + ([cues["bell"]] if cues.get("bell") is not None else []) + list(cues.get("bells", [])):
            _add_pluck(left, right, t, float(b), _note(5), amp=0.16, decay=3.5, pan=-0.2)
            _add_pluck(left, right, t, float(b) + 0.03, _note(12), amp=0.08, decay=3.0, pan=0.2)
        for h in cues.get("hits", []):
            _add_hit(left, right, t, float(h[0]), float(h[1]) if len(h) > 1 else 1.0)
        accents = []

    elif mood_key == "hypnotic_pendulum":
        # Crisp 120-BPM marimba/crystal pulse for pendulums, waves, dominoes, and races
        for f, a in [(110.0, 0.22), (220.0, 0.11), (329.63, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e1, detune=0.32)
        for f, a in [(87.31, 0.22), (174.61, 0.11), (261.63, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e2, detune=0.32)

        notes = [329.63, 392.00, 440.00, 523.25, 440.00, 392.00, 587.33, 523.25,
                 440.00, 523.25, 659.25, 587.33, 523.25, 440.00, 392.00]
        step = 0.50
        for idx in range(int(d / step) + 1):
            freq = notes[idx % len(notes)]
            st = 0.25 + idx * step
            if st < d - 0.6:
                pan = -0.42 if idx % 2 == 0 else 0.42
                _add_pluck(left, right, t, st, freq, amp=0.16, decay=0.65, pan=pan, woody=True)

    elif mood_key == "wonder_crystal":
        # Bright, magical Lydian shimmer for rainbows, bubbles, spirals, and light optics
        for f, a in [(87.31, 0.22), (174.61, 0.14), (261.63, 0.12), (329.63, 0.10), (392.00, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e1, detune=0.36)
        for f, a in [(98.00, 0.22), (196.00, 0.14), (293.66, 0.12), (329.63, 0.10), (440.00, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e2, detune=0.38)

        arp = [523.25, 659.25, 783.99, 987.77, 880.00, 783.99, 1046.50, 783.99, 659.25, 880.00]
        for idx in range(int(d / 0.72) + 1):
            freq = arp[idx % len(arp)]
            st = 0.35 + idx * 0.72
            if st < d - 0.8:
                _add_pluck(left, right, t, st, freq, amp=0.14, decay=1.7, pan=(-0.45 if idx % 2 == 0 else 0.45))

    elif mood_key == "epic_tension":
        # Rising cinematic sub-swell + heartbeat pulse for black holes, collisions, and chain reactions
        rise = np.clip(t / max(1.0, d * 0.82), 0.0, 1.0) ** 1.4
        heartbeat = 0.55 + 0.45 * (0.5 - 0.5 * np.cos(2.0 * np.pi * 1.5 * t))
        sub = (np.sin(2.0 * np.pi * 55.0 * t) + 0.4 * np.sin(2.0 * np.pi * 110.0 * t)) * (0.25 + 0.75 * rise) * heartbeat * 0.30
        left += sub
        right += sub
        for f, a in [(146.83, 0.15), (220.0, 0.12), (261.63, 0.10), (329.63, 0.09)]:
            _add_pad_voice(left, right, t, f, a * (0.4 + 0.6 * rise), _env_pad(t, 0.0, d, fade=1.2), detune=0.52)
        for k in range(int(d / 2.0) + 1):
            st, freq = 1.5 + 2.0 * k, [440.0, 523.25, 659.25, 587.33][k % 4]
            if st < d - 0.8:
                _add_pluck(left, right, t, st, freq, amp=0.13, decay=2.0, pan=0.0)

    elif mood_key == "satisfying_zen":
        # Warm dreamy chord bed + gentle glass sparkles for illusions and impossible shapes
        for f, a in [(130.81, 0.22), (196.00, 0.14), (246.94, 0.11), (293.66, 0.10)]:
            _add_pad_voice(left, right, t, f, a, e1, detune=0.28)
        for f, a in [(110.00, 0.22), (196.00, 0.14), (246.94, 0.11), (329.63, 0.10)]:
            _add_pad_voice(left, right, t, f, a, e2, detune=0.28)
        zen = [587.33, 659.25, 783.99, 659.25, 987.77, 783.99]
        for idx in range(int(d / 1.15) + 1):
            freq = zen[idx % len(zen)]
            st = 0.6 + idx * 1.15
            if st < d - 0.8:
                _add_pluck(left, right, t, st, freq, amp=0.11, decay=1.9, pan=(-0.35 if idx % 2 == 0 else 0.35))

    else:
        # deep_space: Interstellar-inspired D-minor 9 -> BbMaj7 cosmic drone + distant space bells
        for f, a in [(73.42, 0.28), (146.83, 0.16), (220.00, 0.12), (261.63, 0.10), (329.63, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e1, detune=0.48)
        for f, a in [(58.27, 0.28), (116.54, 0.16), (220.00, 0.12), (293.66, 0.10), (349.23, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e2, detune=0.48)

        bells = [(0.9, 587.33, -0.4), (2.7, 659.25, 0.4), (4.6, 880.00, -0.35), (6.2, 698.46, 0.35)]
        for k in range(int(d / 7.2) + 1):
            for st0, freq, pan in bells:
                st = st0 + 7.2 * k
                if st < d - 0.8:
                    _add_pluck(left, right, t, st, freq, amp=0.12, decay=2.2, pan=pan)

        rng = np.random.default_rng(42)
        white = rng.standard_normal(n)
        kernel = np.ones(72, dtype=np.float64) / 72.0
        wind = np.convolve(white, kernel, mode="same")
        wind /= np.max(np.abs(wind)) + 1e-9
        swell = 0.5 - 0.5 * np.cos(2.0 * np.pi * t / d)
        left += wind * swell * 0.055
        right += np.roll(wind, 900) * swell * 0.055

    # soft glass chimes on each on-screen beat, so text changes land with a sound
    for i, st in enumerate(accents or []):
        if 0.0 <= st < d - 0.3:
            base = [1046.50, 1174.66, 1318.51, 1567.98][i % 4]
            _add_pluck(left, right, t, st, base, amp=0.075, decay=0.9, pan=(-0.25 if i % 2 else 0.25))
            _add_pluck(left, right, t, st + 0.06, base * 1.5, amp=0.035, decay=0.6, pan=0.0)

    master_env = np.clip(t / 0.02, 0, 1) * np.clip((d - t) / 0.4, 0, 1)  # sound from the very first frame
    left *= master_env
    right *= master_env

    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-9)
    gain = 0.70 / peak
    stereo = np.column_stack((np.clip(left * gain, -0.99, 0.99), np.clip(right * gain, -0.99, 0.99)))
    pcm = (stereo * 32767.0).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

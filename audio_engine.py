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


def generate_soundtrack(out_wav: str, duration_sec: float = 8.0, mood: str = "deep_space", accents=None) -> None:
    n = int(SR * duration_sec)
    t = np.linspace(0.0, duration_sec, n, endpoint=False)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    mood_key = (mood or "deep_space").strip().lower()
    d = float(duration_sec)
    e1 = _env_pad(t, 0.0, d * 0.65, fade=d * 0.20)
    e2 = _env_pad(t, d * 0.38, d * 0.62, fade=d * 0.20)

    if mood_key == "hypnotic_pendulum":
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

    master_env = _env_pad(t, 0.0, d, fade=0.55)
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

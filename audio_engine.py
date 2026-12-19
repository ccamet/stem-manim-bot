import wave
import numpy as np

SR = 44100


def _env_pad(t: np.ndarray, start: float, dur: float, fade: float = 2.4) -> np.ndarray:
    env = np.zeros_like(t)
    mask = (t >= start) & (t <= start + dur)
    tm = t[mask] - start
    a = np.clip(tm / fade, 0.0, 1.0)
    r = np.clip((dur - tm) / fade, 0.0, 1.0)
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
    lfo_l = 0.86 + 0.14 * np.sin(2.0 * np.pi * 0.16 * t)
    lfo_r = 0.86 + 0.14 * np.cos(2.0 * np.pi * 0.19 * t)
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


def _add_bell_note(
    left: np.ndarray,
    right: np.ndarray,
    t: np.ndarray,
    start: float,
    freq: float,
    amp: float = 0.14,
    decay: float = 1.9,
    pan: float = 0.0,
) -> None:
    mask = t >= start
    tm = t[mask] - start
    attack = np.clip(tm / 0.018, 0.0, 1.0)
    env = attack * np.exp(-tm / decay)
    sig = (
        np.sin(2.0 * np.pi * freq * tm)
        + 0.30 * np.sin(2.0 * np.pi * (freq * 2.0) * tm) * np.exp(-tm / (decay * 0.45))
        + 0.10 * np.sin(2.0 * np.pi * (freq * 3.0) * tm) * np.exp(-tm / (decay * 0.25))
    ) * env * amp
    l_gain = np.sqrt(0.5 * (1.0 - pan))
    r_gain = np.sqrt(0.5 * (1.0 + pan))
    left[mask] += sig * l_gain
    right[mask] += sig * r_gain


def generate_soundtrack(out_wav: str, duration_sec: float = 14.0, mood: str = "deep_space") -> None:
    n = int(SR * duration_sec)
    t = np.linspace(0.0, duration_sec, n, endpoint=False)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    mood_key = (mood or "deep_space").strip().lower()

    if mood_key == "math_crystal":
        # Dreamy F-Lydian pad + staggered crystalline bell arpeggio
        e1 = _env_pad(t, 0.0, 8.8, fade=2.4)
        e2 = _env_pad(t, 5.6, duration_sec - 5.6, fade=2.4)
        for f, a in [(87.31, 0.24), (174.61, 0.14), (261.63, 0.12), (329.63, 0.10), (392.00, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e1, detune=0.35)
        for f, a in [(98.00, 0.24), (196.00, 0.14), (293.66, 0.12), (329.63, 0.10), (440.00, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e2, detune=0.38)

        arp = [523.25, 659.25, 783.99, 987.77, 880.00, 783.99, 659.25, 1046.50, 783.99, 659.25, 587.33, 659.25]
        for idx, freq in enumerate(arp):
            st = 0.65 + idx * 0.98
            if st < duration_sec - 1.2:
                pan = -0.45 if idx % 2 == 0 else 0.45
                _add_bell_note(left, right, t, st, freq, amp=0.13, decay=2.1, pan=pan)

    elif mood_key == "physics_pulse":
        # Hypnotic rhythmic A-minor bass pulse + evolving synth chord
        e_full = _env_pad(t, 0.0, duration_sec, fade=1.8)
        pulse = 0.62 + 0.38 * (0.5 - 0.5 * np.cos(2.0 * np.pi * 1.75 * t))
        sub = (np.sin(2.0 * np.pi * 55.0 * t) + 0.35 * np.sin(2.0 * np.pi * 110.0 * t)) * e_full * pulse * 0.28
        left += sub
        right += sub

        e1 = _env_pad(t, 0.0, 8.6, fade=2.2)
        e2 = _env_pad(t, 5.4, duration_sec - 5.4, fade=2.2)
        for f, a in [(220.0, 0.14), (261.63, 0.12), (329.63, 0.11), (493.88, 0.08)]:
            _add_pad_voice(left, right, t, f, a, e1 * (0.78 + 0.22 * pulse), detune=0.45)
        for f, a in [(174.61, 0.14), (261.63, 0.12), (329.63, 0.11), (392.00, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e2 * (0.78 + 0.22 * pulse), detune=0.45)

        for idx, freq in enumerate([440.0, 659.25, 523.25, 783.99, 659.25, 880.0]):
            st = 1.2 + idx * 1.85
            if st < duration_sec - 1.4:
                _add_bell_note(left, right, t, st, freq, amp=0.10, decay=2.2, pan=(-0.35 if idx % 2 == 0 else 0.35))

    else:
        # deep_space: Hans Zimmer / Interstellar-inspired D-minor 9 -> BbMaj7 cosmic drone
        e1 = _env_pad(t, 0.0, 9.0, fade=2.5)
        e2 = _env_pad(t, 5.5, duration_sec - 5.5, fade=2.5)
        for f, a in [(73.42, 0.28), (146.83, 0.16), (220.00, 0.12), (261.63, 0.10), (329.63, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e1, detune=0.48)
        for f, a in [(58.27, 0.28), (116.54, 0.16), (220.00, 0.12), (293.66, 0.10), (349.23, 0.09)]:
            _add_pad_voice(left, right, t, f, a, e2, detune=0.48)

        # Distant echoing space bells
        for st, freq, pan in [(1.4, 587.33, -0.4), (4.2, 659.25, 0.4), (7.1, 880.00, -0.35), (10.0, 698.46, 0.35)]:
            if st < duration_sec - 1.2:
                _add_bell_note(left, right, t, st, freq, amp=0.11, decay=2.8, pan=pan)

        # Subtle filtered nebula wind shimmer
        rng = np.random.default_rng(42)
        white = rng.standard_normal(n)
        kernel = np.ones(72, dtype=np.float64) / 72.0
        wind = np.convolve(white, kernel, mode="same")
        wind /= np.max(np.abs(wind)) + 1e-9
        swell = 0.5 - 0.5 * np.cos(2.0 * np.pi * t / duration_sec)
        left += wind * swell * 0.055
        right += np.roll(wind, 900) * swell * 0.055

    # Clean master fade-in/out & safe peak normalization
    master_env = _env_pad(t, 0.0, duration_sec, fade=0.8)
    left *= master_env
    right *= master_env

    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-9)
    gain = 0.68 / peak
    stereo = np.column_stack((np.clip(left * gain, -0.99, 0.99), np.clip(right * gain, -0.99, 0.99)))
    pcm = (stereo * 32767.0).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

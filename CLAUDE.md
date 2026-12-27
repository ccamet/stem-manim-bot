# stem-manim-bot: notes for Claude

Voiceless, high-quality 3D STEM shorts (science, math, space, physics) for all ages: 9:16, 1080x1920.
Each video is a ~64 s visual lesson (over 60 s for TikTok monetization): on-screen captions explain each step,
labels follow objects, badges mark key moments, graphs draw live, and the camera cuts between angles. The repo
name says "manim", but it renders with **Blender 4.5 LTS + Cycles**. Quality matters more than volume; videos are
posted Tue/Thu/Sat once the repo is public; while it is private, scheduled runs skip themselves (manual runs
still work).

## Standing rules
- Claude API (Caleb, 2026-12-26: use the monthly Claude credits for everything): with the secret `ANTHROPIC_API_KEY`, Claude (`claude-opus-5-6`) does the writing, else Gemini; Gemini also takes over when the credits run out (`claude_llm.py`, the same file in all four video bots). Repo variables: `SCRIPT_PROVIDER` (claude or gemini), `CLAUDE_MODEL`, `CLAUDE_RUN_LIMIT` (dollars per run, default 3). `claude-check.yml` = one tiny call that tests the key.
- Secrets in GitHub: GEMINI_API_KEY, DISCORD_WEBHOOK_URL. Never ask for keys in chat.
- Channel: **Visual Universe**, handle **@visual..universe** (two dots). the watermark sits above the bottom safe area
  (YouTube copy: @visual..universe3, see below).
- On-screen text stays below 275 px from the top (Dynamic Island) and above 265 px from the bottom (TikTok UI).
- Must run reliably on GPU-less GitHub runners. Test before pushing: `python -m py_compile`, a preview
  render, and look at the frames.
- Two copies per video from one render (Caleb, Dec 22 2026): `finish` composes the overlay once without the handle
  and ffmpeg stamps one handle per copy: `stem_episode.mp4` = TikTok @visual..universe (var WATERMARK_TEXT),
  `stem_youtube.mp4` = YouTube @visual..universe3 (var WATERMARK_YT). Both go on the run's release, linked in Discord.
  `rebrand-stem.yml` (input run_id) remakes both copies from a run's saved frames (kept 3 days) without re-rendering.
- Discord: video, then the caption as its own message. Webhooks only take ~10 MB, so `send_discord.py` posts a
  two-pass ~9 MB preview plus a link to the full-quality MP4 attached to a GitHub release (`stem-<run id>`).
  `resend-stem.yml` re-delivers a finished run's video by run ID without re-rendering.

## How it works
- Blender comes from PyPI (`pip install bpy==4.5.18`, Python 3.11). No Blender binary, xvfb or OpenGL needed,
  and it includes the OpenImageDenoise denoiser. Don't go back to Ubuntu's `apt install blender`: that 4.0
  build has no denoiser, and its video output silently switches to MKV.
- `studio_rig.py`:
  - `setup_studio(style)`, where style is studio (dark cyclorama), grid_floor or deep_space. It sets Cycles,
    AgX, a bloom compositor, motion blur, and quality presets final/draft/preview.
  - Material, geometry and camera helpers.
  - `render_frames()` writes PNGs and skips frames already on disk.
- `scenes/`: hand-built, tested scenes. Each module has `META` (id, style, mood, equation in mathtext, facts,
  default text, variants, loop) and `build(params)`, which returns frames, fps, numbers and summary.
  Add new scenes here.
- `explainer.py`: draws the lesson on every frame (title, captions, badges, equation card, tracked labels,
  progress timeline, live graph). Scenes return `beats`, `labels`, `timeline`, `graph`, `track` in build()'s info;
  the plan step exports tracked screen positions to output/tracks.json.
- `generate_manim.py`:
  - `plan`: picks the least-recently-used scene and a variant, builds a preview frame in a child process, and
    has Gemini write title/hook/payoff/caption. Numbers are checked against the scene's facts, with a
    template fallback.
  - `render --part K --parts N`: renders every Nth frame.
  - `finish`: renders any missing frames, composes the lesson with explainer.py (multiprocessing) and streams
    to ffmpeg (x264 CRF 17) with procedural music + a chime on each beat from `audio_engine.py`.
  - `stills --times 2,8,15`: renders and composes just those moments (check layouts before a full run).
  - Optional self-healing Gemini-written scenes: repo variable `CUSTOM_SCENE_RATE` (0–1, default 0). Each is
    compiled, built and test-rendered in a subprocess, errors are fed back up to 3 times, and it falls back to
    the library.
- Frames are JPEG q95 (~0.15 MB vs 1.8 MB PNG).
- `.github/workflows/daily-stem.yml`: plan job → 16 render jobs (max-parallel 16, so other bots' jobs aren't starved) → finish job (Discord + history
  commit) → alert on failure. Schedule: Tue/Thu/Sat 15:17 UTC, only when the repo is public. Manual inputs: scene, parts.
- Render settings (public repo = 4-core runners, ~28 s per frame; a 64 s video ≈ 18 runner-hours, free, ~70 min
  wall time with 20 jobs). Settings: 20 samples, adaptive min 4 / threshold 0.06, light tree off, OIDN.
  On 2-core private runners that measured ~70 s per 1080x1920 frame: the first sample (Dec 20, 2026) used 12
  jobs of 28–50 min, ~490 runner-minutes in all, and took ~55 min end to end. Public repos get free Actions minutes and
  4-core runners; the owner chose to make it public (they flip it in GitHub settings; Claude can't). Never commit keys: everything secret stays in GitHub
  secrets.
- Local test: `RENDER_QUALITY=preview python generate_manim.py plan --scene X` then `... stills --times 2,8,30`.
- Scenes so far: pendulum_wave (60 s cycle, 30-44 swings, 99-46 cm, 4/3/2 groups at 1/4, 1/3, 1/2),
  lorenz_chaos (2 dots 0.001 apart, split ~39 s, x-position graph + gap readout),
  sunflower_spiral (Vogel model, ~1,100 seeds as one Geometry Nodes object; angle sweeps 90 -> 120 -> 135 -> 137 -> 137.5,
  then the 34 and 55 spirals light up and petals unfold; ~32 s per final frame on 4 cores),
  venus_pentagram (Earth-Venus line every 4 days for 8 years -> 5-petal rose; 5 meetings join into a pentagram;
  NASA textures in assets/textures, lines are one Geometry Nodes object; ~25 s per final frame).
  fourier_circles (hook-first, 45 s, loops: 1/3/10/100 circles draw pi, dive into the tiny circles, 3D tower; per-frame
  motion via FRAME_HOOKS; ~29 s per final frame).
  sun_vanishes ("what if" test, hook-first, 45 s, hard cuts every 3-4 s, live clock: the Sun's last light reaches
  Mercury 3:13, Venus 6:01, Earth 8:19, Mars 12:40; brighter sky; per-planet light gain evens out inverse-square).
  moons_fill_sun (doubling counter 1 -> 64 million Moons, "SUN: % FULL" label; 49 Moons = Earth; the fill is
  ~680k instanced 3D Moons via Geometry Nodes; hook = low shot over the half-full sea of Moons; ~80 s per final frame).
  watch_orrery (45 s loop: a watch opens, each gear morphs into a planet orbit via a same-topology shape key, gears turn
  at real periods 88/225/365/687/4,333 days, day counter to 1,461, winds back and closes into the same watch).
  earth_tunnel (fall through a pole-to-pole tunnel in a cutaway Earth, motion integrated through a simplified PREM:
  gravity rises ~8% to the core boundary then fades, ~35,000 km/h at the centre, 38 min to the other side vs 42 for a
  uniform Earth (Klotz 2015); live clock + speed + gravity %; loops at the centre crossing).
  orbit_throw (Newton's cannonball, RK4 with GM 398,600: thrown sideways from 100 km up, 3/6/7.5/7.8 km/s land
  470/1,340/3,710/11,700 km away, 7.85 km/s = circular orbit (86 min), 9 km/s = ellipse with Earth off-centre,
  11.1 km/s escapes; low heights drawn up to 3.1x taller (vis()) so paths clear the limb; loops on the orbit).
- Quality bar (Caleb, Dec 22 2026, after rejecting watch_orrery as "just spinning planets"): every video needs a
  question viewers wait to see answered, something new every few seconds, and one real thing learned. Orbits must be
  true ellipses with the Sun off-centre. Better an empty posting slot than a weak video.
- Visual standard (Caleb, Dec 22 2026, after "just a circle and a dot moving down" (tunnel) and "a triangle
  'mountain' and a dot throwing another dot" (orbit)): build real-looking things, never stand-ins. People are 3D
  figures, objects (balls, cannons, mountains) have detail and effects (trails, dust, sparks, glow), terrain is real
  (rocky, snowy peaks, clouds, oceans), and towns or a person sit on any surface shown, for scale. The camera stays
  close and follows the action, then pulls out for the big picture. No cones, plain spheres or bare gradients standing
  in for real things. Graphs stay clean (no effects). If something is drawn bigger than life so it can be seen, say so
  on screen ("drawn 3x taller"). Send stills for Caleb's look before every full render.
- Follow line + series (Caleb, Dec 22 2026, all channels): workflow inputs `series_no` ("Universe Question #N" over
  the intro question and at the start of the caption) and `next_up` (title of the video posting next, shown ~2 s at
  52% as "NEXT QUESTION · FOLLOW"). Both work in rebrand-stem.yml too, so a finished run can get them without
  re-rendering. Never guilt, threats or rewards for following.
- Hook-first format (Dec 22 2026, focus on YouTube Shorts; TikTok views were tiny): frame 1 shows the payoff, the
  title is a question shown over it (`"intro": "question"` in build()'s info; Gemini must end the title with "?"),
  ~45 s, and the last frame matches the first so replays loop. Use it for new scenes.
- Assets: only public-domain / CC0 (NASA 3D Resources via raw.githubusercontent.com, Poly Haven). List each in
  assets/CREDITS.md. Poly Haven hosts aren't on the Claude sandbox allowlist, but GitHub runners can reach them.
- Minimal overlay (Caleb, Dec 21 2026: earlier videos felt too crowded): scenes can set `minimal: True` (title only in
  the intro), use `kicker` beats (2-5 words, no box) and `readouts` (big live numbers) instead of caption boxes.
  Prefer this for new scenes, plus a camera that zooms in/out and slow motion at the key moment.

## Why the old Blender pipeline failed (Dec 19, 2026)
- The "26-minute hang": Blender 4.0 reset the video container to MKV when the output format was set, so the
  file was `raw_3d.mp40001-0160.mkv`. The `raw_3d*.mp4` glob found nothing, and all frames were re-rendered 3×.
- The "5-minute crash": EEVEE on emulated OpenGL took 33–50 s per 540x960 frame, two attempts were rejected as
  too heavy, then the generated script crashed on an RGBA 5-tuple.

## Scene ideas queue (build with verified physics)
Kepler's equal areas, tesseract rotation, two-source wave interference,
prism dispersion, Möbius strip, brachistochrone race.

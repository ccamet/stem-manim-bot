"""Send the finished STEM video to Discord, then the caption as its own message (easy to copy)."""
import json
import os
import sys
from pathlib import Path

import requests

webhook = os.environ["DISCORD_WEBHOOK_URL"]
mp4 = Path("output/stem_episode.mp4")
caption = Path("output/caption.txt").read_text(encoding="utf-8").strip() if Path("output/caption.txt").exists() else ""
title = Path("output/title.txt").read_text(encoding="utf-8").strip() if Path("output/title.txt").exists() else "New STEM video"
plan = json.loads(Path("output/plan.json").read_text(encoding="utf-8")) if Path("output/plan.json").exists() else {}
info = plan.get("info", {})
secs = info.get("frames", 0) / max(1, info.get("fps", 24))
manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
when = "Made on request: post it whenever you're ready." if manual else "Post it any time today."

msg = (f"🧪 **{title}**\n{plan.get('scene', '')} · {secs:.0f}s loop · 1080x1920 Cycles render\n{when}\n"
       f"Caption is in the next message 👇")
with mp4.open("rb") as f:
    r = requests.post(webhook, data={"content": msg}, files={"file": (mp4.name, f, "video/mp4")}, timeout=300)
if r.status_code >= 300:
    print(r.status_code, r.text[:500])
    sys.exit(1)
if caption:
    r2 = requests.post(webhook, json={"content": caption}, timeout=60)
    r2.raise_for_status()
print("[OK] sent to Discord (video + caption)")

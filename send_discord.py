import os
from pathlib import Path
import requests

webhook = os.environ["DISCORD_WEBHOOK_URL"]
mp4 = Path("output/stem_episode.mp4")
cap_file = Path("output/caption.txt")
caption = cap_file.read_text(encoding="utf-8").strip() if cap_file.exists() else "New STEM Manim visual ready."

with mp4.open("rb") as f:
    r = requests.post(
        webhook,
        files={"file": (mp4.name, f, "video/mp4")},
        data={"content": caption},
        timeout=120,
    )
r.raise_for_status()
print(f"[OK] Sent {mp4.name} to Discord!")

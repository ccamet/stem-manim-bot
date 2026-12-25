"""Download NASA Visible Earth imagery (public domain) and cut the pieces the scenes use.

Blue Marble Next Generation with topography (July 2004) for colour and NASA's GEBCO-based topography map for
heights. Writes to out/: earth_8k.jpg + earth_elev_8k.png (whole globe) and the region crops
asia_color.jpg + asia_elev.png (lon 55E-105E, lat 10N-45N, 60 px per degree)."""
import os, subprocess, sys
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
SRC = {
    "color": ["https://eoimages.gsfc.nasa.gov/images/imagerecords/74000/74393/world.topo.200407.3x21600x10800.jpg",
              "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/74000/74393/world.topo.200407.3x21600x10800.jpg",
              "https://neo.gsfc.nasa.gov/archive/bluemarble/bmng/world_500m/world.topo.200407.3x21600x10800.jpg"],
    "elev": ["https://eoimages.gsfc.nasa.gov/images/imagerecords/73000/73934/gebco_08_rev_elev_21600x10800.png",
             "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/imagerecords/73000/73934/gebco_08_rev_elev_21600x10800.png"],
}
os.makedirs("out", exist_ok=True)
imgs = {}
for k, urls in SRC.items():
    for u in urls:
        try:
            p = f"src_{k}" + os.path.splitext(u)[1]
            # -4: the runner has no IPv6 route ("Network is unreachable" with urllib)
            subprocess.run(["curl", "-4", "-fsSL", "--retry", "3", "--max-time", "600", "-o", p, u], check=True)
            imgs[k] = Image.open(p)
            imgs[k].load()
            print(k, u, imgs[k].size, imgs[k].mode)
            break
        except Exception as e:
            print("failed", u, e)
    if k not in imgs:
        sys.exit(f"no source for {k}")
W, H = imgs["color"].size
imgs["color"].convert("RGB").resize((8192, 4096), Image.LANCZOS).save("out/earth_8k.jpg", quality=92)
imgs["elev"].convert("L").resize((8192, 4096), Image.LANCZOS).save("out/earth_elev_8k.png")
ppd = W / 360.0
box = (int((180 + 55) * ppd), int((90 - 45) * ppd), int((180 + 105) * ppd), int((90 - 10) * ppd))
imgs["color"].convert("RGB").crop(box).save("out/asia_color.jpg", quality=93)
imgs["elev"].convert("L").crop(box).save("out/asia_elev.png")
for f in sorted(os.listdir("out")):
    print(f, os.path.getsize("out/" + f))

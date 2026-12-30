# Assemble the rendered tiles into the game's 4x4 window atlas (2048), night grade + frame recess, keep the 2 sign tiles.
import sys, os, numpy as np
from PIL import Image, ImageFilter
tiles, orig, out = sys.argv[1], sys.argv[2], sys.argv[3]
T = 512; A = Image.new("RGB", (4 * T, 4 * T)); src = Image.open(orig).convert("RGB"); s = src.width // 4
def grade(im, dark=False):
    a = np.asarray(im).astype(np.float32) / 255
    a = a * np.array([1.06, 0.97, 0.84])                      # warm lamp light
    a = np.clip(a, 0, 1) ** 1.12
    if dark: a = a * 0.6
    h, w = a.shape[:2]; y = np.linspace(0, 1, h)[:, None]; x = np.linspace(0, 1, w)[None, :]
    rec = 1 - 0.5 * np.clip(1 - y / 0.1, 0, 1) ** 1.5 - 0.3 * np.clip(1 - x / 0.05, 0, 1) ** 2 - 0.3 * np.clip(1 - (1 - x) / 0.05, 0, 1) ** 2
    a = a * np.clip(rec, 0.3, 1)[..., None]
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
for j in range(4):
    for i in range(4):
        p = os.path.join(tiles, f"{i}_{j}.png")
        if os.path.exists(p): im = grade(Image.open(p).convert("RGB"), dark=(i, j) in ((3, 0), (3, 1)))
        else: im = src.crop((i * s, j * s, i * s + s, j * s + s)).resize((T, T), Image.LANCZOS)
        A.paste(im, (i * T, j * T))
A.save(out); A.resize((1024, 1024)).save(out.replace(".png", "_preview.png")); print("ATLAS", A.size)

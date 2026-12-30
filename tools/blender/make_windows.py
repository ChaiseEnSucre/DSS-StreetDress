# Redraw the game's 4x4 window atlas (tex_4_windows, 1024) with more depth. Same layout, same theme per tile.
import sys, random, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
src = Image.open(sys.argv[1]).convert("RGB"); out_path = sys.argv[2]
T = 256; R = random.Random(7)
atlas = Image.new("RGB", (1024, 1024))

def grad(w, h, top, bot):
    a = np.linspace(0, 1, h)[:, None, None]
    return Image.fromarray((np.array(top)[None, None] * (1 - a) + np.array(bot)[None, None] * a).repeat(w, 1).astype(np.uint8))

def noise(im, amt=6):
    a = np.array(im).astype(np.int16) + np.random.default_rng(R.randint(0, 9999)).integers(-amt, amt + 1, (im.height, im.width, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def recess(im, strength=0.55):
    # inner shadow: top and sides darker, like glass set back in the wall
    h, w = im.height, im.width; y = np.linspace(0, 1, h)[:, None]; x = np.linspace(0, 1, w)[None, :]
    s = 1 - strength * (np.clip(1 - y / 0.16, 0, 1) ** 1.6 + 0.6 * np.clip(1 - x / 0.08, 0, 1) ** 2 + 0.6 * np.clip(1 - (1 - x) / 0.08, 0, 1) ** 2)
    s = np.clip(s, 0.25, 1)[..., None]
    return Image.fromarray((np.array(im) * s).astype(np.uint8))

def glass(im, amt=0.10):
    # faint diagonal reflection streak
    h, w = im.height, im.width; yy, xx = np.mgrid[0:h, 0:w]
    d = (xx + yy * 0.6) / w; band = np.exp(-((d - 0.55) / 0.07) ** 2) * amt + np.exp(-((d - 0.8) / 0.03) ** 2) * amt * 0.6
    a = np.array(im).astype(np.float32); a = a + (255 - a) * band[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def curtain(base, light, folds=9, gap=None):
    im = Image.new("RGB", (T, T)); px = np.zeros((T, T, 3))
    x = np.linspace(0, folds * 2 * math.pi, T)
    shade = 0.62 + 0.38 * (0.5 + 0.5 * np.sin(x + 0.6 * np.sin(x * 0.37)))
    glow = np.linspace(1.0, 0.75, T)[:, None]          # light from a lamp above
    px = np.array(base)[None, None] * shade[None, :, None] * glow[..., None]
    if gap is not None:
        g0, g1 = gap; px[:, g0:g1] = np.array(light)[None, None] * np.linspace(1, 0.8, T)[:, None, None]
        px[:, g0 - 3:g0] *= 0.6; px[:, g1:g1 + 3] *= 0.6
    return Image.fromarray(np.clip(px, 0, 255).astype(np.uint8))

def blinds(base, n=26, lit=1.0):
    px = np.zeros((T, T, 3)); y = (np.arange(T) % (T // n)) / (T // n)
    slat = (0.75 + 0.25 * np.cos(y * math.pi)) * (0.55 + 0.45 * (y < 0.82))
    px = np.array(base)[None, None] * slat[:, None, None] * lit * np.linspace(0.95, 1.05, T)[None, :, None]
    return Image.fromarray(np.clip(px, 0, 255).astype(np.uint8))

def room(wall, floor, lamp=True):
    im = grad(T, T, wall, tuple(int(c * 0.7) for c in wall)); d = ImageDraw.Draw(im)
    d.rectangle((0, int(T * 0.78), T, T), fill=floor)
    # back wall shelf, picture, plant
    d.rectangle((int(T * .08), int(T * .45), int(T * .42), int(T * .78)), fill=(70, 52, 40))
    for k in range(4): d.rectangle((int(T * .1), int(T * (.48 + k * .075)), int(T * .4), int(T * (.48 + k * .075)) + 3), fill=(50, 36, 28))
    for k in range(10): d.rectangle((int(T * .11) + k * 8, int(T * .5) + (k % 3) * 18, int(T * .11) + k * 8 + 6, int(T * .55) + (k % 3) * 18), fill=R.choice([(150, 60, 50), (60, 90, 140), (200, 180, 90), (80, 120, 80)]))
    d.rectangle((int(T * .55), int(T * .22), int(T * .8), int(T * .4)), fill=(220, 200, 160)); d.rectangle((int(T * .57), int(T * .24), int(T * .78), int(T * .38)), fill=(90, 120, 150))
    d.ellipse((int(T * .7), int(T * .55), int(T * .86), int(T * .72)), fill=(50, 90, 50)); d.rectangle((int(T * .74), int(T * .7), int(T * .82), int(T * .8)), fill=(120, 80, 60))
    if lamp:
        g = Image.new("L", (T, T), 0); ImageDraw.Draw(g).ellipse((int(T * .3), -int(T * .25), int(T * .7), int(T * .2)), fill=255)
        g = g.filter(ImageFilter.GaussianBlur(28)); im = Image.composite(Image.new("RGB", (T, T), (255, 236, 200)), im, g.point(lambda v: int(v * 0.55)))
    return im

def tile(i, j): return src.crop((i * T, j * T, i * T + T, j * T + T))
def frame_split(im):
    d = ImageDraw.Draw(im); d.rectangle((T // 2 - 3, 0, T // 2 + 3, T), fill=(38, 40, 44)); d.rectangle((T // 2 - 1, 0, T // 2 + 1, T), fill=(70, 72, 78)); return im

tiles = {}
tiles[(0, 0)] = curtain((200, 130, 70), (255, 225, 170), 8, (118, 138))                    # warm stripes, lit gap
tiles[(1, 0)] = blinds((185, 195, 215))                                                    # grey blinds
tiles[(2, 0)] = curtain((70, 48, 34), (0, 0, 0), 11)                                       # dark brown curtain
tiles[(3, 0)] = grad(T, T, (40, 46, 60), (14, 16, 22))                                     # dark glass
tiles[(0, 1)] = curtain((225, 220, 205), (0, 0, 0), 7)                                     # lace / white curtain
r = room((170, 190, 160), (90, 80, 70)); tiles[(1, 1)] = r                                 # lit office room (green wall)
b = blinds((215, 218, 225), 30); dd = ImageDraw.Draw(b); dd.rectangle((0, int(T * .72), T, T), fill=(205, 208, 212)); tiles[(2, 1)] = b   # half blinds over desk
tiles[(3, 1)] = blinds((70, 74, 84), 30, 0.9)                                              # dark blinds
p = curtain((120, 60, 170), (0, 0, 0), 9)                                                  # purple with dots (keep theme)
dp = ImageDraw.Draw(p)
for k in range(28):
    x, y, s = R.randint(0, T), R.randint(0, int(T * .75)), R.randint(3, 9); dp.ellipse((x - s, y - s, x + s, y + s), fill=(235, 220, 245))
dp.rectangle((0, int(T * .8), T, T), fill=(35, 20, 50)); tiles[(0, 2)] = p
tiles[(1, 2)] = room((230, 205, 170), (120, 95, 70))                                       # warm lit living room
tiles[(2, 2)] = glass(grad(T, T, (210, 212, 200), (150, 155, 145)), 0.25)                  # frosted
tiles[(3, 2)] = tile(3, 2)                                                                 # 空室 sign (kept)
k = curtain((240, 180, 200), (0, 0, 0), 8); dk = ImageDraw.Draw(k)
for n in range(10):
    x, y = R.randint(10, T - 10), R.randint(10, int(T * .7)); dk.text((x, y), "\u2665", fill=(220, 60, 110))
tiles[(0, 3)] = k
tiles[(1, 3)] = tile(1, 3)                                                                 # テナント募集 (kept)
tiles[(2, 3)] = curtain((200, 55, 30), (0, 0, 0), 14)                                      # red curtain
tiles[(3, 3)] = blinds((230, 232, 236), 34, 1.0)                                           # white blinds
for (i, j), im in tiles.items():
    if (i, j) not in ((3, 2), (1, 3)): im = frame_split(glass(recess(noise(im))))
    else: im = recess(im, 0.35)
    atlas.paste(im, (i * T, j * T))
atlas.save(out_path); print("ATLAS OK")

"""Makes the pictures of the keypads: ten stamps and a postmark for each theme, cut from the scenes in art/, and the paper grain of Tones.
Run it with: python tools/keypads.py [THEME...]. It needs numpy, opencv-python-headless and pillow.

Everything is measured in units, as in style.css: a keypad is 390 wide and 256 high."""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ART = Path(__file__).parent.parent / 'art'
FONT = ART.parent / 'fonts/nunito-800.woff2'
THEMES = sys.argv[1:] or ['lake', 'meadow', 'sunset']

PIXELS = 3                                          # per unit
FINE = 3                                            # drawn this many times larger, then made smaller
WIDE, HIGH = 390, 256
KEY_WIDE, KEY_HIGH, GAP, TOP = 117, 57, 5, 5
MARGIN = 4.6                                        # the white edge of a stamp
ROOM = 4                                            # around a stamp, for its shadow
CREAM = np.array([0xFA, 0xF4, 0xE6], np.float32) / 255

# What is on the stamps, 1 to 9 and then 0: the left, top and width of a part of the theme's wide picture. A negative width mirrors it.
# The number covers the left of it, or the middle of the wide one.
MOTIFS = {
    'lake': [(925, 215, 860), (100, 425, 640), (2060, 470, 480), (1050, 560, 520), (2394, 600, 340),
             (724, 690, 300), (560, 560, 620), (1130, 812, 240), (1195, 222, 460), (500, 510, 2400)],
    'meadow': [(700, 325, 470), (875, 312, 470), (1165, 250, 620), (1430, 335, 500), (31, 790, -300),
               (690, 470, 470), (158, 480, -360), (1984, 500, 330), (1583, 1050, 260), (170, 240, 2200)],
    'sunset': [(930, 235, 760), (250, 350, 420), (1750, 335, 560), (1010, 590, 700), (357, 590, 520),
               (1180, 602, 430), (324, 1165, 600), (2398, 1140, 560), (2352, 440, 640), (540, 232, 2400)]}
GREY = {'lake': (.3, .52, .18), 'meadow': (.3, .52, .18), 'sunset': (.7, .3, 0)}      # how bright red, green and blue look: at sunset the glow counts most
CABLE_CAR = (1838, 382)                             # where it hangs in the meadow, at the top of its picture

# The ten colours of each theme: lightness, strength and hues (OKLCH). Then the colour of the shadows.
COLOURS = {
    'lake': (.455, .072, [262, 236, 212, 190, 165, 130, 88, 62, 38, 250], (6, 18, 26)),
    'meadow': (.495, .092, [258, 236, 200, 168, 146, 122, 88, 62, 36, 12], (30, 52, 24)),
    'sunset': (.485, .088, [292, 310, 330, 348, 4, 18, 32, 46, 60, 300], (52, 26, 60))}

# The mountains on the postmarks. In the meadow each column of keys has its own, in the order they stand in the scene.
MOUNTAINS = {'lake': ['MATTERHORN'], 'meadow': ['EIGER', 'MÖNCH', 'JUNGFRAU'], 'sunset': ['DENTS DU MIDI']}


def oklch(l, c, h):
    a, b = c * math.cos(math.radians(h)), c * math.sin(math.radians(h))
    p, q, r = (l + .3963377774 * a + .2158037573 * b) ** 3, (l - .1055613458 * a - .0638541728 * b) ** 3, (l - .0894841775 * a - 1.2914855480 * b) ** 3
    v = np.array([4.0767416621 * p - 3.3077115913 * q + .2309699292 * r, -1.2684380046 * p + 2.6097574011 * q - .3413193965 * r, -.0041960863 * p - .7034186147 * q + 1.7076147010 * r])
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055).astype(np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(rng, wide, high, size):
    return cv2.resize(rng.normal(0, 1, (high // size + 2, wide // size + 2)).astype(np.float32), (wide, high), interpolation=cv2.INTER_CUBIC)


def font(size):
    return ImageFont.truetype(str(FONT), round(size))


# ---------- Stamps ----------

def motif(theme, n, wide, high):
    """A part of a scene in grey, with its small details smoothed away. From 0, dark, to 1, light."""
    x, y, w = MOTIFS[theme][n]
    part = SCENES[theme][y:round(y + abs(w) * high / wide), x:x + abs(w)][:, ::1 if w > 0 else -1]
    w = abs(w)
    grey = part @ np.array(GREY[theme], np.float32)
    grey = cv2.resize(grey, (wide, high), interpolation=cv2.INTER_AREA if w > wide else cv2.INTER_CUBIC)
    for _ in range(4):
        grey = cv2.bilateralFilter(grey, 0, .09, 1.1 * FINE)
    low, high = np.percentile(grey, (2, 98))
    return np.clip((grey - low) / (high - low), 0, 1)


def number(text, size):
    f = font(size)
    left, top, right, bottom = f.getbbox(text)
    im = Image.new('L', (right - left, bottom - top), 0)
    ImageDraw.Draw(im).text((-left, -top), text, font=f, fill=255)
    return np.asarray(im).astype(np.float32) / 255


def stamp(n, theme, w, h):
    """One stamp of w by h units with room around it, its colours multiplied by how much they cover."""
    s = PIXELS * FINE
    wide, high = round((w + 2 * ROOM) * s), round((h + 2 * ROOM) * s)
    rows, columns = np.mgrid[0:high, 0:wide].astype(np.float32)
    x, y = (columns + .5) / s - ROOM, (rows + .5) / s - ROOM

    # the paper, with holes along its edge
    step_x, step_y = w / round(w / 4.55), h / round(h / 4.55)
    dx, dy = np.abs(x / step_x - np.round(x / step_x)) * step_x, np.abs(y / step_y - np.round(y / step_y)) * step_y
    holes = np.minimum.reduce([np.hypot(dx, y), np.hypot(dx, h - y), np.hypot(dy, x), np.hypot(dy, w - x)])
    paper = np.minimum.reduce([x, w - x, y, h - y])
    cover = np.clip(np.minimum(paper, holes - 1.42) * s + .5, 0, 1)

    # the picture in five flat tones, with a plain disc behind the number, like a moon
    left, top = round((ROOM + MARGIN) * s), round((ROOM + MARGIN) * s)
    pw, ph = round((w - 2 * MARGIN) * s), round((h - 2 * MARGIN) * s)
    u, v = np.meshgrid((np.arange(pw) + .5) / s, (np.arange(ph) + .5) / s)
    at = 21 if n < 9 else w / 2 - MARGIN
    tone = motif(theme, n, pw, ph)
    tone = tone + (.54 - tone) * smooth(20.6, 19.9, np.hypot(u - at, v - ph / s / 2))
    l, c, hues, ink = COLOURS[theme]
    tones = [oklch(l * .72, c * .8, hues[n] - 6), oklch(l * .86, c * .95, hues[n] - 3), oklch(l, c, hues[n]),
             oklch(l * 1.17, c * .92, hues[n] + 4), oklch(min(.9, l * 1.5), c * .55, hues[n] + 8)]
    picture = np.zeros((ph, pw, 3), np.float32) + tones[0]
    for colour, edge in zip(tones[1:], (.2, .42, .66, .86)):
        picture += (colour - picture) * smooth(edge - .012, edge + .012, tone)[..., None]
    rng = np.random.default_rng(n + 5)
    picture *= 1 + .012 * noise(rng, pw, ph, 7)[..., None]
    print_ = CREAM * (1 + .009 * noise(rng, wide, high, 6)[..., None])
    print_[top:top + ph, left:left + pw] = picture

    # the number
    t = number(str((n + 1) % 10), 35 * s)
    tx, ty = round(left + at * s - t.shape[1] / 2), round(top + ph / 2 - t.shape[0] / 2)
    part = print_[ty:ty + t.shape[0], tx:tx + t.shape[1]]
    part += (CREAM - part) * t[..., None]

    # a soft shadow on the ground
    shade = cv2.GaussianBlur(np.roll(cover, round(1.1 * s), 0), (0, 0), 1.1 * s) * .42 * (1 - cover)
    colour = print_ * cover[..., None] + np.array(ink, np.float32) / 255 * shade[..., None]
    size = (round((w + 2 * ROOM) * PIXELS), round((h + 2 * ROOM) * PIXELS))
    return cv2.resize(np.dstack([colour, cover + shade]), size, interpolation=cv2.INTER_AREA)


def keypad(theme):
    sheet = np.zeros((HIGH * PIXELS, WIDE * PIXELS, 4), np.float32)
    for n in range(10):
        row, column = (n // 3, n % 3) if n < 9 else (3, 0)
        w = KEY_WIDE if n < 9 else 3 * KEY_WIDE + 2 * GAP
        x, y = WIDE / 2 - 1.5 * KEY_WIDE - GAP + column * (KEY_WIDE + GAP), TOP + row * (KEY_HIGH + GAP)
        one = stamp(n, theme, w, KEY_HIGH)
        a, b = round((y - ROOM) * PIXELS), round((x - ROOM) * PIXELS)
        view = sheet[a:a + one.shape[0], b:b + one.shape[1]]
        view[:] = one + view * (1 - one[..., 3:])
    cover = sheet[..., 3:]
    return np.dstack([np.clip(sheet[..., :3] / np.maximum(cover, 1e-4), 0, 1), cover])


# ---------- Paper ----------

def grain():
    """Specks lighter and darker than the paper. It repeats without a seam."""
    n = np.random.default_rng(4).normal(0, 1, (192, 192)).astype(np.float32)
    n = cv2.GaussianBlur(np.tile(n, (3, 3)), (0, 0), .6)[192:384, 192:384]
    n /= n.std()
    return np.dstack([np.repeat((n > 0).astype(np.float32)[..., None], 3, 2), np.clip(np.abs(n) * 5, 0, 20) / 255])


# ---------- Postmarks ----------

def around(im, text, middle, radius, size, apart, s, up=True):
    """Writes text along a circle: over the top, or below it with up=False. apart is the space between letters."""
    f = font(size * s)
    widths = [f.getlength(letter) / s for letter in text]
    at = -(sum(widths) + apart * (len(text) - 1)) / 2
    for letter, w in zip(text, widths):
        turn = (at + w / 2) / radius
        at += w + apart
        tile = Image.new('L', (12 * s, 12 * s), 0)
        ImageDraw.Draw(tile).text((6 * s, 6 * s), letter, font=f, fill=255, anchor='mm')
        way = 1 if up else -1
        tile = tile.rotate(-math.degrees(turn) * way, resample=Image.BICUBIC)
        x, y = middle[0] + radius * math.sin(turn), middle[1] - way * radius * math.cos(turn)
        im.paste(255, (round((x - 6) * s), round((y - 6) * s)), tile)


def postmark(mountain, seed):
    """96 by 48 units, as cover only: the ink is black."""
    s = 12
    im = Image.new('L', (96 * s, 48 * s), 0)
    d = ImageDraw.Draw(im)
    middle = (25, 24)
    for radius, line in ((21.5, 1.5), (12.6, 1)):
        d.ellipse([(middle[0] - radius) * s, (middle[1] - radius) * s, (middle[0] + radius) * s, (middle[1] + radius) * s], outline=255, width=round(line * s))
    d.text((middle[0] * s, middle[1] * s), '3.14', font=font(9.6 * s), fill=255, anchor='mm')
    radius, size = (15.6, 6.1) if 'Ö' in mountain else (16.4, 6.6)       # its dots need room below the outer ring
    around(im, mountain, middle, radius, size, 2.6 if len(mountain) < 6 else 1.5, s)
    around(im, 'CH', middle, 16.4, 6, 2.6, s, up=False)
    for row in range(5):                            # the waves over the rest of the stamp
        y = (10.5 + row * 6.8) * s
        d.line([((48 + t * 46) * s, y + math.sin(t * math.pi * 4 + row * .15) * 1.9 * s) for t in np.linspace(0, 1, 120)], fill=255, width=round(1.5 * s), joint='curve')
    cover = np.asarray(im.resize((96 * 4, 48 * 4), Image.LANCZOS)).astype(np.float32) / 255
    worn = noise(np.random.default_rng(seed), cover.shape[1], cover.shape[0], 5)
    return np.clip(cover * np.clip(.86 + .22 * worn, .35, 1), 0, 1)       # ink never lands quite evenly


def save(picture, name, **how):
    Image.fromarray((picture * 255 + .5).astype(np.uint8), 'RGBA').save(ART / name, method=6, **how)


save(grain(), 'grain.webp', lossless=True)
SCENES = {name: cv2.imread(str(ART / f'{name}-wide.webp'))[..., ::-1].astype(np.float32) / 255 for name in THEMES}
if 'meadow' in SCENES:                              # the game moves the cable car, so it isn't in the picture
    car = Image.open(ART / 'car.webp').convert('RGBA')
    car = np.asarray(car.resize((54, 68), Image.LANCZOS)).astype(np.float32) / 255
    x, y = CABLE_CAR
    part = SCENES['meadow'][y:y + car.shape[0], x:x + car.shape[1]]
    part += (car[..., :3] - part) * car[..., 3:]

for theme in THEMES:
    save(keypad(theme), f'{theme}-stamps.webp', quality=88)
    marks = np.concatenate([postmark(mountain, 2 + n) for n, mountain in enumerate(MOUNTAINS[theme])])
    save(np.dstack([np.zeros((*marks.shape, 3), np.float32), marks]), f'{theme}-postmark.webp', quality=80, alpha_quality=70)

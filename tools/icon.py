"""Makes the app icon from the lake scene: a pi standing on the water in front of the Matterhorn.
Run it with: python tools/icon.py NUNITO.ttf [FOLDER]. NUNITO.ttf is the whole font, from github.com/google/fonts, because the one in fonts/ has no pi.
FOLDER also gets the two layers of an Android icon. It needs numpy, opencv-python-headless and pillow.

Everything is measured in units: the canvas is 108 wide, and phones show about the middle 72 of it."""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ART = Path(__file__).parent.parent / 'art'
FONT = sys.argv[1]
SIZE = 1080
UNIT = SIZE / 108
CREAM = (250, 244, 230)
SHORE, DEEP = np.array([33, 84, 107]) / 255, np.array([12, 38, 56]) / 255
WATER = 77.5                                        # where the pi stands
DOWN = np.linspace(0, 108, SIZE)[:, None]


def picture(values):
    return Image.fromarray((np.clip(values, 0, 1) * 255).round().astype(np.uint8))


def mountain():
    scene = np.asarray(Image.open(ART / 'lake-wide.webp').convert('RGB'))
    church = np.zeros(scene.shape[:2], np.uint8)
    church[565:720, 1310:1390] = 255                # its spire would poke out of the mist
    part = cv2.inpaint(scene, church, 9, cv2.INPAINT_TELEA)[72:872, 1140:1940]
    part = cv2.resize(part, (SIZE, SIZE), interpolation=cv2.INTER_CUBIC)
    bright = (part / 255) ** .72
    grey = bright.mean(2, keepdims=True)
    part = (np.clip(grey + (bright - grey) * 1.35, 0, 1) * 255).astype(np.uint8)
    for _ in range(3):                              # like a printed poster: calm areas instead of fine detail
        part = cv2.bilateralFilter(part, 9, 20, 5)
    part = cv2.pyrMeanShiftFiltering(part, 5, 9) / 255
    mist = np.clip((DOWN - 62) / 13, 0, 1)[..., None]
    mist = mist * mist * (3 - 2 * mist)
    depth = np.clip((DOWN - 75) / 33, 0, 1)[..., None]
    return picture(part * (1 - mist) + (SHORE * (1 - depth) + DEEP * depth) * mist)


def pi():
    font = ImageFont.truetype(FONT, 1000)
    font.set_variation_by_axes([900])
    left, top, right, bottom = font.getbbox('π')
    font = ImageFont.truetype(FONT, 1000 * 28 * UNIT / (bottom - top))
    font.set_variation_by_axes([900])
    left, top, right, bottom = font.getbbox('π')
    mask = Image.new('L', (SIZE, SIZE))
    ImageDraw.Draw(mask).text((SIZE / 2 - (left + right) / 2, WATER * UNIT - bottom), 'π', 255, font=font)
    return mask


back, mark = mountain(), pi()
mirrored = np.roll(np.asarray(mark)[::-1], round((2 * WATER - 108 - .6) * UNIT), 0)
back.paste(CREAM, (0, 0), picture(mirrored / 255 * np.clip(1 - (DOWN - 77) / 11, 0, 1) * .4))
shadow = np.roll(np.asarray(mark.filter(ImageFilter.GaussianBlur(1.3 * UNIT))), round(1.1 * UNIT), 0)
back.paste((8, 24, 36), (0, 0), picture(shadow / 255 * .35))
whole = back.copy()
whole.paste(CREAM, (0, 0), mark)

shown = whole.crop([round(v * UNIT) for v in (18, 18, 90, 90)])
for name, image, size in (('icon-512', shown, 512), ('icon-192', shown, 192), ('icon-180', shown, 180), ('icon-mask', whole.crop([round(v * UNIT) for v in (11, 11, 97, 97)]), 512)):
    image.resize((size, size), Image.LANCZOS).quantize(256, dither=Image.Dither.FLOYDSTEINBERG).save(ART / f'{name}.png', optimize=True)
if len(sys.argv) > 2:
    folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    back.save(folder / 'back.png')
    front = Image.new('RGBA', (SIZE, SIZE), (*CREAM, 0))
    front.putalpha(mark)
    front.save(folder / 'front.png')
    shown.save(folder / 'shown.png')

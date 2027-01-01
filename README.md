# Pi game

A small, relaxing memory game. You type the digits of π and see how far you get before the first mistake, in front of the Swiss Alps.

## How it plays

- `3.` is already there. Type the digits that come next, on the keypad or with number keys.
- Each right digit adds a star, or a flower in the meadow. Every tenth lights a window in the village, or moves the cable car.
- You have three lives. A wrong digit costs one, and you try that digit again. Losing the last one ends the run: you then see your score, your best and the next ten digits.
- The eye shows the next five digits on the line. With the shield, wrong digits do nothing. Either makes it a practice run, which can't raise your best.
- Each theme has its own lives: a snowy Matterhorn at the lake, an edelweiss in the meadow and a hot-air balloon at sunset.
- Your best score is saved in the browser you play in. Clearing its data erases it.

**Tune** has three themes, three keypads and two dials:

- **Stamps**: ten Swiss stamps, cut from the scene you are looking at. A press leaves the postmark of its mountain.
- **Rounds**: plain round keys, close together.
- **Tones**: ten soft fields of colour, from edge to edge.
- **Feel**, from soft to poppy: how much things bounce, and how strong the vibration is. All the way to the left there is neither.
- **Speed**, from half speed to double.

Vibration depends on the phone. Android follows the dial. iPhones only give websites one light tick per tap, so there the dial can only turn it on or off.

## Run it

Open `index.html` in a browser. There is nothing to install or build.

From a website, you can also add it to your home screen: it then opens like an app and works offline. After changing a file, run `node tools/offline.js`, or phones that already have the game won't notice the change.

To run the tests, use `node --test`.

## Files

| File | What it holds |
| --- | --- |
| `index.html` | The page |
| `style.css` | Colours, sizes and layout |
| `js/pi.js` | The first 10,000 digits after `3.`, checked with two separate formulas |
| `js/game.js` | The rules, with no page code |
| `js/feel.js` | What the two dials mean, with no page code |
| `js/scenes.js` | Where the lights, flowers and mountains are in each picture. Made by `tools/scenes/export.py` |
| `js/lives.js` | The three lives, and the film of losing one |
| `js/ui.js` | Keypad, animations, vibration, scenes, result card and Tune panel |
| `sw.js`, `js/offline.js` | Keep the game on the phone, so it works offline |
| `app.webmanifest` | Its name and icon on the home screen |
| `art/` | The pictures: a tall one for phones and a wide one for other screens, plus lights, flowers, clouds, stamps, postmarks, the films of the lives and the app icon |
| `fonts/` | Nunito, cut down to the characters used |
| `test/` | Tests for the rules, the digits, the dials and the files of each theme and keypad |
| `tools/scenes/` | The scripts that make the scenes. The game doesn't need them |
| `tools/offline.js` | Lists the files in `sw.js` |
| `tools/icon.py` | The script that makes the app icon. The game doesn't need it |
| `tools/keypads.py` | The script that makes the stamps, the postmarks and the paper grain. The game doesn't need it |

To change the colours, see part 3 of `style.css`. To change what soft and poppy mean, see `FEEL` in `js/feel.js`.

## The keypads

All three are equally high, so nothing else moves when you switch. Their sizes and shapes are in part 6 of `style.css`.

The stamps are parts of the wide scene pictures, printed in five flat tones. `MOTIFS` in `tools/keypads.py` says which part is on which stamp, and `MOUNTAINS` says what the postmarks read. In the meadow, each column of keys has its own mountain. To make them again, for example after changing a scene, install `numpy`, `opencv-python-headless` and `pillow`, then run `python tools/keypads.py`.

## The lives

How each life is lost is a small film: 96 pictures, modelled and lit in Blender like the scenes and packed into one file. It plays at 120 pictures a second, and the Speed slider leaves it alone.

The Matterhorn is the real summit from the survey data. To make the films again you need what the scenes need. Then run `python tools/scenes/lives.py THEME WORK` for `lake`, `meadow` and `sunset`, and after that `python tools/scenes/lives.py pack WORK`. The three take about ten minutes on four processor cores.

## The scenes

Each scene is a real view, worked out from measured terrain. The villages, barns and cable car are made up.

| Theme | View |
| --- | --- |
| Lake | The Matterhorn from the Stellisee, above Zermatt |
| Meadow | Eiger, Mönch and Jungfrau from Allmendhubel, above Mürren |
| Sunset | The Dents du Midi from Leysin, with Mont Blanc behind |

A script works out which bit of ground each pixel shows, then lights and paints it. The houses, boats, grass, flowers and trees are modelled and lit in Blender, all from code.

To make the pictures again you need Python 3.13 with `bpy` (Blender 5.3), `numpy`, `scipy`, `opencv-python-headless`, `pillow`, `tifffile`, `imagecodecs`, `pyproj` and `OpenEXR`. Then run `tools/scenes/make.sh WORK`, where `WORK` is a folder with about 2 GB free. It takes roughly an hour on four processor cores and downloads the terrain the first time.

## Credits

**Terrain**

- Switzerland, in 2-metre steps: swissALTI3D, © swisstopo
- Outside Switzerland and far away: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.

**Font**

Nunito is used under the SIL Open Font License. The licence is in `fonts/`.

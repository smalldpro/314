/* Run with: node --test */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const game = path.join(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(game, file), 'utf8');
const { ROWS, EDGE_STEP, SCENES } = new Function(`${read('js/scenes.js')}; return { ROWS, EDGE_STEP, SCENES };`)();
const choices = (name) => [...read('index.html').matchAll(new RegExp(`name="${name}" value="(\\w+)"`, 'g'))].map((match) => match[1]);

test('every theme in Tune has its pictures and its places', () => {
  const themes = choices('scene');
  assert.deepEqual(Object.keys(SCENES), themes);
  for (const name of themes) {
    for (const part of ['tall', 'wide', 'small', 'drift', 'stamps', 'postmark', 'lives', ...(SCENES[name].lights ? ['lights'] : [])]) {
      assert.ok(fs.existsSync(path.join(game, `art/${name}-${part}.webp`)), `art/${name}-${part}.webp`);
    }
    assert.ok(SCENES[name].lights || SCENES[name].cable, `${name} has something for every tenth digit`);
  }
});

test('every keypad in Tune has its shape, and every theme has its colours', () => {
  const css = read('style.css');
  assert.deepEqual(choices('keys'), ['stamps', 'rounds', 'tones']);
  for (const name of choices('keys')) assert.match(css, new RegExp(`^\\.${name} `, 'm'), `.${name} in style.css`);
  for (const theme of choices('scene')) {
    const [, colours] = css.match(new RegExp(`^\\[data-scene="${theme}"\\] \\{([^}]*)\\}`, 'm'));
    for (const part of ['calm-a', 'calm-b', 'tile', 'lit', 'marks', ...Array.from({ length: 10 }, (_, digit) => `t${digit}`)]) assert.match(colours, new RegExp(`--${part}: `), `${theme}: --${part}`);
    for (const part of ['stamps', 'postmark', 'lives']) assert.ok(colours.includes(`--${part}: url(art/${theme}-${part}.webp)`), `${theme}: --${part}`);
  }
  assert.ok(fs.existsSync(path.join(game, 'art/grain.webp')));
});

test('every light is inside the picture and inside its own sheet', () => {
  for (const [name, { edge, sheet, lights = [] }] of Object.entries(SCENES)) {
    const side = (edge.length * EDGE_STEP) / 2;
    for (const [x, y, w, h, atX, atY] of lights) {
      assert.ok(x >= -side && x + w <= side && y >= 0 && y + h <= ROWS, `${name}: light at ${x}, ${y}`);
      assert.ok(atX >= 0 && atX + w <= sheet[0] && atY >= 0 && atY + h <= sheet[1], `${name}: light from ${atX}, ${atY}`);
    }
  }
});

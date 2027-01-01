/* Everything you see and touch: digit line, keypad, animations, vibration, scenes, result card and Tune panel.
   The rules are in game.js, the dials in feel.js and the places in each picture in scenes.js.
   Only transform and opacity are animated, which phones handle smoothly, and typing never waits for an animation. */
(() => {
  'use strict';

  const root = document.documentElement;
  const $ = (id) => document.getElementById(id);
  const make = (className, html = '') => Object.assign(document.createElement('span'), { className, innerHTML: html });

  /* ---------- Saved in this browser ---------- */

  const saved = (area) => ({
    get(key) { try { return JSON.parse(window[area].getItem(`pi-game:${key}`)); } catch { return null; } },
    set(key, value) { try { window[area].setItem(`pi-game:${key}`, JSON.stringify(value)); } catch { /* No storage: play on without saving. */ } },
  });
  const store = saved('localStorage');        // the best score, the theme, the keypad and the dials, kept for good
  const session = saved('sessionStorage');    // the run in progress, kept until the tab closes

  /* ---------- Theme, keypad and dials, chosen in the Tune panel ---------- */

  const wantsLessMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const KEYPADS = [...document.querySelectorAll('[name="keys"]')].map((choice) => choice.value);
  const look = { scene: 'lake', keys: 'stamps', feel: wantsLessMotion ? 0 : 20, speed: 50, peek: false, shield: false };
  const savedLook = store.get('look') || {};
  if (Object.hasOwn(SCENES, savedLook.scene)) look.scene = savedLook.scene;
  if (KEYPADS.includes(savedLook.keys)) look.keys = savedLook.keys;
  for (const help of ['peek', 'shield']) look[help] = savedLook[help] === true;
  for (const dial of ['feel', 'speed']) {
    const value = savedLook[dial];
    if (Number.isFinite(value) && value >= 0 && value <= 100) look[dial] = value;
  }
  let feel = feelOf(look.feel, look.speed);

  /* ---------- Game ---------- */

  const savedBest = () => Math.max(0, Math.floor(Number(store.get('best')) || 0));
  const game = createGame(PI_DIGITS, savedBest());
  let view = 'pad';       // 'pad', 'card' or 'tune'
  let touching = true;    // false when the last digit came from a keyboard or screen reader
  let played = false;     // true once a digit has been typed on this page
  let timers = [];
  const later = (ms, fn) => timers.push(setTimeout(fn, ms * feel.slow));

  function show(next) {
    view = next;
    root.dataset.view = next;
    for (const id of ['pad', 'card', 'tune']) $(id).inert = id !== next;
    $('tune-button').firstElementChild.textContent = next === 'tune' ? 'Done' : 'Tune';
    root.dataset.note = next === 'tune' ? 'name' : next === 'pad' && !game.count && !game.isOver ? 'hint' : '';
  }

  function showCounts() {
    $('count').textContent = plural(game.count);
    $('best').textContent = game.isPractice ? 'Practice' : `Best ${number(game.best)}`;
  }
  const number = (n) => n.toLocaleString('en');
  const plural = (n) => `${number(n)} ${n === 1 ? 'digit' : 'digits'}`;

  /* ---------- Digit line ---------- */

  const SHOWN = 8;        // digits that stay visible; style.css uses the same number
  const BESIDE = 4;       // how many stay when the next ones show too
  const AHEAD = 5;        // and how many of those there are
  const LEAD = 1.45;      // "3." is this many cells wide
  const CELL = 0.64;      // width of a cell in ems, as in style.css
  const line = $('line');
  const cursor = $('cursor');
  let cells = [];         // { el, index }, where "3." has index -1
  const ghosts = new Map();      // index → the faint digit that comes there
  let slid = 0;           // how far the line has moved, in cells

  const digitHTML = (text, extra = '') => `<b class="d ${extra}">${text}</b>`;
  const put = (el, index) => { el.style.setProperty('--at', index < 0 ? 0 : LEAD + index); return el; };

  function addCell(index, text) {
    const el = make(`cell${index < 0 ? ' lead' : ''}`, `${digitHTML(text)}<span class="reflection">${digitHTML(text)}</span>`);
    cells.push({ el, index });
    return put(el, index);
  }

  /* Every digit has a fixed place on the line, and the line slides as one piece, so digits never run into each other.
     "3." and the first digits are centred. Once the line is full, "3." and then the oldest digits fade out on the left. */
  function layLine() {
    const { count } = game;
    const end = LEAD + count;
    const ahead = look.peek && !game.isOver ? AHEAD : 0;
    const shown = ahead ? BESIDE : SHOWN;
    const first = count >= shown ? end - shown : 0;
    cells = cells.filter(({ el, index }) => {
      const at = index < 0 ? 0 : LEAD + index;
      el.classList.toggle('gone', at < first);
      if (at < first - 5) el.remove();
      return at >= first - 5;
    });
    layGhosts(count, ahead);
    put(cursor, count);
    slid = -(first + end + (ahead || 1)) / 2;
    line.style.setProperty('--x', slid);
    return end + slid;    // where the next digit will land, in cells from the middle of the screen
  }

  /* The digits that come next, fainter the further away they are. */
  function layGhosts(count, ahead) {
    for (const [i, el] of ghosts) if (i < count || i >= count + ahead) { el.remove(); ghosts.delete(i); }
    for (const [far, digit] of [...game.next(ahead)].entries()) {
      const i = count + far;
      if (!ghosts.has(i)) {
        const el = put(make('cell ghost', digitHTML(digit)), i);
        ghosts.set(i, el);
        line.append(el);
        el.firstElementChild.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260 * feel.slow, easing: 'ease-out' });
      }
      ghosts.get(i).style.setProperty('--far', far);
    }
  }

  /* Draws the whole line at once, for a new run or a restored one. */
  function drawLine() {
    line.replaceChildren(cursor);
    ghosts.clear();
    cells = [];
    if (game.count < SHOWN) addCell(-1, '3.');
    for (let i = Math.max(0, game.count - SHOWN); i < game.count; i++) addCell(i, PI_DIGITS[i]);
    if (game.slip !== null) addCell(game.count, PI_DIGITS[game.count]).classList.add('missed');
    layLine();
    for (const { el } of cells) line.append(el);
    cursor.hidden = game.isOver;
    for (const slide of line.getAnimations()) slide.finish();       // it is simply there
  }

  /* A movement as a curve instead of a few points joined by straight lines, which would jerk at every point. at(t) says where it is, from 0 to 1.
     The browser fills in the rest at the full speed of the screen, so more points would only cost time. */
  const curve = (points, at) => Array.from({ length: points + 1 }, (_, i) => at(i / points));
  const ease = (from, to, t) => { const x = Math.max(0, Math.min(1, (t - from) / (to - from))); return x * x * (3 - 2 * x); };

  function pop(cell, delay = 0, seen = 0) {      // seen: how visible it already was
    const { from, over, ms, slow } = feel;
    const frames = [
      { opacity: seen, transform: `scale(${seen ? Math.max(from, 0.9) : from})`, easing: 'cubic-bezier(.2, .8, .3, 1)' },
      { opacity: 1, transform: `scale(${over})`, offset: 0.48, easing: 'ease-in-out' },
      { opacity: 1, transform: `scale(${1 - (over - 1) * 0.2})`, offset: 0.76, easing: 'ease-in-out' },
      { opacity: 1, transform: 'scale(1)' },
    ];
    const visible = look.scene === 'lake' ? '.d' : '.cell > .d';       // only the lake has reflections
    for (const d of cell.querySelectorAll(visible)) d.animate(frames, { duration: ms, delay: delay * slow, fill: 'backwards' });
  }

  /* A new digit takes the cursor's place, and the cursor comes back behind it. */
  let comesBack = null;
  function moveCursor() {
    comesBack?.cancel();
    comesBack = cursor.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 300 * feel.slow, easing: 'ease-in' });
  }

  /* ---------- Keys ---------- */

  const pad = $('pad');
  const keys = Object.fromEntries([...pad.children].map((el) => [el.dataset.digit, el]));

  /* A key stays down while a finger is on it, then springs back up. */
  const held = new Map();       // finger → key

  function hold(finger, key) {
    release(finger);
    held.set(finger, key);
    key.classList.add('down');
  }

  function release(finger) {
    const key = held.get(finger);
    held.delete(finger);
    if (key && ![...held.values()].includes(key)) key.classList.remove('down');
  }

  /* A key pressed without a finger goes down for a moment. */
  function tap(key) {
    hold(key, key);
    setTimeout(release, 110, key);
  }

  /* What a key does apart from moving. Its light fades, or a postmark lands on its stamp and dries. A wrong key turns red and shakes. */
  const marks = {};             // the last light or postmark of each key

  function markKey(digit, slipped) {
    const key = keys[digit];
    const { slow } = feel;
    marks[digit]?.cancel();
    if (slipped) {
      key.querySelector('.cap').animate([{ opacity: 0.75 }, { opacity: 0 }], { pseudoElement: '::before', duration: 700 * slow, easing: 'ease-out' });
      const push = 2 + 5 * (feel.ring - 0.7);
      const shaken = look.keys === 'tones' ? key.querySelector('b') : key;      // a field that moved would show a gap
      shaken.animate(curve(24, (t) => ({ transform: `translateX(${-1.5 * push * Math.exp(-3.4 * t) * Math.sin(6 * Math.PI * t) * (1 - t ** 4)}px)` })), 440 * slow);      // swings back and forth, less and less
      return;
    }
    const mark = key.querySelector('i');
    if (look.keys === 'stamps') {
      const turn = `rotate(${((digit * 7) % 5) * 6 - 14}deg)`;                  // never quite straight
      const high = Math.min(1.9, 1 + (feel.over - 1) * 5);
      marks[digit] = mark.animate([
        { opacity: 0, transform: `${turn} scale(${high})`, easing: 'ease-in' },
        { opacity: 0.9, transform: turn, offset: 0.1 },
        { opacity: 0.9, transform: turn, offset: 0.55, easing: 'ease-in' },
        { opacity: 0, transform: turn },
      ], { duration: 845 * slow });
    } else {
      marks[digit] = mark.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 380 * slow, easing: 'cubic-bezier(.3, 0, .6, 1)' });
    }
  }

  /* ---------- Vibration ----------
     Android phones buzz for as long as the Feel dial says. They refuse until a first tap has ended, so a refused buzz is tried again then.
     iPhones don't let websites buzz, but a finger that taps a switch gets one light tick. So each key gets an invisible switch on top. */

  let refused = null;

  function buzz(...pattern) {
    refused = null;
    if (!feel.buzz || !navigator.vibrate) return;
    if (!navigator.vibrate(pattern.map((ms) => Math.round(ms)))) refused = pattern;
  }
  addEventListener('click', () => { if (refused) buzz(...refused); }, true);

  if (!navigator.vibrate && 'switch' in HTMLInputElement.prototype && matchMedia('(pointer: coarse)').matches) {
    for (const key of [...pad.children]) {
      const tick = Object.assign(document.createElement('label'), { className: 'tick', innerHTML: '<input type="checkbox" switch tabindex="-1">' });
      tick.dataset.digit = key.dataset.digit;
      tick.setAttribute('aria-hidden', 'true');       // screen readers use the key itself
      pad.append(tick);
    }
  }

  /* ---------- Ripples and splashes ----------
     A few rings and drops are made once and reused, however fast you type. style.css turns them into light and petals, or puffs of fog. */

  const fx = $('fx');
  const rings = Array.from({ length: 8 }, () => fx.appendChild(make('at ring', '<i></i>')));
  const drops = Array.from({ length: 9 }, () => fx.appendChild(make('at', '<i class="drop"></i>')));
  let ringTurn = 0;

  function ripple(x, size = 1) {
    const ring = rings[ringTurn++ % rings.length];
    const s = size * feel.ring;
    ring.style.setProperty('--x', x);
    ring.firstElementChild.animate(
      [{ opacity: 0, transform: `scale(${0.12 * s})` }, { opacity: 0.75, offset: 0.12 }, { opacity: 0, transform: `scale(${s})` }],
      { duration: 900 * Math.sqrt(size) * feel.slow, easing: 'cubic-bezier(.15, .6, .35, 1)' },
    );
  }

  function splash(x) {
    ripple(x, 1.2);
    if (!look.feel) return;
    later(110, () => ripple(x, 1.9));
    drops.forEach((drop, i) => {
      const angle = (i / (drops.length - 1) - 0.5) * 2;
      const dx = angle * 46 * feel.ring;
      const up = (34 - Math.abs(angle) * 14 + (i % 3) * 7) * feel.ring;
      drop.style.setProperty('--x', x);
      drop.firstElementChild.animate(
        curve(12, (t) => ({
          opacity: 0.95 * (1 - ease(0.7, 1, t)),
          transform: `translate(${dx * t}px, ${-4 * up * t * (1 - t) + 14 * t}px) scale(${1 - t * 0.5})`,
        })),
        520 * feel.slow,
      );
    });
  }

  /* ---------- Scenes ----------
     Each scene is one picture, tall for phones and wide for everything else, and scenes.js says where things are in it.
     Each right digit adds a star or a flower. Every tenth turns on a light, or moves the cable car.
     Places are in the picture's pixels: columns from the middle, rows from the top. style.css has the size of one as --px. */

  const MARKS = 240;
  const isWide = matchMedia('(min-aspect-ratio: 3/5)');       // as in part 7 of style.css
  const inScene = (selector, name = look.scene) => document.querySelector(`#${name} ${selector}`);
  const px = (n) => `calc(${n} * var(--px))`;
  const place = (x, y) => `left:calc(50% + ${x} * var(--px));top:${px(y)}`;

  /* Loads a theme's picture in the shape this screen needs, and fades it in once it is ready to show. */
  function paint(name) {
    const img = inScene('img', name);
    const src = `art/${name}-${isWide.matches ? 'wide' : 'tall'}.webp`;
    if (img.getAttribute('src') !== src) { img.classList.remove('ready'); img.src = src; }
    return img.decode().catch(() => { /* Without the picture, the theme's colours still show. */ }).then(() => img.classList.add('ready'));
  }

  /* The stamps are one picture per theme. Until it is here, the keys are plain numbers. */
  const stamps = {};

  function loadStamps(name) {
    if (look.keys !== 'stamps') return Promise.resolve();
    stamps[name] ??= Object.assign(new Image(), { src: `art/${name}-stamps.webp` });
    return stamps[name].decode().then(() => { stamps[name].ready = true; dress(); }, () => { delete stamps[name]; });
  }
  const dress = () => pad.classList.toggle('plain', !stamps[look.scene]?.ready);

  /* Where a part of the page is in the picture. size is how large one picture pixel is on the screen. */
  function measure() {
    const art = inScene('.art').getBoundingClientRect();
    const size = art.height / ROWS;
    const middle = art.left + art.width / 2;
    return {
      size,
      find(el) {
        const { left, right, top, bottom } = el.getBoundingClientRect();
        return { left: (left - middle) / size, right: (right - middle) / size, top: (top - art.top) / size, bottom: (bottom - art.top) / size };
      },
    };
  }

  /* Picks places for the stars or flowers. Each new one is the candidate farthest from the rest (Mitchell's method),
     so the scene looks full but not crowded after 5 digits and after 200. Stars choose from fewer, or they would look like a pattern.
     The seed is fixed: the same digit always lights the same star. */
  let spots = [];

  function findSpots() {
    const { size, find } = measure();
    const view = find($(look.scene));
    if (!(view.right > view.left)) return [];
    let seed = 31415;
    const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const between = (low, high) => low + random() * (high - low);
    const { mark } = SCENES[look.scene];
    const [candidate, gap, choices, apart] = (mark === 'star' ? sky : meadow)(view, size, find, between);

    const found = [];
    for (let i = 0; i < MARKS; i++) {
      let best = null;
      let bestGap = -1;
      for (let tries = 0, good = 0; tries < 200 && good < choices; tries++) {
        const spot = candidate(i % 10 === 9);
        if (!spot) continue;
        const nearest = found.reduce((least, other) => Math.min(least, gap(spot, other)), Infinity);
        if (nearest < apart) continue;
        good += 1;
        if (nearest > bestGap) { best = spot; bestGap = nearest; }
      }
      if (!best) break;                                 // the sky is full
      found.push({ ...best, r: random() });
    }
    return found;
  }

  /* Stars stand above the mountains, where the sky is dark enough, and clear of the text at the top. */
  function sky(view, size, find, between) {
    const { edge, dusk } = SCENES[look.scene];
    const land = (x) => edge[Math.max(0, Math.min(edge.length - 1, Math.floor(x / EDGE_STEP + edge.length / 2)))];
    const topBar = find($('count').parentElement).bottom - 8 / size;
    const clear = (x) => (x - view.left) * size > 130 && (view.right - x) * size > 122 && Math.abs(x - (view.left + view.right) / 2) * size > 46;
    const candidate = () => {
      const x = between(view.left + 5 / size, view.right - 5 / size);
      const y = between(Math.max(view.top, 0) + 8 / size, dusk);
      const high = y < Math.min(land(x - 8 / size), land(x), land(x + 8 / size)) - 9 / size;
      return high && (y > topBar || clear(x)) ? { x, y, faint: y / dusk } : null;
    };
    return [candidate, (a, b) => Math.hypot(a.x - b.x, a.y - b.y), 2, 8 / size];
  }

  /* Flowers stand on the meadow: larger when nearer, never over the digits, and not hidden behind the keypad or where the scene fades. */
  function meadow(view, size, find, between) {
    const { edge, vanish, nearest } = SCENES[look.scene];
    const land = (x) => edge[Math.max(0, Math.min(edge.length - 1, Math.floor(x / EDGE_STEP + edge.length / 2)))];
    const { left, right, top, bottom: end } = find($('ground'));      // nothing, when the keypad is beside the scene
    const faded = end > top ? top + 30 * (find(pad).bottom - find(pad).top) / 256 : Infinity;
    const em = parseFloat(getComputedStyle(line).fontSize) / size;
    const { bottom: row } = find(line);
    const digits = { side: (CELL * em * (SHOWN + LEAD + 1)) / 2, top: row - 1.14 * em, bottom: row - 0.1 * em };
    const lowest = Math.log(Math.min(view.bottom, nearest) - vanish);
    const candidate = (big) => {
      const x = between(view.left, view.right);
      const y = vanish + Math.exp(between(Math.log(30), lowest));
      const h = (14 + 0.33 * (y - vanish)) * (big ? 1.35 : between(0.85, 1.15));
      const side = 0.3 * h;
      if (y < land(x) + 6 || x - side < view.left || x + side > view.right) return null;
      if (Math.abs(x) - side < digits.side && y > digits.top && y - h < digits.bottom) return null;
      if (x + side > left && x - side < right && y - 0.7 * h > faded) return null;
      return y - 0.35 * h < view.bottom ? { x, y, h } : null;
    };
    return [candidate, (a, b) => Math.hypot(a.x - b.x, 1.6 * (a.y - b.y)) / (a.h + b.h), 5, 0];
  }

  function markHTML(i) {
    const { x, y, h, r, faint } = spots[i];
    const big = i % 10 === 9;
    if (h) {
      const kind = Math.floor(r * FLOWERS);
      const turn = Math.floor(r * FLOWERS * 2) % 2;
      return `<i class="flower" style="${place(x.toFixed(1), y.toFixed(1))};--h:${h.toFixed(1)};z-index:${Math.round(y)};background-position:${(kind / (FLOWERS - 1)) * 100}% ${turn * 100}%"></i>`;
    }
    const wide = big ? 18 : 6 + Math.round(r ** 4 * 8);       // with its glow; most stars are small and a few are bright
    return `<i class="star" style="${place(x.toFixed(1), y.toFixed(1))};--d:${wide}px;opacity:${((big ? 1 : 0.6 + r * 0.4) * (1 - 0.5 * faint)).toFixed(2)}"></i>`;
  }

  /* The marks of a run, ten to a group, so that a new one doesn't make the browser arrange all the others again. */
  function marksHTML(count) {
    const marks = Array.from({ length: count }, (_, i) => markHTML(i));
    const tens = Array.from({ length: Math.ceil(count / 10) }, (_, i) => `<div class="ten">${marks.slice(i * 10, i * 10 + 10).join('')}</div>`);
    return `<div class="batch">${tens.join('')}</div>`;
  }

  function addMark() {
    if (!spots.length) return;
    const i = (game.count - 1) % spots.length;          // once the scene is full, the first one plays again
    const batch = inScene('.batch:last-child');
    if (game.count <= spots.length) {
      if (i % 10 === 0) batch.insertAdjacentHTML('beforeend', '<div class="ten"></div>');
      batch.lastElementChild.insertAdjacentHTML('beforeend', markHTML(i));
    }
    batch.children[Math.floor(i / 10)].children[i % 10].animate(
      [
        { opacity: 0, transform: 'scale(0)', easing: 'cubic-bezier(.2, .8, .3, 1)' },
        { opacity: 1, transform: `scale(${1 + (feel.over - 1) * (spots[0].h ? 1.4 : 8)})`, offset: 0.4, easing: 'ease-in-out' },
        { opacity: 1, transform: 'scale(1)' },
      ],
      { duration: 560 * feel.slow },
    );
  }

  /* The tens: a light in one more window, or the cable car one step on. It turns round where it would leave the screen. */
  function showTens() {
    const tens = Math.floor(game.count / 10);
    const layer = inScene('.marks');
    layer.querySelectorAll('.light').forEach((light, i) => light.classList.toggle('on', i < tens));
    const car = layer.querySelector('.car');
    if (!car) return;
    const { right } = measure().find($(look.scene));
    const way = SCENES[look.scene].cable.filter(([x]) => x < right - 45);
    if (!way.length) return;                                    // the page isn't on the screen yet
    const last = Math.max(1, way.length - 1);
    const [x, y] = way[last - Math.abs(last - (tens % (2 * last)))];
    car.style.setProperty('--x', x);
    car.style.setProperty('--y', y);
  }

  /* Draws all of it at once: on load, for a new theme, or when the screen changes shape. */
  const shape = () => `${document.body.clientWidth} × ${document.body.clientHeight}`;
  let drawnFor = '';

  function drawScene() {
    drawnFor = shape();
    const { lights = [], sheet = [], cable } = SCENES[look.scene];
    const { left, right } = measure().find($(look.scene));
    spots = findSpots();
    inScene('.marks').innerHTML = [
      ...lights.filter(([x, , w]) => x + w / 2 > left + 20 && x + w / 2 < right - 20).map(([x, y, w, h, atX, atY]) => (
        `<i class="light" style="${place(x, y)};width:${px(w)};height:${px(h)};background-position:${px(-atX)} ${px(-atY)};background-size:${px(sheet[0])} ${px(sheet[1])}"></i>`)),
      cable ? '<i class="car"></i>' : '',
      marksHTML(Math.min(game.count, spots.length)),
    ].join('');
    showTens();
  }

  function clearMarks() {
    const layer = inScene('.marks');
    const old = layer.lastElementChild;
    layer.insertAdjacentHTML('beforeend', marksHTML(0));
    old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 450 * feel.slow, fill: 'forwards' }).onfinish = () => old.remove();
    showTens();
  }

  /* ---------- Playing ---------- */

  /* Saved with every digit, so nothing is lost if the page reloads or the phone closes it.
     The old page can still be open while a new version loads, so a lower best never replaces a higher one. */
  function save() {
    session.set('run', game.save());
    if (game.best > savedBest()) store.set('best', game.best);
  }

  function type(digit) {
    if (view !== 'pad' || performance.now() < pausedUntil) return;
    if (helped()) game.help(true);
    const result = game.press(digit, look.shield);
    if (!result) return;
    played = true;
    save();
    markKey(digit, result === 'slip' || result === 'miss');
    if (result === 'miss') { miss(digit); return; }
    if (result === 'slip') { slip(digit); return; }

    const ten = game.count % 10 === 0;
    if (ten) buzz(feel.buzz, 50, feel.buzz * 1.4); else buzz(feel.buzz);
    const cell = addCell(game.count - 1, digit);
    const at = layLine();
    line.append(cell);
    pop(cell, 0, look.peek ? 0.6 : 0);
    moveCursor();
    ripple(at - 0.5);
    addMark();
    if (ten) showTens();
    showCounts();
    if (root.dataset.note) root.dataset.note = '';
    if (result === 'finished') { cursor.hidden = true; endRun(900); }
  }

  /* A mistake with lives left: the wrong digit drops, and you try again. For a moment nothing counts, or fast typing would lose every life at once. */
  const PAUSE = 650;
  let pausedUntil = 0;
  const lives = createLives($('lives'));

  /* Red closes in from the edges for an instant. */
  function hurt() {
    $('hurt').animate([{ opacity: 0 }, { opacity: look.feel ? 1 : 0.5, offset: 0.12 }, { opacity: 0 }], { duration: 620, easing: 'ease-out' });
  }

  function miss(typed) {
    pausedUntil = performance.now() + PAUSE;
    buzz(feel.buzz * 1.6, 60, feel.buzz * 2.4);
    hurt();
    lives.lose(game.lives, !look.feel);
    pad.animate([{ opacity: 0.5 }, { opacity: 0.5, offset: 0.7 }, { opacity: 1 }], { duration: PAUSE });
    comesBack?.cancel();
    comesBack = cursor.animate([{ opacity: 0 }, { opacity: 0, offset: 0.7 }, { opacity: 1 }], { duration: 760 * feel.slow });
    drop(typed, layLine());
    ghosts.get(game.count)?.firstElementChild.animate([{ opacity: 0 }, { opacity: 0, offset: 0.55 }, { opacity: 1 }], { duration: 760 * feel.slow });      // out of its way
    $('say').textContent = `${typed} is wrong. ${game.lives} ${game.lives === 1 ? 'life' : 'lives'} left.`;
  }

  /* The wrong digit tips over and drops into the lake, the grass or the fog, and the right one takes its place. */
  function slip(typed) {
    buzz(feel.buzz * 1.6, 60, feel.buzz * 2.4);
    const x = layLine();
    cursor.hidden = true;

    hurt();
    lives.lose(0, !look.feel);
    const right = addCell(game.count, PI_DIGITS[game.count]);
    line.append(right);
    const still = !look.feel;
    drop(typed, x);
    const arrives = still ? 480 : 440;
    pop(right, arrives);
    later(arrives + 0.4 * (feel.ms / feel.slow), () => right.classList.add('missed'));      // underlined once it can be seen
    endRun(980);
  }

  function drop(typed, x) {
    const wrong = put(make('cell', digitHTML(typed, 'wrong')), game.count);
    line.append(wrong);
    const still = !look.feel;
    const { from, over } = feel;
    wrong.firstElementChild.animate(
      still
        ? [{ opacity: 0 }, { opacity: 1, offset: 0.2 }, { opacity: 1, offset: 0.6 }, { opacity: 0 }]
        : curve(28, (t) => {
          const falls = Math.max(0, (t - 0.24) / 0.76);            // it tips over slowly, then falls faster and faster
          const size = from + (over - from) * ease(0, 0.14, t) + (1 - over) * ease(0.12, 0.3, t) - 0.1 * ease(0.8, 1, t);
          return {
            opacity: ease(0, 0.1, t) * (1 - ease(0.82, 1, t)),
            transform: `translate(${0.13 * falls ** 1.6}em, ${1.12 * falls ** 2.3}em) rotate(${95 * falls ** 1.5}deg) scale(${size})`,
          };
        }),
      { duration: 760 * feel.slow, fill: 'forwards' },
    ).onfinish = () => wrong.remove();
    later(still ? 420 : 640, () => splash(x + (still ? 0.5 : 0.95)));      // where it lands
  }

  /* ---------- Result card ---------- */

  let cardReadyAt = 0;

  function endRun(delay) {
    fillCard();
    later(delay, () => {
      if (view === 'pad') openCard();
    });
  }

  function openCard() {
    show('card');
    cardReadyAt = performance.now() + 400;      // so fast typing can't tap "Try again" by accident
    if (!touching) $('again').focus({ preventScroll: true });
  }

  function fillCard() {
    const next = game.next(10);
    $('card-score').textContent = number(game.count);
    $('card-unit').textContent = game.count === 1 ? 'digit' : 'digits';
    $('card-best').textContent = game.isPractice ? 'Practice' : game.isNewBest ? 'New best' : `Best ${number(game.best)}`;
    $('card-best').className = game.isNewBest ? 'new' : '';
    $('card-note').textContent = game.isFinished
      ? 'That is every digit this game knows.'
      : `You typed ${game.slip}. The next ${next.length > 1 ? `${next.length === 10 ? 'ten' : next.length} digits were` : 'digit was'}`;
    $('card-next').innerHTML = game.isFinished ? '' : `<b>${next[0]}</b>${next.slice(1, 5)} ${next.slice(5)}`;
    $('say').textContent = `${plural(game.count)}. ${game.isFinished ? '' : `You typed ${game.slip}, the next digit was ${next[0]}.`}`;
  }

  function restart() {
    if (view !== 'card' || performance.now() < cardReadyAt) return;
    timers.forEach(clearTimeout);
    timers = [];
    game.restart();
    game.help(helped());
    save();
    lives.show(game.lives, true);
    pausedUntil = 0;
    drawLine();
    pop(cells[0].el);
    clearMarks();
    showCounts();
    $('say').textContent = '';
    show('pad');
  }

  /* ---------- Input ---------- */

  const touchedAt = new Map();      // when each key was last touched or let go
  const keyUnder = (event) => keys[event.target.closest('[data-digit]')?.dataset.digit];

  pad.addEventListener('pointerdown', (event) => {
    const key = keyUnder(event);
    if (!key || event.button) return;
    touchedAt.set(key, performance.now());
    touching = true;
    hold(event.pointerId, key);
    type(key.dataset.digit);
  });
  pad.addEventListener('pointerup', (event) => touchedAt.set(keyUnder(event), performance.now()));
  pad.addEventListener('mousedown', (event) => event.preventDefault());     // keeps focus off the keys
  pad.addEventListener('click', (event) => {                                // keyboard and screen readers
    const key = keyUnder(event);
    if (!key || performance.now() - (touchedAt.get(key) ?? -Infinity) < 700) return;      // already counted
    touching = false;
    tap(key);
    type(key.dataset.digit);
  });

  const again = $('again');
  again.addEventListener('pointerdown', (event) => hold(event.pointerId, again));
  again.addEventListener('click', restart);
  for (const end of ['pointerup', 'pointercancel']) addEventListener(end, (event) => release(event.pointerId));

  addEventListener('keydown', (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey || event.repeat) return;
    if (/^[0-9]$/.test(event.key) && view === 'pad') { touching = false; tap(keys[event.key]); type(event.key); }
    else if (event.key === 'Enter' && view === 'card') { event.preventDefault(); restart(); }
    else if (event.key === 'Escape' && view === 'tune') closeTune();
  });

  /* ---------- Tune panel ---------- */

  function applyLook() {
    root.dataset.scene = look.scene;
    root.dataset.keys = look.keys;
    for (const name of KEYPADS) pad.classList.toggle(name, name === look.keys);
    dress();
    applyFeel();
    styleFeel();
    $(`scene-${look.scene}`).checked = true;
    $(`keys-${look.keys}`).checked = true;
  }

  /* What the dials say. While one moves, the page's own styles wait until it rests, because they make the browser go through everything again. */
  let resting = 0;
  function styleFeel() {
    clearTimeout(resting);
    root.style.setProperty('--slow', feel.slow);
    root.style.setProperty('--spring', feel.spring);
    root.style.setProperty('--dip', feel.key);
    pad.classList.toggle('quiet', !feel.buzz);
  }
  function applyFeel() {
    feel = feelOf(look.feel, look.speed);
    for (const dial of ['feel', 'speed']) {
      $(dial).value = look[dial];
      $(dial).setAttribute('aria-valuetext', Math.round(look[dial]));
      $(dial).closest('.dial').style.setProperty('--at', look[dial] / 100);
    }
  }

  function closeTune() {
    styleFeel();
    if (game.isOver) openCard(); else show('pad');
  }

  $('tune').addEventListener('change', async ({ target }) => {
    if (target.name === 'keys') {
      look.keys = target.value;
      store.set('look', look);
      for (const mark of Object.values(marks)) mark.cancel();      // a postmark from the keypad before
      loadStamps(look.scene);
      applyLook();
    }
    if (target.name !== 'scene') return;
    look.scene = target.value;
    store.set('look', look);
    await Promise.race([Promise.all([paint(look.scene), loadStamps(look.scene)]), new Promise((resolve) => setTimeout(resolve, 700))]);
    if (look.scene !== target.value) return;            // another theme was picked while this one loaded
    applyLook();
    drawScene();
  });

  $('tune').addEventListener('input', ({ target }) => {
    if (target.type !== 'range') return;
    look[target.name] = Number(target.value);
    store.set('look', look);
    applyFeel();
    clearTimeout(resting);
    resting = setTimeout(styleFeel, 120);
    sample();
  });

  /* While a dial moves, the last digit plays the new feel with its vibration, one play after another. */
  let sampledAt = -Infinity;
  let nextSample = 0;
  function sample() {
    clearTimeout(nextSample);
    const wait = sampledAt + feel.ms - performance.now();
    if (wait > 0) { nextSample = setTimeout(sample, wait); return; }
    sampledAt = performance.now();
    const { el, index } = cells.at(-1);
    buzz(feel.buzz);
    pop(el);
    ripple(slid + (index < 0 ? LEAD / 2 : LEAD + index + 0.5));
  }

  /* A dial follows the finger without steps. If you take the knob it stays where you hold it, and anywhere else it glides to your finger. */
  for (const dial of document.querySelectorAll('.dial')) {
    const input = dial.querySelector('input');
    const ruler = dial.querySelector('.ruler');
    const set = (value) => {
      const next = Math.round(Math.max(0, Math.min(100, value)) * 10) / 10;
      if (next === Number(input.value)) return;
      input.value = next;
      input.dispatchEvent(new Event('input', { bubbles: true }));
    };
    let grip = 0;           // from the finger to the middle of the knob
    let start = 0;
    const turn = (x) => { const { left, width } = ruler.getBoundingClientRect(); set(((x + grip - left) / width) * 100); };
    dial.addEventListener('pointerdown', (event) => {
      if (event.button) return;
      dial.setPointerCapture(event.pointerId);
      hold(event.pointerId, dial);
      const { left, width } = ruler.getBoundingClientRect();
      const away = left + (width * input.value) / 100 - event.clientX;
      grip = Math.abs(away) <= 24 ? away : 0;
      start = event.clientX;
      dial.classList.remove('drag');
      turn(event.clientX);
    });
    dial.addEventListener('pointermove', (event) => {
      if (held.get(event.pointerId) !== dial) return;
      if (Math.abs(event.clientX - start) > 2) dial.classList.add('drag');
      if (dial.classList.contains('drag')) turn(event.clientX);
    });
    dial.addEventListener('lostpointercapture', () => dial.classList.remove('drag'));
    dial.addEventListener('click', (event) => event.preventDefault());      // a tap on the name isn't a jump to the keyboard slider
    input.addEventListener('keydown', (event) => {
      const way = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
      if (!way) return;
      event.preventDefault();
      set(Number(input.value) + 2 * way);
    });
  }

  /* The keypads to choose from are small copies of the real one. They are made soon after the start, so that Tune opens at once. */
  function drawKeypads() {
    if (document.querySelector('.picks .pad')) return;
    for (const name of KEYPADS) {
      const small = make(`pad ${name}`, [1, 2, 3, 4, 5, 6, 7, 8, 9].map((digit) => `<span class="key"><span class="cap"><b>${digit}</b></span></span>`).join(''));
      small.setAttribute('aria-hidden', 'true');
      $(`keys-${name}`).nextElementSibling.prepend(small);
    }
  }

  $('tune-button').addEventListener('click', (event) => {
    if (view !== 'tune') {
      drawKeypads();
      show('tune');
      for (const name of Object.keys(SCENES)) { paint(name); loadStamps(name); }      // so a new theme can show at once
      return;
    }
    if (event.detail) event.currentTarget.blur();     // after a tap, so Enter doesn't reopen the panel
    closeTune();
  });

  /* ---------- The eye and the shield ----------
     The eye shows the next digits on the line. With the shield, a wrong digit does nothing at all. */

  const HELP = ['peek', 'shield'];
  const helped = () => HELP.some((name) => look[name]);

  function dressHelp() {
    for (const name of HELP) {
      root.toggleAttribute(`data-${name}`, look[name]);
      $(name).setAttribute('aria-pressed', look[name]);
    }
  }

  for (const name of HELP) {
    $(name).addEventListener('click', (event) => {
      if (event.detail) event.currentTarget.blur();     // after a tap, so Enter and Space don't press it again
      look[name] = !look[name];
      store.set('look', look);
      dressHelp();
      if (game.isOver) return;
      game.help(helped());
      if (game.count) save();
      if (name === 'peek') layLine();
      showCounts();
      $('say').textContent = !look[name] ? '' : name === 'peek' ? `Practice. The next digits are ${[...game.next(AHEAD)].join(' ')}.` : 'Practice. Wrong digits do nothing.';
    });
  }

  /* ---------- Start ---------- */

  function draw() {
    dressHelp();
    if (helped()) game.help(true);
    drawLine();
    drawScene();
    showCounts();
    if (game.isOver) { fillCard(); openCard(); } else show('pad');
  }

  applyLook();
  paint(look.scene);
  loadStamps(look.scene);
  setTimeout(drawKeypads, 1500);

  /* Picks up the run where it was: from claude.ai, which hands it over when a new version replaces the page, or as saved. */
  const resume = (handed) => !played && game.restore(handed?.run || session.get('run'));
  resume();
  draw();
  lives.show(game.lives);
  const hot = window.claude?.hot;
  hot?.snapshot?.(() => ({ run: game.save() }));
  hot?.ready?.((handed) => { if (resume(handed)) { draw(); lives.show(game.lives); } });

  let resizing = 0;
  new ResizeObserver(() => {
    clearTimeout(resizing);
    if (shape() !== drawnFor) resizing = setTimeout(() => { paint(look.scene); drawScene(); }, 120);
  }).observe(document.body);
})();

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { now, next } = require('../tools/offline.js');

const read = (file) => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');

test('sw.js knows the files as they are now', () => {
  assert.ok(now === next, 'run: node tools/offline.js');
});

test('everything the page asks for works offline', () => {
  const wanted = [...`${read('index.html')}${read('style.css')}`.matchAll(/(?:src="|url\()((?:js|art|fonts)\/[\w.-]+)/g)].map((match) => match[1]);
  assert.ok(wanted.length > 15);
  for (const file of wanted) assert.ok(now.includes(`'${file}'`), file);
});

test('the app icons exist', () => {
  for (const { src } of JSON.parse(read('app.webmanifest')).icons) assert.ok(read(src).length > 1000, src);
});

/* Run with: node --test */
const test = require('node:test');
const assert = require('node:assert/strict');
const feelOf = require('../js/feel.js');

const dial = Array.from({ length: 101 }, (_, i) => i);

test('fully soft has no bounce and no vibration', () => {
  const { from, over, spring, buzz } = feelOf(0, 50);
  assert.deepEqual([from, over, spring, buzz], [1, 1, 1, 0]);
});

test('it starts soft: a new digit swells by about 7%', () => {
  const { over, buzz } = feelOf(20, 50);
  assert.ok(over > 1.06 && over < 1.08, `swells to ${over}`);
  assert.ok(buzz >= 10 && buzz <= 15, `buzzes for ${buzz} ms`);
});

test('turning Feel up makes everything stronger at every step', () => {
  for (const name of ['over', 'spring', 'ring', 'buzz']) {
    dial.slice(1).forEach((at, i) => assert.ok(feelOf(at, 50)[name] > feelOf(dial[i], 50)[name], `${name} at ${at}`));
  }
  assert.ok(feelOf(100, 50).buzz <= 30);
  dial.slice(1).forEach((at, i) => assert.ok(feelOf(at, 50).key < feelOf(dial[i], 50).key, `a pressed key at ${at}`));
});

test('Speed goes from half to double and changes nothing else', () => {
  assert.equal(feelOf(20, 0).ms, feelOf(20, 50).ms * 2);
  assert.equal(feelOf(20, 100).ms, feelOf(20, 50).ms / 2);
  dial.slice(1).forEach((at, i) => assert.ok(feelOf(20, at).slow < feelOf(20, dial[i]).slow));
  for (const name of ['from', 'over', 'spring', 'key', 'ring', 'buzz']) assert.equal(feelOf(20, 0)[name], feelOf(20, 100)[name]);
});

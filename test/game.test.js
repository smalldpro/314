/* Run with: node --test */
const test = require('node:test');
const assert = require('node:assert/strict');
const PI_DIGITS = require('../js/pi.js');
const createGame = require('../js/game.js');

/* Types a string of digits and returns what the last one did. */
const type = (game, digits) => [...digits].map((d) => game.press(d)).at(-1);

test('the stored digits match a fresh calculation', () => {
  // Machin's formula: pi = 16 atan(1/5) - 4 atan(1/239), in whole numbers with 20 spare digits.
  const one = 10n ** BigInt(PI_DIGITS.length + 20);
  const atanInverse = (x) => {
    let term = one / x;
    let total = term;
    for (let n = 3n, sign = -1n; term > 0n; n += 2n, sign = -sign) {
      term /= x * x;
      total += sign * (term / n);
    }
    return total;
  };
  const pi = 4n * (4n * atanInverse(5n) - atanInverse(239n));
  assert.equal(PI_DIGITS.length, 10000);
  assert.equal('3' + PI_DIGITS, String(pi).slice(0, PI_DIGITS.length + 1));
});

test('right digits add up', () => {
  const game = createGame(PI_DIGITS);
  assert.equal(game.press('1'), 'right');
  assert.equal(type(game, '4159'), 'right');
  assert.equal(game.count, 5);
  assert.equal(game.isOver, false);
  assert.equal(game.last(3), '159');
  assert.equal(game.next(5), '26535');
});

test('a wrong digit costs a life, and the same digit is asked again', () => {
  const game = createGame(PI_DIGITS);
  assert.equal(type(game, '1417'), 'miss');
  assert.equal(game.count, 3);
  assert.equal(game.lives, 2);
  assert.equal(game.isOver, false);
  assert.equal(game.press('5'), 'right');
  assert.equal(game.lives, 2, 'a right digit gives no life back');
});

test('the last life ends the run, and the slip is not counted', () => {
  const game = createGame(PI_DIGITS);
  assert.equal(type(game, '141007'), 'slip');
  assert.equal(game.count, 3);
  assert.equal(game.lives, 0);
  assert.equal(game.slip, '7');
  assert.equal(game.isOver, true);
  assert.equal(game.next(10), '5926535897', 'starts with the digit that was missed');
  assert.equal(game.press('5'), null, 'nothing counts after the run is over');
  game.restart();
  assert.equal(game.lives, 3);
});

test('a run with a look at the next digits is practice and leaves the best alone', () => {
  const game = createGame(PI_DIGITS, 3);
  type(game, '14159');
  game.help(true);
  type(game, '26');
  assert.equal(game.count, 7);
  assert.equal(game.best, 5, 'what came before the look still counts');
  assert.equal(game.isNewBest, false);
  game.help(false);
  game.press('5');
  assert.equal(game.best, 5, 'closing the eye does not undo it');
  const again = createGame(PI_DIGITS, 5);
  again.restore(game.save());
  assert.equal(again.isPractice, true);
  assert.equal(again.best, 5);
  again.restart();
  assert.equal(again.isPractice, false);
  again.help(true);
  again.help(false);
  assert.equal(again.isPractice, false, 'nothing was typed yet');
});

test('with the shield a wrong digit does nothing at all', () => {
  const game = createGame(PI_DIGITS, 3);
  type(game, '14');
  game.help(true);
  for (const wrong of '0023456789') assert.equal(game.press(wrong, true), null);
  assert.equal(game.count, 2);
  assert.equal(game.lives, 3);
  assert.equal(game.isOver, false);
  assert.equal(game.press('1', true), 'right');
  assert.equal(game.press('0'), 'miss', 'without it, lives count again');
});

test('the lives survive an interruption, and a run from an older version gets all three', () => {
  const game = createGame(PI_DIGITS);
  type(game, '1410');
  const again = createGame(PI_DIGITS);
  assert.equal(again.restore(game.save()), true);
  assert.equal(again.lives, 2);
  again.restore({ count: 5, slip: null, bestBefore: 0 });
  assert.equal(again.lives, 3);
  for (const lost of [-1, 3, 99, 1.5, '1']) { again.restore({ count: 5, lost }); assert.equal(again.lives, 3, `lost: ${lost}`); }
});

test('best score only goes up, and a new best is judged against earlier runs', () => {
  const game = createGame(PI_DIGITS, 4);
  type(game, '141');
  assert.equal(game.best, 4);
  assert.equal(game.isNewBest, false);
  type(game, '59');
  assert.equal(game.best, 5);
  assert.equal(game.isNewBest, true);
  game.press('0');
  assert.equal(game.isNewBest, true, 'still a new best on the result card');

  game.restart();
  assert.equal(game.count, 0);
  assert.equal(game.slip, null);
  assert.equal(game.best, 5);
  type(game, '14159');
  assert.equal(game.isNewBest, false, 'equalling it is not beating it');
});

test('typing the last digit finishes the run', () => {
  const game = createGame('14159');
  assert.equal(type(game, '1415'), 'right');
  assert.equal(game.press('9'), 'finished');
  assert.equal(game.isOver, true);
  assert.equal(game.slip, null);
  assert.equal(game.next(10), '');
  assert.equal(game.press('2'), null);
});

test('an interrupted run comes back as it was', () => {
  const before = createGame(PI_DIGITS, 3);
  type(before, '14159');
  const after = createGame(PI_DIGITS, 5);
  assert.equal(after.restore(before.save()), true);
  assert.equal(after.count, 5);
  assert.equal(after.isNewBest, true);
  assert.equal(after.press('2'), 'right');

  type(before, '000');
  assert.equal(after.restore(before.save()), true);
  assert.equal(after.isOver, true);
  assert.equal(after.slip, '0');
});

test('nonsense is not restored', () => {
  const game = createGame(PI_DIGITS, 2);
  type(game, '14');
  for (const bad of [null, {}, { count: -1 }, { count: 1.5 }, { count: 1e9 }, { count: '3' },
    { count: 2, slip: 'x' }, { count: 2, slip: '1' }]) {
    assert.equal(game.restore(bad), false);
  }
  assert.equal(game.count, 2);
  assert.equal(game.isOver, false);
});

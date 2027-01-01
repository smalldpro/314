/* The rules of a run. Nothing here touches the page, so test/game.test.js can run it.

   Type the digits of pi in order. Each right one adds to the count.
   A wrong digit costs a life, and you try that digit again. The last life ends the run.
   Looking at the next digits makes it a practice run: it can't raise the best any more. */
function createGame(digits, savedBest = 0, LIVES = 3) {
  let count = 0;             // right digits so far in this run
  let lost = 0;              // lives lost in this run
  let slip = null;           // the wrong digit that ended it
  let peeked = false;        // the next digits were shown in this run
  let best = savedBest;      // includes the run in progress
  let bestBefore = savedBest;

  return {
    get count() { return count; },
    get lives() { return LIVES - lost; },
    get slip() { return slip; },
    get best() { return best; },
    get isPractice() { return peeked; },
    get isNewBest() { return !peeked && count > bestBefore; },
    get isFinished() { return count === digits.length; },
    get isOver() { return slip !== null || count === digits.length; },

    /* Returns 'right', 'miss', 'slip' or 'finished', or null if the run was already over. */
    press(digit) {
      if (this.isOver) return null;
      if (digit !== digits[count]) {
        lost += 1;
        if (lost < LIVES) return 'miss';
        slip = digit;
        return 'slip';
      }
      count += 1;
      if (!peeked) best = Math.max(best, count);
      return this.isFinished ? 'finished' : 'right';
    },

    /* The last n digits typed, and the n that come next. */
    last(n) { return digits.slice(Math.max(0, count - n), count); },
    next(n) { return digits.slice(count, count + n); },

    /* The next digits come into view, or go. Before the first digit there is nothing to spoil yet. */
    peek(on) {
      if (on && !this.isOver) peeked = true;
      if (!on && count === 0) peeked = false;
    },

    restart() {
      count = 0;
      peeked = false;
      lost = 0;
      slip = null;
      bestBefore = best;
    },

    /* Puts back a run that was interrupted. Ignores anything that can't be a real run. */
    restore(saved) {
      const { count: c, slip: s = null, lost: l = 0, bestBefore: b = bestBefore, peeked: p = false } = saved || {};
      if (!Number.isInteger(c) || c < 0 || c > digits.length) return false;
      if (s !== null && (!/^[0-9]$/.test(s) || c === digits.length || s === digits[c])) return false;
      count = c;
      slip = s;
      lost = s !== null ? LIVES : Number.isInteger(l) && l >= 0 && l < LIVES ? l : 0;
      peeked = p === true;
      if (!peeked) best = Math.max(best, count);
      bestBefore = Number.isInteger(b) && b >= 0 ? Math.min(b, best) : bestBefore;
      return true;
    },

    save() { return { count, slip, lost, bestBefore, ...(peeked && { peeked }) }; },
  };
}

if (typeof module === 'object') module.exports = createGame;

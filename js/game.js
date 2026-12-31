/* The rules of a run. Nothing here touches the page, so test/game.test.js can run it.

   Type the digits of pi in order. Each right one adds to the count.
   A wrong digit costs a life, and you try that digit again. The last life ends the run. */
function createGame(digits, savedBest = 0, LIVES = 3) {
  let count = 0;             // right digits so far in this run
  let lost = 0;              // lives lost in this run
  let slip = null;           // the wrong digit that ended it
  let best = savedBest;      // includes the run in progress
  let bestBefore = savedBest;

  return {
    get count() { return count; },
    get lives() { return LIVES - lost; },
    get slip() { return slip; },
    get best() { return best; },
    get isNewBest() { return count > bestBefore; },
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
      best = Math.max(best, count);
      return this.isFinished ? 'finished' : 'right';
    },

    /* The last n digits typed, and the n that come next. */
    last(n) { return digits.slice(Math.max(0, count - n), count); },
    next(n) { return digits.slice(count, count + n); },

    restart() {
      count = 0;
      lost = 0;
      slip = null;
      bestBefore = best;
    },

    /* Puts back a run that was interrupted. Ignores anything that can't be a real run. */
    restore(saved) {
      const { count: c, slip: s = null, lost: l = 0, bestBefore: b = bestBefore } = saved || {};
      if (!Number.isInteger(c) || c < 0 || c > digits.length) return false;
      if (s !== null && (!/^[0-9]$/.test(s) || c === digits.length || s === digits[c])) return false;
      count = c;
      slip = s;
      lost = s !== null ? LIVES : Number.isInteger(l) && l >= 0 && l < LIVES ? l : 0;
      best = Math.max(best, count);
      bestBefore = Number.isInteger(b) && b >= 0 ? Math.min(b, best) : bestBefore;
      return true;
    },

    save() { return { count, slip, lost, bestBefore }; },
  };
}

if (typeof module === 'object') module.exports = createGame;

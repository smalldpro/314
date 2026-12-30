/* Turns the two dials in Tune into sizes, times and vibration lengths.
   Nothing here touches the page, so test/feel.test.js can run it.

   The Feel dial blends these three, from soft to poppy:
     from, over   size of a new digit when it appears, and at the top of its bounce
     ms           how long that takes at normal speed
     spring       how far keys and digits overshoot when they move (1 is not at all)
     key          size of a pressed key
     ring         size of ripples and splashes
     buzz         vibration for one digit, in milliseconds */
const FEEL = [
  { from: 1, over: 1, ms: 240, spring: 1, key: 0.94, ring: 0.7, buzz: 8 },
  { from: 0.7, over: 1.18, ms: 300, spring: 1.6, key: 0.87, ring: 1, buzz: 19 },
  { from: 0.4, over: 1.38, ms: 380, spring: 2.2, key: 0.78, ring: 1.5, buzz: 30 },
];

/* Both dials go from 0 to 100. Speed runs from half to double, with normal speed at 50. */
function feelOf(feel, speed) {
  const at = feel / 50;
  const [a, b] = at < 1 ? [FEEL[0], FEEL[1]] : [FEEL[1], FEEL[2]];
  const share = at < 1 ? at : at - 1;
  const blend = Object.fromEntries(Object.keys(a).map((key) => [key, a[key] + (b[key] - a[key]) * share]));
  const slow = 2 ** ((50 - speed) / 50);      // every time is multiplied by this
  return { ...blend, slow, ms: blend.ms * slow, buzz: feel > 0 ? blend.buzz : 0 };
}

if (typeof module === 'object') module.exports = feelOf;

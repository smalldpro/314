/* The lives. Each theme has its own film of how one is lost, made by tools/scenes/lives.py: 96 pictures in 8 rows of 12.
   They play at 120 a second, which is as fast as any phone can show them, and the Speed dial leaves them alone.
   The first shows a whole life and the last a lost one (class "out" in style.css). A life never leaves its place. */
function createLives(box) {
  const PICTURES = 96, ACROSS = 12, DOWN = 8, MS = 800;
  const at = (n) => `translate(${(-100 / ACROSS) * (n % ACROSS)}%, ${(-100 / DOWN) * Math.floor(n / ACROSS)}%)`;
  const film = Array.from({ length: PICTURES }, (_, n) => ({ transform: at(n), easing: 'steps(1, end)' }));
  const say = (left) => box.setAttribute('aria-label', `${left} ${left === 1 ? 'life' : 'lives'} left`);
  const lives = Array.from({ length: 3 }, () => box.appendChild(Object.assign(document.createElement('span'), { className: 'life', innerHTML: '<i></i>' })));

  return {
    /* Shows the lives as they are. With fresh, they fade in for a new run. */
    show(left, fresh) {
      lives.forEach((life, i) => { life.classList.toggle('out', i >= left); for (const a of life.firstChild.getAnimations()) a.cancel(); });
      if (fresh) box.animate([{ opacity: 0 }, { opacity: 1 }], 400);
      say(left);
    },
    /* Loses one. left is how many remain. When calm, it changes without the film. */
    lose(left, calm) {
      const life = lives[left];
      if (!life) return;
      life.classList.add('out');
      say(left);
      if (calm) life.animate([{ opacity: 0.2 }, { opacity: 1 }], 400);
      else life.firstChild.animate(film, MS);
    },
  };
}

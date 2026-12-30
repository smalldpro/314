/* On a website, sw.js keeps the game on the phone. A file you open yourself, claude.ai and the Android app do without it. */
if ('serviceWorker' in navigator && location.protocol.startsWith('http') && window === top && !window.Capacitor) {
  addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => { /* It still works online. */ }));
}

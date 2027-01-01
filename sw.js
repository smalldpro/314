/* Keeps the whole game on the phone, so it opens at once and works offline.
   A new version loads in the background and shows the next time the game is opened, so files of two versions never mix. */
// These two lines come from tools/offline.js
const VERSION = '921bcb43c0b2';
const FILES = ['index.html', 'style.css', 'app.webmanifest', 'art/icon-192.png', 'js/feel.js', 'js/game.js', 'js/lives.js', 'js/offline.js', 'js/pi.js', 'js/scenes.js', 'js/ui.js', 'fonts/nunito-700.woff2', 'fonts/nunito-800.woff2', 'art/car.webp', 'art/flowers.webp', 'art/grain.webp', 'art/lake-drift.webp', 'art/lake-lights.webp', 'art/lake-lives.webp', 'art/lake-postmark.webp', 'art/lake-small.webp', 'art/lake-stamps.webp', 'art/lake-tall.webp', 'art/lake-wide.webp', 'art/meadow-drift.webp', 'art/meadow-lives.webp', 'art/meadow-postmark.webp', 'art/meadow-small.webp', 'art/meadow-stamps.webp', 'art/meadow-tall.webp', 'art/meadow-wide.webp', 'art/sunset-drift.webp', 'art/sunset-lights.webp', 'art/sunset-lives.webp', 'art/sunset-postmark.webp', 'art/sunset-small.webp', 'art/sunset-stamps.webp', 'art/sunset-tall.webp', 'art/sunset-wide.webp'];
const NAME = `pi-game-${VERSION}`;

addEventListener('install', (event) => {
  event.waitUntil(caches.open(NAME).then((cache) => cache.addAll(FILES.map((file) => new Request(file, { cache: 'reload' })))));
});

addEventListener('activate', (event) => {
  event.waitUntil(caches.keys().then((names) => Promise.all(names.filter((name) => name.startsWith('pi-game-') && name !== NAME).map((name) => caches.delete(name)))));
});

addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET' || !request.url.startsWith(registration.scope)) return;
  const wanted = request.mode === 'navigate' ? 'index.html' : request;
  event.respondWith(caches.open(NAME).then((cache) => cache.match(wanted, { ignoreSearch: true })).then((kept) => kept || fetch(request)));
});

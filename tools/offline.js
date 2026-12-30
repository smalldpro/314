/* Writes the list of files at the top of sw.js, so that the game works offline. Run it after every change: node tools/offline.js
   The version changes with the files. That is how a phone notices that there is something new. */
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');

const game = path.join(__dirname, '..');
const inside = (folder, end) => fs.readdirSync(path.join(game, folder)).filter((file) => file.endsWith(end)).sort().map((file) => `${folder}/${file}`);
const files = ['index.html', 'style.css', 'app.webmanifest', 'art/icon-192.png', ...inside('js', '.js'), ...inside('fonts', '.woff2'), ...inside('art', '.webp')];

const hash = createHash('sha256');
for (const file of files) hash.update(file).update(fs.readFileSync(path.join(game, file)));
const list = `const VERSION = '${hash.digest('hex').slice(0, 12)}';\nconst FILES = ${JSON.stringify(files).replaceAll('"', "'").replaceAll("','", "', '")};\n`;

const worker = path.join(game, 'sw.js');
const now = fs.readFileSync(worker, 'utf8');
const next = now.replace(/const VERSION = [^\n]*\nconst FILES = [^\n]*\n/, () => list);
if (require.main === module) fs.writeFileSync(worker, next);
module.exports = { now, next };

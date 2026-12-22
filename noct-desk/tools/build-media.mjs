// Builds src/media.js for a deploy: node tools/build-media.mjs DIR_WITH_JPEGS OUT_FILE
// Write OUT_FILE outside the repository: images are not committed here.
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { THEMES } from '../src/channel.js';

const [dir, out] = process.argv.slice(2);
const media = Object.fromEntries(readdirSync(dir).filter((f) => f.endsWith('.jpg')).map((f) => [f, readFileSync(join(dir, f)).toString('base64')]));
const missing = Object.values(THEMES).map((t) => t.photo).filter((p) => !media[p]);
if (missing.length) throw new Error(`missing season avatars: ${missing.join(', ')}`);
writeFileSync(out, `export const MEDIA = ${JSON.stringify(media)};\n`);
console.log(`${Object.keys(media).length} assets, ${(JSON.stringify(media).length / 1e6).toFixed(2)} MB`);

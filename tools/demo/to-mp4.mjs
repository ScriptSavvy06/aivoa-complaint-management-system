/**
 * Convert the recorded WebM into an MP4 that plays anywhere.
 *
 * Playwright records WebM, which Chrome and Firefox handle but PowerPoint,
 * QuickTime and WhatsApp do not. Playwright already ships an ffmpeg binary for
 * its own recording, so we reuse it rather than asking anyone to install one.
 *
 *   node to-mp4.mjs
 */

import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, 'output');

function findFfmpeg() {
  const roots = [
    path.join(os.homedir(), 'AppData', 'Local', 'ms-playwright'),
    path.join(os.homedir(), '.cache', 'ms-playwright'),
    path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright'),
  ];
  for (const root of roots) {
    if (!fs.existsSync(root)) continue;
    for (const dir of fs.readdirSync(root)) {
      if (!dir.startsWith('ffmpeg-')) continue;
      for (const name of ['ffmpeg-win64.exe', 'ffmpeg-mac', 'ffmpeg-linux', 'ffmpeg']) {
        const candidate = path.join(root, dir, name);
        if (fs.existsSync(candidate)) return candidate;
      }
    }
  }
  return null;
}

const webm = path.join(OUT, 'aivoa-complaint-system-demo.webm');
if (!fs.existsSync(webm)) {
  console.error(`No recording at ${webm}. Run: node record-demo.mjs`);
  process.exit(1);
}

const ffmpeg = findFfmpeg();
if (!ffmpeg) {
  console.error(
    'No ffmpeg found. The .webm plays in any browser and uploads fine to\n' +
      'Google Drive or YouTube, so conversion is optional.',
  );
  process.exit(1);
}

const mp4 = path.join(OUT, 'aivoa-complaint-system-demo.mp4');
console.log('Converting to MP4 ...');

execFileSync(
  ffmpeg,
  [
    '-y',
    '-i', webm,
    // yuv420p + even dimensions: without both, QuickTime and Windows Media
    // Player refuse the file even though ffmpeg wrote it happily.
    '-c:v', 'libx264',
    '-preset', 'slow',
    '-crf', '23',
    '-pix_fmt', 'yuv420p',
    '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2',
    '-movflags', '+faststart',
    mp4,
  ],
  { stdio: ['ignore', 'ignore', 'pipe'] },
);

const mb = (f) => (fs.statSync(f).size / 1024 / 1024).toFixed(1);
console.log(`\n  WebM: ${mb(webm)} MB`);
console.log(`  MP4:  ${mb(mp4)} MB  ->  ${mp4}`);

/**
 * Convert the recorded WebM into an MP4 that plays anywhere.
 *
 * Playwright records WebM, which Chrome and Firefox handle but PowerPoint,
 * QuickTime and WhatsApp do not.
 *
 * Playwright ships its own ffmpeg, but it is built with --disable-everything
 * and only knows VP8 and WebM -- it cannot produce H.264 at all. So this uses
 * the full static build from the `ffmpeg-static` package, falling back to a
 * system ffmpeg if one is on PATH.
 *
 *   node to-mp4.mjs
 */

import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, 'output');

function findFfmpeg() {
  // ffmpeg-static resolves to a full build with libx264.
  try {
    const require = createRequire(import.meta.url);
    const binary = require('ffmpeg-static');
    if (binary && fs.existsSync(binary)) return binary;
  } catch {
    /* not installed -- fall through */
  }

  // A system ffmpeg, if the user has one.
  for (const candidate of ['ffmpeg', 'ffmpeg.exe']) {
    try {
      execFileSync(candidate, ['-version'], { stdio: 'ignore' });
      return candidate;
    } catch {
      /* keep looking */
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
    // 'medium' rather than 'slow': this is screen content -- large flat areas
    // and sharp text -- where the extra motion search 'slow' pays for buys
    // almost nothing, but roughly doubles a 14-minute encode.
    '-preset', 'medium',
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

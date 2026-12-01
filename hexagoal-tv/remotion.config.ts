import {existsSync} from 'node:fs';
import {Config} from '@remotion/cli/config';

// Environnement cloud : Chromium headless préinstallé (pas d'accès au CDN Remotion).
// En local, rien à faire : Remotion télécharge son propre navigateur.
const CLOUD_BROWSER =
  '/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell';
const browser = process.env.REMOTION_BROWSER ?? (existsSync(CLOUD_BROWSER) ? CLOUD_BROWSER : null);
if (browser) {
  Config.setBrowserExecutable(browser);
}
Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);

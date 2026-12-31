// Starts the app on an empty, temporary database: never the one of development, nor its settings.
import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { preview } from 'vite';

const FRONTEND = fileURLToPath(new URL('../..', import.meta.url));
const BACKEND = path.join(FRONTEND, '../backend');
// Not those of development, which may be running.
const API_PORT = 8123;
const WEB_PORT = 4323;
export const APP_URL = `http://localhost:${WEB_PORT}`;

export async function startApp() {
  const folder = mkdtempSync(path.join(tmpdir(), 'quel-talent-help-'));
  const env = {
    ...process.env,
    DATABASE_URL: `sqlite+aiosqlite:///${path.join(folder, 'help.db').replaceAll('\\', '/')}`,
    UPLOAD_PATH: path.join(folder, 'uploads'),
    AUTH0_DOMAIN: '', // the mock login
    SMTP_HOST: '', // no email
    MAILING_SEND_INTERVAL_SECONDS: '0', // nor those of the sandbox, only logged
    HOME_URL: APP_URL,
    LOGO_URL: `${APP_URL}/logo.png`,
  };
  let api;
  let apiLog = '';
  let web;
  const stop = async () => {
    await web?.close();
    if (api && api.exitCode === null) {
      const exited = new Promise((resolve) => api.once('exit', resolve));
      // On Windows, `uv` would leave the server it started behind.
      if (process.platform === 'win32') spawnSync('taskkill', ['/pid', api.pid, '/t', '/f']);
      else api.kill();
      await exited;
    }
    rmSync(folder, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  };

  try {
    // Independent, and the build is the longest: together.
    await Promise.all([
      run('uv', ['run', '--no-sync', 'migrate'], { cwd: BACKEND, env }),
      run(
        process.execPath,
        ['node_modules/@angular/cli/bin/ng.js', 'build', '--output-path', path.join(folder, 'web')],
        // CI: without the build cache, which `npm start` may be using.
        { cwd: FRONTEND, env: { ...process.env, CI: 'true' } },
      ),
    ]);
    api = spawn(
      'uv',
      [
        'run',
        '--no-sync',
        '--project',
        BACKEND,
        'uvicorn',
        'app.main:app',
        '--port',
        `${API_PORT}`,
      ],
      { cwd: folder, env, stdio: ['ignore', 'ignore', 'pipe'] }, // out of reach of backend/.env
    );
    api.stderr.on('data', (data) => (apiLog = (apiLog + data).slice(-5000)));
    web = await preview({
      configFile: false,
      root: folder,
      logLevel: 'warn',
      build: { outDir: 'web/browser' },
      preview: {
        port: WEB_PORT,
        strictPort: true,
        proxy: { '/api': { target: `http://127.0.0.1:${API_PORT}`, ws: true } }, // ws: the moodboard
      },
    });
    await waitFor(`http://127.0.0.1:${API_PORT}/api/v1/health`, api);
    return stop;
  } catch (error) {
    await stop();
    if (apiLog) console.error(apiLog);
    throw error;
  }
}

function run(command, args, options) {
  return new Promise((resolve, reject) => {
    let output = '';
    const child = spawn(command, args, { ...options, stdio: ['ignore', 'pipe', 'pipe'] });
    child.stdout.on('data', (data) => (output += data));
    child.stderr.on('data', (data) => (output += data));
    child.on('error', reject);
    child.on('exit', (code) =>
      code === 0 ? resolve() : reject(new Error(`${command} ${args.join(' ')} failed:\n${output}`)),
    );
  });
}

async function waitFor(url, child) {
  for (let i = 0; i < 150; i++) {
    if (child.exitCode !== null) throw new Error('The API stopped');
    if (
      await fetch(url).then(
        (response) => response.ok,
        () => false,
      )
    )
      return;
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`No answer from ${url}`);
}

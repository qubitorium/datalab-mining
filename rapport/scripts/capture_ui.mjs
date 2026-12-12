import { createRequire } from 'module';
import { spawn } from 'child_process';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
const { chromium } = require('/usr/lib/node_modules/@playwright/cli/node_modules/playwright-core/index.js');

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '../..');
const OUT = path.join(ROOT, 'rapport/assets/screenshots');
const PORT = 5057;
const BASE = `http://127.0.0.1:${PORT}`;
const SID = 'report-light-demo';
const SID_PCA = 'report-light-pca';

async function waitForHealth(timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`${BASE}/api/health`);
      if (res.ok) return;
    } catch {}
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error('Flask server did not become healthy in time');
}

async function apiPost(urlPath, body, sid = SID) {
  const res = await fetch(`${BASE}${urlPath}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Session-Id': sid },
    body: JSON.stringify(body || {}),
  });
  if (!res.ok) throw new Error(`POST ${urlPath} failed: ${res.status} ${await res.text()}`);
  return res.json();
}

async function ensureLight(page) {
  await page.evaluate(() => {
    document.documentElement.setAttribute('data-theme', 'light');
    try { localStorage.setItem('datalab-theme', 'light'); } catch {}
  });
  await page.waitForTimeout(350);
}

async function main() {
  console.log('Starting DataLab Flask server on port', PORT);
  const srv = spawn('uv', ['run', 'python', 'app.py'], {
    cwd: path.join(ROOT, 'backend'),
    env: { ...process.env, PORT: String(PORT) },
    stdio: ['ignore', 'pipe', 'pipe'],
  });

  let browser;
  try {
    await waitForHealth();
    browser = await chromium.launch({
      executablePath: '/usr/bin/chromium',
      headless: true,
      args: ['--no-sandbox', '--disable-gpu', '--font-render-hinting=none'],
    });

    const ctx = await browser.newContext({
      viewport: { width: 1440, height: 860 },
      deviceScaleFactor: 2,
    });
    await ctx.addInitScript((sid) => {
      try {
        sessionStorage.setItem('datalab-session-id', sid);
        localStorage.setItem('datalab-theme', 'light');
        document.documentElement.setAttribute('data-theme', 'light');
      } catch {}
    }, SID);

    const page = await ctx.newPage();

    // 1. Landing Page — Swiss Archival Light
    await page.goto(`${BASE}/`, { waitUntil: 'networkidle' });
    await ensureLight(page);
    await page.waitForTimeout(450);
    await page.screenshot({ path: path.join(OUT, 'ui_landing_light.png') });
    console.log('Captured ui_landing_light.png');

    // 2. Step 03 Preprocessing + Step 05 Evaluation Arena (Light) on housing_data2.csv
    await apiPost('/api/dataset/load-sample', { sample_id: 'housing_csv' }, SID);
    await apiPost('/api/preprocess/quick-macro', { target_col: 'furnishingstatus', test_size: 0.20, norm_method: 'zscore' }, SID);
    await apiPost('/api/models/knn/sweep', { k_max: 20, cv: 5 }, SID);
    await apiPost('/api/models/knn/train', { k: 19 }, SID);
    await apiPost('/api/models/naive-bayes/train', { variant: 'gaussian' }, SID);
    await apiPost('/api/models/tree/sweep', { algorithm: 'c45' }, SID);
    await apiPost('/api/models/tree/train', { algorithm: 'c45', max_depth: 3 }, SID);
    await apiPost('/api/models/tree/sweep', { algorithm: 'cart' }, SID);
    await apiPost('/api/models/tree/train', { algorithm: 'cart', max_depth: 3 }, SID);

    await page.goto(`${BASE}/studio`, { waitUntil: 'networkidle' });
    await ensureLight(page);

    // Step 03 Prétraitement (Light)
    await page.getByRole('button', { name: /03.*Prétraitement/i }).first().click();
    await page.waitForTimeout(550);
    await page.screenshot({ path: path.join(OUT, 'ui_preprocess_light.png') });
    console.log('Captured ui_preprocess_light.png');

    // Step 05 Évaluation Arena (Light)
    await page.getByRole('button', { name: /05.*Évaluation/i }).first().click();
    await page.waitForTimeout(900);
    await page.screenshot({ path: path.join(OUT, 'ui_evaluate_light.png') });
    console.log('Captured ui_evaluate_light.png');

    // 3. Step 05 3D PCA Orbit Viewport (Light) on diabete.csv
    await apiPost('/api/dataset/load-sample', { sample_id: 'diabete_csv' }, SID_PCA);
    await apiPost('/api/preprocess/quick-macro', { target_col: 'class', test_size: 0.20, norm_method: 'zscore' }, SID_PCA);
    await apiPost('/api/models/knn/train', { k: 17 }, SID_PCA);
    await apiPost('/api/models/naive-bayes/train', { variant: 'gaussian' }, SID_PCA);
    await apiPost('/api/models/tree/train', { algorithm: 'c45', max_depth: 3 }, SID_PCA);
    await apiPost('/api/models/tree/train', { algorithm: 'cart', max_depth: 3 }, SID_PCA);

    const ctx2 = await browser.newContext({
      viewport: { width: 1440, height: 860 },
      deviceScaleFactor: 2,
    });
    await ctx2.addInitScript((sid) => {
      try {
        sessionStorage.setItem('datalab-session-id', sid);
        localStorage.setItem('datalab-theme', 'light');
        document.documentElement.setAttribute('data-theme', 'light');
      } catch {}
    }, SID_PCA);
    const page2 = await ctx2.newPage();
    await page2.goto(`${BASE}/studio`, { waitUntil: 'networkidle' });
    await ensureLight(page2);
    await page2.getByRole('button', { name: /05.*Évaluation/i }).first().click();
    await page2.waitForTimeout(1100);
    const canvas = page2.locator('canvas').first();
    if (await canvas.count()) {
      await canvas.scrollIntoViewIfNeeded();
      await page2.waitForTimeout(300);
      await page2.evaluate(() => window.scrollBy(0, -140));
      const btn3d = page2.getByRole('button', { name: /3D|Orbite 3D/i }).first();
      if (await btn3d.count()) {
        await btn3d.click();
        await page2.waitForTimeout(750);
      }
      await page2.screenshot({ path: path.join(OUT, 'ui_pca_3d_light.png') });
      console.log('Captured ui_pca_3d_light.png');
    }
  } finally {
    if (browser) await browser.close();
    srv.kill('SIGTERM');
    await new Promise((r) => setTimeout(r, 300));
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

import { createServer } from 'vitepress';
import { chromium } from 'playwright-core';
const s = await createServer('.', { port: 5173, strictPort: true }); await s.listen();
const b = await chromium.launch({ channel: 'msedge' });
try {
  const p = await b.newPage(); const bad = [];
  p.on('response', r => r.status() >= 400 && bad.push(r.status() + ' ' + r.url()));
  p.on('console', m => m.type() === 'error' && bad.push(m.text()));
  for (const u of ['http://localhost:4200/help/expenses-and-incomes#review', 'http://localhost:4200/help/']) {
    const r = await p.goto(u); await p.waitForTimeout(2500);
    console.log(r.status(), u, await p.locator('h1').first().innerText(), 'images', await p.evaluate(() => [...document.images].filter(i => i.complete && i.naturalWidth).length));
  }
  console.log(bad);
} finally { await b.close(); await s.close(); process.exit(); }

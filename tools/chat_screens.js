// Capture the gift helper (Ndihmësi i dhuratave) on kutablej.com as phone screenshots, for promo videos.
// Usage: node tools/chat_screens.js <out-dir> "<question>"
const fs = require('fs');
const { chromium, devices } = require('playwright');

(async () => {
  const out = process.argv[2] || 'promo/chatbot/screens';
  const q = process.argv[3] || 'dhuratë për babain, i pëlqen kafeja, deri 5000 lekë';
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const ctx = await b.newContext({ ...devices['iPhone 13'], locale: 'sq-AL' });
  const p = await ctx.newPage();
  const shot = (name) => p.screenshot({ path: `${out}/${name}.png` });
  const imagesLoaded = () => p.waitForFunction(() => [...document.images].every(i => i.complete), null, { timeout: 20000 }).catch(() => {});

  await p.goto('https://kutablej.com/', { waitUntil: 'networkidle', timeout: 90000 });
  const rej = p.getByRole('button', { name: 'Refuzo' });
  if (await rej.count()) await rej.first().click();
  await imagesLoaded();
  await shot('00-home');
  await p.getByRole('button', { name: /Gjej një dhuratë/ }).click();
  await p.waitForTimeout(800);
  await shot('01-open');
  const box = p.getByPlaceholder('Shkruaj këtu…');
  await box.click();
  const steps = 14;
  for (let k = 1; k <= steps; k++) {
    await box.fill(q.slice(0, Math.round(q.length * k / steps)));
    await shot(`02-type-${String(k).padStart(2, '0')}`);
  }
  await box.press('Enter');
  await p.waitForTimeout(400);
  await shot('03-thinking');
  await p.waitForLoadState('networkidle').catch(() => {});
  await p.waitForTimeout(2500);
  await imagesLoaded();
  await shot('04-answer');
  await p.mouse.move(195, 450);
  for (let k = 1; k <= 4; k++) {
    await p.mouse.wheel(0, 520);
    await p.waitForTimeout(900);
    await imagesLoaded();
    await shot(`05-scroll-${k}`);
  }
  const text = await p.locator('body').innerText();
  const i = text.indexOf('Ndihmësi i dhuratave');
  fs.writeFileSync(`${out}/chat.txt`, `${q}\n\n${text.slice(i, i + 3000)}`);
  await b.close();
})();

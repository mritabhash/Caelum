// End-to-end user journey on desktop and mobile viewports.
// Usage: BASE_URL=http://127.0.0.1:8080 node tests/e2e/flow.mjs
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const BASE = process.env.BASE_URL || 'http://127.0.0.1:8080';
const OUT = new URL('./screenshots/', import.meta.url).pathname;
mkdirSync(OUT, { recursive: true });

const viewports = {
  desktop: { width: 1366, height: 900 },
  mobile: { width: 390, height: 844, isMobile: true, hasTouch: true, deviceScaleFactor: 2 },
};

function assert(cond, msg) { if (!cond) throw new Error('Assertion failed: ' + msg); }

async function journey(name, vp) {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: vp.width, height: vp.height }, isMobile: vp.isMobile, hasTouch: vp.hasTouch, deviceScaleFactor: vp.deviceScaleFactor ?? 1 });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  const shot = (s) => page.screenshot({ path: `${OUT}${name}-${s}.png`, fullPage: s !== 'chat' });

  await page.goto(BASE + '/');
  await page.getByRole('link', { name: /Begin with your birth details/ }).waitFor();
  await page.waitForTimeout(400);
  await shot('01-welcome');

  await page.getByRole('link', { name: /Begin with your birth details/ }).click();
  await page.getByLabel('Your name').fill('Asha');
  await page.getByRole('button', { name: 'Continue' }).click();
  await page.getByLabel('Date of birth').fill('1990-08-15');
  await page.getByLabel('Time of birth').fill('06:30');
  await shot('02-onboarding-time');
  await page.getByRole('button', { name: 'Continue' }).click();
  await page.getByRole('combobox', { name: 'Birthplace' }).fill('Kolk');
  await page.getByRole('option', { name: /Kolkata/ }).click();
  await shot('03-onboarding-place');
  await page.getByRole('button', { name: 'Continue' }).click();
  await page.getByText('Vedic', { exact: true }).click();
  await page.getByRole('button', { name: 'Career' }).click();
  await page.getByRole('button', { name: 'Draw my chart' }).click();

  await page.waitForURL(/#\/home/);
  await page.locator('.insight-text').waitFor();
  const insight = await page.locator('.insight-text').innerText();
  assert(insight.includes('Moon'), 'daily insight rendered');
  await page.waitForTimeout(300);
  await shot('04-home');

  await page.goto(BASE + '/#/chart');
  await page.locator('.kundli').waitFor();
  assert(await page.getByText('Simha').first().isVisible(), 'Vedic lagna Simha shown');
  await shot('05-chart-vedic');
  await page.getByRole('radio', { name: 'South Indian' }).click();
  await page.locator('.kundli').waitFor();
  await page.getByRole('radio', { name: 'Western' }).first().click();
  await page.locator('.wheel svg').waitFor();
  assert(await page.getByText('Virgo').first().isVisible(), 'Western rising Virgo shown');
  await shot('06-chart-western');

  await page.goto(BASE + '/#/chat');
  await page.getByText('Ask anything about your chart').waitFor();
  await shot('07-chat-empty');
  await page.getByLabel('Ask about your chart…').fill('What does my chart say about my career?');
  await page.getByRole('button', { name: 'Send' }).click();
  await page.getByRole('button', { name: 'Regenerate' }).waitFor({ timeout: 20000 });
  const reply = await page.locator('.msg.assistant').last().innerText();
  assert(reply.includes('Leo') || reply.includes('Simha') || reply.includes('Virgo'), 'chart-grounded reply');
  await shot('08-chat-reply');

  // stop mid-stream
  await page.getByLabel('Ask about your chart…').fill('Tell me about relationships in depth');
  await page.getByRole('button', { name: 'Send' }).click();
  await page.getByRole('button', { name: 'Stop' }).click();
  await page.getByText('Stopped').waitFor({ timeout: 10000 });

  // add partner and compare
  await page.goto(BASE + '/#/profiles');
  await page.getByRole('button', { name: 'Add a profile' }).click();
  await page.getByLabel('Name', { exact: true }).fill('Ravi');
  await page.getByLabel('Date of birth').fill('1988-02-03');
  await page.getByLabel('Time of birth').fill('21:10');
  await page.getByRole('combobox', { name: 'Birthplace' }).fill('London');
  await page.getByRole('option', { name: /London/ }).click();
  await page.getByRole('button', { name: 'Save' }).click();
  await page.getByText('Ravi', { exact: false }).first().waitFor();
  await shot('09-profiles');
  await page.goto(BASE + '/#/compatibility');
  await page.getByRole('radio', { name: 'Vedic' }).click();
  await page.getByRole('button', { name: 'Compare' }).click();
  await page.locator('.score-text').waitFor();
  await shot('10-compat');

  await page.goto(BASE + '/#/settings');
  await page.getByText('Privacy').waitFor();
  await shot('11-settings');

  // keyboard: skip link focuses main
  await page.keyboard.press('Tab');
  await browser.close();
  return errors;
}

let failed = false;
for (const [name, vp] of Object.entries(viewports)) {
  try {
    const errors = await journey(name, vp);
    const relevant = errors.filter((e) => !/favicon/.test(e));
    console.log(`${name}: OK${relevant.length ? ` (console errors: ${relevant.join(' | ')})` : ''}`);
    if (relevant.length) failed = true;
  } catch (e) {
    failed = true;
    console.error(`${name}: FAILED`, e.message);
  }
}
process.exit(failed ? 1 : 0);

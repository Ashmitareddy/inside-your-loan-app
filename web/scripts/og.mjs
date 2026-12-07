// Renders scripts/og.svg (hand-made, no data in it) to static/og.png at 1200x630.
// Run: node scripts/og.mjs  (needs `npx playwright install chromium` once)
import { chromium } from 'playwright';
import { readFileSync } from 'node:fs';

const svg = readFileSync(new URL('./og.svg', import.meta.url), 'utf8');
const font = (f) => readFileSync(new URL(`../static/fonts/${f}`, import.meta.url)).toString('base64');
const css = `
@font-face{font-family:'Newsreader';src:url(data:font/woff2;base64,${font('newsreader-var.woff2')})}
@font-face{font-family:'Instrument Sans';src:url(data:font/woff2;base64,${font('instrument-sans-var.woff2')})}
@font-face{font-family:'JetBrains Mono';src:url(data:font/woff2;base64,${font('jetbrains-mono-var.woff2')})}
body{margin:0}`;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(`<style>${css}</style>${svg}`);
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: new URL('../static/og.png', import.meta.url).pathname });
await browser.close();
console.log('wrote static/og.png');

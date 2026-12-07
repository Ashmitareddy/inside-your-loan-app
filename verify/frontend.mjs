// Verifier's frontend checks (item E + "Check yours" acceptance criterion).
// Run from anywhere:  node verify/frontend.mjs [baseUrl]
// Needs the static build served (default http://localhost:4175).
import { chromium } from '../web/node_modules/playwright/index.mjs';
import { mkdirSync, writeFileSync, readFileSync, statSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const BUILD = join(HERE, '..', 'web', 'build');
const BASE = process.argv[2] ?? 'http://localhost:4175';
const OUT = join(HERE, 'screens');
mkdirSync(OUT, { recursive: true });
const VIEWPORTS = [
	[360, 800],
	[390, 844],
	[768, 1024],
	[1440, 900]
];
const report = {};

async function scrollThrough(page) {
	const h = await page.evaluate(() => document.documentElement.scrollHeight);
	const vh = page.viewportSize().height;
	for (let y = 0; y < h; y += Math.round(vh * 0.6)) {
		await page.evaluate((y) => window.scrollTo(0, y), y);
		await page.waitForTimeout(120);
	}
	await page.waitForTimeout(800);
}

async function audit(page) {
	return page.evaluate(() => {
		const vw = document.documentElement.clientWidth;
		const overflowX = document.documentElement.scrollWidth - vw;
		// elements sticking out to the right
		const wide = [];
		for (const el of document.querySelectorAll('body *')) {
			const r = el.getBoundingClientRect();
			if (r.width && r.right > vw + 1 && getComputedStyle(el).position !== 'fixed') {
				wide.push(`${el.tagName.toLowerCase()}.${[...el.classList].join('.')} right=${Math.round(r.right)}`);
			}
		}
		// smallest visible text
		const small = [];
		const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
		while (walker.nextNode()) {
			const t = walker.currentNode;
			if (!t.textContent.trim()) continue;
			const el = t.parentElement;
			const cs = getComputedStyle(el);
			if (cs.visibility === 'hidden' || cs.display === 'none') continue;
			const r = el.getBoundingClientRect();
			if (!r.width || !r.height) continue;
			if (el.closest('.sr-only,.visually-hidden,[aria-hidden="true"]')) continue;
			const fs = parseFloat(cs.fontSize);
			if (fs < 12) small.push(`${fs}px "${t.textContent.trim().slice(0, 40)}" <${el.tagName.toLowerCase()}.${[...el.classList].join('.')}>`);
		}
		// tap targets
		const taps = [];
		for (const el of document.querySelectorAll('a[href],button,input,select,summary,[role=button],[tabindex]:not([tabindex="-1"])')) {
			const r = el.getBoundingClientRect();
			if (!r.width || !r.height) continue;
			if (getComputedStyle(el).visibility === 'hidden') continue;
			if (r.width < 44 || r.height < 44) {
				const inline = el.tagName === 'A' && el.closest('p,li,blockquote') && getComputedStyle(el).display === 'inline';
				taps.push({ el: `${el.tagName.toLowerCase()}.${[...el.classList].join('.')} "${(el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 30)}"`, w: Math.round(r.width), h: Math.round(r.height), inline: !!inline });
			}
		}
		const bodyFs = parseFloat(getComputedStyle(document.querySelector('.prose p') ?? document.body).fontSize);
		return { overflowX, wide: wide.slice(0, 10), small: [...new Set(small)].slice(0, 25), taps, bodyFs };
	});
}

const browser = await chromium.launch();

for (const [w, h] of VIEWPORTS) {
	const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: w < 768, hasTouch: w < 768 });
	const page = await ctx.newPage();
	const errors = [];
	page.on('console', (m) => (m.type() === 'error' || m.type() === 'warning') && errors.push(`${m.type()}: ${m.text()}`));
	page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
	page.on('requestfailed', (r) => errors.push(`requestfailed: ${r.url()}`));
	await page.goto(BASE, { waitUntil: 'networkidle' });
	await page.screenshot({ path: join(OUT, `${w}x${h}-top.png`) });
	await scrollThrough(page);
	const a = await audit(page);
	// screenshots of each chapter
	for (const id of ['ch1', 'ch2', 'ch3', 'ch4', 'ch5']) {
		await page.locator(`#${id}`).scrollIntoViewIfNeeded();
		await page.waitForTimeout(700);
		await page.screenshot({ path: join(OUT, `${w}x${h}-${id}.png`) });
	}
	await page.screenshot({ path: join(OUT, `${w}x${h}-full.png`), fullPage: true });
	report[`${w}x${h}`] = { ...a, errors };
	await ctx.close();
}

// Reduced motion
{
	const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, reducedMotion: 'reduce', isMobile: true, hasTouch: true });
	const page = await ctx.newPage();
	const errors = [];
	page.on('pageerror', (e) => errors.push(e.message));
	page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
	await page.goto(BASE, { waitUntil: 'networkidle' });
	await page.screenshot({ path: join(OUT, `reduced-top.png`) });
	const gsapLoaded = await page.evaluate(() => performance.getEntriesByType('resource').some((r) => /gsap|ScrollTrigger/i.test(r.name)));
	await scrollThrough(page);
	const h1Visible = await page.locator('h1').first().isVisible().catch(() => false);
	const opacityZero = await page.evaluate(() => [...document.querySelectorAll('main *, header *')].filter((e) => getComputedStyle(e).opacity === '0' && e.getBoundingClientRect().height > 0 && e.textContent.trim()).map((e) => e.tagName + '.' + e.className).slice(0, 10));
	const animating = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running').length);
	await page.screenshot({ path: join(OUT, `reduced-full.png`), fullPage: true });
	report.reducedMotion = { errors, h1Visible, opacityZeroWithText: opacityZero, runningAnimations: animating, gsapChunkRequested: gsapLoaded };
	await ctx.close();
}

// Initial JS before any scroll (mobile)
{
	const ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, isMobile: true, hasTouch: true });
	const page = await ctx.newPage();
	const js = [];
	page.on('response', (r) => r.url().endsWith('.js') && js.push(new URL(r.url()).pathname));
	await page.goto(BASE, { waitUntil: 'networkidle' });
	await page.waitForTimeout(1500);
	let gz = 0;
	const files = [];
	for (const p of js) {
		try {
			const buf = readFileSync(join(BUILD, p));
			const g = gzipSync(buf).length;
			gz += g;
			files.push([p, g]);
		} catch {}
	}
	const html = readFileSync(join(BUILD, 'index.html'));
	report.initialJs = { files, totalGzipBytes: gz, indexHtmlGzipBytes: gzipSync(html).length, indexHtmlRawBytes: html.length };
	// data files sizes
	report.dataFiles = ['apps', 'claims', 'network', 'summary', 'trackers'].map((f) => {
		const b = readFileSync(join(BUILD, 'data', `${f}.json`));
		return [f, b.length, gzipSync(b).length];
	});

	// 2D network fallback timing on mobile
	const t0 = Date.now();
	await page.locator('#ch4').scrollIntoViewIfNeeded();
	await page.locator('#ch4 canvas').first().waitFor({ timeout: 5000 }).catch(() => {});
	report.network2dMs = Date.now() - t0;
	report.network2dCanvas = await page.locator('#ch4 canvas').count();
	await ctx.close();
}

// "Check yours": every app, at 360 px
{
	const ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, isMobile: true, hasTouch: true });
	const page = await ctx.newPage();
	await page.goto(BASE, { waitUntil: 'networkidle' });
	const apps = JSON.parse(readFileSync(join(BUILD, 'data', 'apps.json')));
	const fails = [];
	const input = page.locator('#app-search');
	for (const app of apps) {
		await input.fill('');
		await input.fill(app.name);
		const btns = page.locator('.results button');
		const n = await btns.count();
		let clicked = false;
		for (let i = 0; i < n; i++) {
			const t = (await btns.nth(i).innerText()).trim();
			if (t.startsWith(app.name)) {
				await btns.nth(i).tap();
				clicked = true;
				break;
			}
		}
		if (!clicked) {
			fails.push(`${app.id}: no result button`);
			continue;
		}
		const h3 = (await page.locator('.check .card h3').innerText().catch(() => '')).trim();
		if (h3 !== app.name) fails.push(`${app.id}: card shows "${h3}"`);
		if (app.has_report) {
			const href = await page.locator('.check .card a').first().getAttribute('href');
			if (!href || !href.includes('exodus-privacy.eu.org')) fails.push(`${app.id}: no Exodus link`);
			const num = await page.locator('.check .card .num').first().innerText();
			if (Number(num) !== app.tracker_count) fails.push(`${app.id}: tracker count ${num} != ${app.tracker_count}`);
		} else {
			const txt = await page.locator('.check .card').innerText();
			if (!/no report/i.test(txt)) fails.push(`${app.id}: missing "no report" message`);
		}
	}
	report.checkYours = { tested: apps.length, fails };
	await page.locator('#app-search').fill('KreditBee');
	await page.locator('.results button').first().tap();
	await page.locator('.check .card').scrollIntoViewIfNeeded();
	await page.screenshot({ path: join(OUT, `360-checkyours-card.png`) });
	await ctx.close();
}

await browser.close();
writeFileSync(join(HERE, 'out', 'frontend.json'), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report, null, 1));

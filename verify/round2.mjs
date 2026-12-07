// Round 2 behavioural checks: beeswarm nearest-dot taps, rendered SVG text sizes,
// "Check yours" report links, and label/text collisions.
// Run: node verify/round2.mjs [baseUrl]
import { chromium } from '../web/node_modules/playwright/index.mjs';
import { writeFileSync, readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const BASE = process.argv[2] ?? 'http://localhost:4175';
const out = {};
const browser = await chromium.launch();

// 1. nearest-dot taps at 360 px (touch) and 1440 px (mouse)
for (const [w, h, touch] of [[360, 800, true], [1440, 900, false]]) {
	const ctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: touch, hasTouch: touch });
	const page = await ctx.newPage();
	await page.goto(BASE, { waitUntil: 'networkidle' });
	const OFFSETS = [[15, 0], [0, 15], [-18, 0], [0, -18], [12, 12], [20, 0]];
	let tested = 0, ok = 0, skipped = 0;
	const fails = [];
	const n = await page.locator('#ch1 g.dot').count();
	for (let i = 0; i < n; i++) {
		const dot = page.locator('#ch1 g.dot').nth(i);
		await dot.scrollIntoViewIfNeeded();
		await page.waitForTimeout(150);
		for (const [dx, dy] of OFFSETS.slice(0, w < 768 ? 3 : 6)) {
			const info = await page.evaluate(({ i, dx, dy }) => {
				const dots = [...document.querySelectorAll('#ch1 g.dot')];
				const c = (g) => { const r = g.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; };
				const [cx, cy] = c(dots[i]);
				const x = cx + dx, y = cy + dy;
				const hit = document.elementFromPoint(x, y);
				const inSvg = !!hit && !!hit.closest('#ch1 svg');
				// nearest dot to the tap point, in screen px
				let best = null, bd = Infinity;
				for (const g of dots) { const [gx, gy] = c(g); const d = Math.hypot(gx - x, gy - y); if (d < bd) { bd = d; best = g; } }
				const svg = dots[i].ownerSVGElement;
				const scale = svg.getScreenCTM().a; // screen px per svg unit
				const name = (g) => { const l = g.getAttribute('aria-label') || ''; return l.slice(0, l.lastIndexOf(':')); };
				return { x, y, inSvg, expected: name(best), bestDist: bd, scale, panel: document.querySelector('#ch1 .panel strong')?.textContent ?? null };
			}, { i, dx, dy });
			if (!info.inSvg) { skipped++; continue; }
			if (touch) await page.touchscreen.tap(info.x, info.y); else await page.mouse.click(info.x, info.y);
			await page.waitForTimeout(80);
			const after = await page.evaluate(() => document.querySelector('#ch1 .panel strong')?.textContent ?? null);
			tested++;
			const within = info.bestDist <= 24 * info.scale + 0.5;
			let expectedAfter;
			if (!within) expectedAfter = info.panel; // nothing should change
			else expectedAfter = info.panel === info.expected ? null : info.expected; // toggles
			if (after === expectedAfter) ok++;
			else fails.push({ dot: i, dx, dy, bestDist: +info.bestDist.toFixed(1), expected: expectedAfter, got: after });
		}
	}
	out[`beeswarmTaps_${w}`] = { dots: n, tested, ok, skipped_covered: skipped, fails: fails.slice(0, 10) };
	await ctx.close();
}

// 2. rendered SVG text sizes, collisions, report links
for (const w of [360, 390, 768, 1440]) {
	const ctx = await browser.newContext({ viewport: { width: w, height: 850 }, isMobile: w < 768, hasTouch: w < 768 });
	const page = await ctx.newPage();
	await page.goto(BASE, { waitUntil: 'networkidle' });
	for (let y = 0; y < 20000; y += 500) { await page.evaluate((y) => scrollTo(0, y), y); await page.waitForTimeout(60); }
	await page.waitForTimeout(600);
	out[`render_${w}`] = await page.evaluate(() => {
		const sizes = {};
		for (const el of document.querySelectorAll('svg text')) {
			const ctm = el.getScreenCTM();
			if (!ctm || !el.getBoundingClientRect().width) continue;
			const fs = parseFloat(getComputedStyle(el).fontSize) * ctm.a;
			const k = (el.getAttribute('class') || 'text').split(' ')[0] + '@' + (el.closest('section')?.id || el.closest('section')?.className.split(' ')[0] || '?');
			sizes[k] = Math.min(sizes[k] ?? 99, Math.round(fs * 10) / 10);
		}
		const tiny = Object.fromEntries(Object.entries(sizes).filter(([, v]) => v < 12));
		// overlaps between text boxes inside each chart figure (svg text + source lines)
		const overlaps = [];
		for (const root of document.querySelectorAll('#ch1, #ch2, #ch3')) {
			const els = [...root.querySelectorAll('svg text, .source-line, p.hint, .legend')].filter((e) => e.getBoundingClientRect().width);
			for (let a = 0; a < els.length; a++) for (let b = a + 1; b < els.length; b++) {
				const A = els[a].getBoundingClientRect(), B = els[b].getBoundingClientRect();
				const ix = Math.min(A.right, B.right) - Math.max(A.left, B.left);
				const iy = Math.min(A.bottom, B.bottom) - Math.max(A.top, B.top);
				if (ix > 2 && iy > 2 && !els[a].contains(els[b]) && !els[b].contains(els[a]))
					overlaps.push(`${root.id}: "${els[a].textContent.trim().slice(0, 30)}" x "${els[b].textContent.trim().slice(0, 30)}"`);
			}
		}
		// beeswarm median tick vs row labels
		const tickHits = [];
		const ticks = [...document.querySelectorAll('#ch1 svg line, #ch1 svg rect.median, #ch1 svg .median')];
		for (const t of document.querySelectorAll('#ch1 svg text')) {
			const T = t.getBoundingClientRect();
			for (const l of ticks) {
				const L = l.getBoundingClientRect();
				if (L.height > 8 && L.width < 4 && L.left > T.left + 1 && L.left < T.right - 1 && L.top < T.bottom - 1 && L.bottom > T.top + 1)
					tickHits.push(t.textContent.trim().slice(0, 30));
			}
		}
		return { tiny, overlaps: [...new Set(overlaps)], tickThroughLabel: [...new Set(tickHits)] };
	});
	await ctx.close();
}

// 3. Check-yours links for every app
{
	const ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, isMobile: true, hasTouch: true });
	const page = await ctx.newPage();
	await page.goto(BASE, { waitUntil: 'networkidle' });
	const apps = JSON.parse(readFileSync(join(HERE, '..', 'web', 'build', 'data', 'apps.json')));
	const bad = [];
	for (const a of apps) {
		await page.locator('#app-search').fill(a.name);
		const btns = page.locator('.results button');
		const k = await btns.count();
		for (let i = 0; i < k; i++) if ((await btns.nth(i).innerText()).trim().startsWith(a.name)) { await btns.nth(i).tap(); break; }
		const href = await page.locator('.check .card a[href*="exodus"]').first().getAttribute('href').catch(() => null);
		const want = a.has_report
			? `https://reports.exodus-privacy.eu.org/en/reports/${a.id}/latest/`
			: `https://reports.exodus-privacy.eu.org/en/reports/search/${a.id}/`;
		if (a.has_report ? href !== want : href !== null && href !== want) bad.push(`${a.id}: ${href}`);
	}
	out.checkYoursLinks = { tested: apps.length, bad };
	await ctx.close();
}
await browser.close();
writeFileSync(join(HERE, 'out', 'round2.json'), JSON.stringify(out, null, 1));
console.log(JSON.stringify(out, null, 1));

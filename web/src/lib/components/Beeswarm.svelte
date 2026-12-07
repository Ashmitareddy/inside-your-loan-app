<script lang="ts">
	import { scaleLinear } from 'd3-scale';
	import { CATEGORIES, CATEGORY_LABEL, type App, type CatStat, type Category } from '#lib/data.js';

	let {
		apps,
		stats,
		step = 0,
		selected = $bindable(null)
	}: {
		apps: App[];
		stats: Record<Category, CatStat>;
		step?: number;
		selected?: string | null;
	} = $props();

	let width = $state(320);
	const R = $derived(width < 500 ? 4.5 : 6);
	// compact rows on phones so the chart and the step card below it both fit on screen
	const rowH = $derived(width < 500 ? 70 : 84);
	const m = { top: 28, right: 16, bottom: 44, left: 16 };
	const height = $derived(m.top + rowH * CATEGORIES.length + m.bottom);

	const withReport = $derived(apps.filter((a) => a.has_report));
	const maxCount = $derived(Math.max(...withReport.map((a) => a.tracker_count ?? 0)));
	const x = $derived(
		scaleLinear()
			.domain([0, Math.max(5, maxCount)])
			.nice()
			.range([m.left, width - m.right])
	);

	// deterministic dodge: stack equal counts up and down from the row centre
	const dots = $derived.by(() => {
		const out: { a: App; cx: number; cy: number }[] = [];
		CATEGORIES.forEach((cat, i) => {
			const mid = m.top + rowH * i + rowH / 2 + 10;
			const placed: { cx: number; cy: number }[] = [];
			const rows = withReport
				.filter((a) => a.category === cat)
				.sort((p, q) => (p.tracker_count ?? 0) - (q.tracker_count ?? 0) || p.name.localeCompare(q.name));
			for (const a of rows) {
				const cx = x(a.tracker_count ?? 0);
				let k = 0;
				let cy = mid;
				const collides = (y: number) =>
					placed.some((p) => (p.cx - cx) ** 2 + (p.cy - y) ** 2 < (2 * R + 1) ** 2);
				while (collides(cy)) {
					k++;
					cy = mid + (k % 2 ? -1 : 1) * Math.ceil(k / 2) * (R + 1);
				}
				placed.push({ cx, cy });
				out.push({ a, cx, cy });
			}
		});
		return out;
	});

	const ticks = $derived(x.ticks(width < 500 ? 5 : 10));
	const top = $derived(withReport.reduce((p, q) => ((q.tracker_count ?? 0) > (p.tracker_count ?? 0) ? q : p), withReport[0]));
	const focusCat = (c: Category) => step === 2 && c !== 'loan' && c !== 'bank';
	const selectedApp = $derived(apps.find((a) => a.id === selected));

	// one pointer handler for the whole chart: a tap selects the nearest dot within 24px, so
	// every dot gets a 48px target however tightly the swarm is packed
	let svgEl: SVGSVGElement;
	function pick(e: MouseEvent) {
		const r = svgEl.getBoundingClientRect();
		const px = e.clientX - r.left;
		const py = e.clientY - r.top;
		let best: (typeof dots)[number] | null = null;
		let bestD = 24 ** 2;
		for (const d of dots) {
			if (focusCat(d.a.category)) continue;
			const dist = (d.cx - px) ** 2 + (d.cy - py) ** 2;
			if (dist <= bestD) [best, bestD] = [d, dist];
		}
		if (best) selected = selected === best.a.id ? null : best.a.id;
	}

	const summary = $derived(
		CATEGORIES.map(
			(c) =>
				`${CATEGORY_LABEL[c]}: median ${stats[c].median} trackers (95% CI ${stats[c].ci_low} to ${stats[c].ci_high}, n = ${stats[c].n})`
		).join('. ')
	);
</script>

<figure class="swarm" bind:clientWidth={width}>
	<!-- dots are keyboard-focusable buttons; this pointer handler only enlarges their tap area -->
	<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
	<svg bind:this={svgEl} onclick={pick} {width} {height} role="group" aria-label={`Beeswarm of tracker signatures per app by category. ${summary}.`}>
		<!-- ledger gridlines -->
		{#each ticks as t (t)}
			<line class="grid" x1={x(t)} x2={x(t)} y1={m.top - 6} y2={height - m.bottom + 6} />
			<text class="tick" x={x(t)} y={height - m.bottom + 22} text-anchor="middle">{t}</text>
		{/each}
		<text class="axis-title" x={width - m.right} y={height - 6} text-anchor="end">
			tracker signatures found in the app →
		</text>

		{#each CATEGORIES as cat, i (cat)}
			{@const y0 = m.top + rowH * i}
			{@const s = stats[cat]}
			<g class="row cat-{cat}" class:dim={focusCat(cat)}>
				<text class="row-label" x={m.left} y={y0 + 4}>
					{CATEGORY_LABEL[cat]} <tspan class="n">n={s.n}{step >= 1 ? ` · median ${s.median}` : ''}</tspan>
				</text>
				{#if step >= 1}
					<!-- 95% bootstrap CI of the median -->
					<line class="ci" x1={x(s.ci_low)} x2={x(s.ci_high)} y1={y0 + rowH / 2 + 10} y2={y0 + rowH / 2 + 10} />
					<line class="median" x1={x(s.median)} x2={x(s.median)} y1={y0 + 32} y2={y0 + rowH - 12} />
				{/if}
			</g>
		{/each}

		{#each dots as d (d.a.id)}
			{@const isSel = d.a.id === selected}
			<g
				class="dot cat-{d.a.category}"
				class:dim={focusCat(d.a.category)}
				class:sel={isSel}
				role="button"
				tabindex="0"
				aria-label={`${d.a.name}: ${d.a.tracker_count} trackers`}
				onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), (selected = isSel ? null : d.a.id))}
			>
				{#if d.a.category === 'bank'}
					<rect x={d.cx - R + 0.5} y={d.cy - R + 0.5} width={2 * R - 1} height={2 * R - 1} />
				{:else}
					<circle cx={d.cx} cy={d.cy} r={R - 0.5} class:ring={d.a.category !== 'loan'} />
				{/if}
			</g>
		{/each}

		<!-- annotation layer -->
		{#if step >= 3 && top}
			{@const d = dots.find((p) => p.a.id === top.id)}
			{#if d}
				{@const label = `${top.name.split(/[:\-–]/)[0].trim()}: ${top.tracker_count}`}
				<g class="note">
					{#if width < 500}
						<!-- phones: below the dot, clear of the row label -->
						<text x={d.cx + R} y={d.cy + R + 14} text-anchor="end">{label}</text>
					{:else}
						<path d={`M${d.cx - 4},${d.cy - 9} q -10,-14 -34,-16`} />
						<text x={d.cx - 40} y={d.cy - 27} text-anchor="end">{label}</text>
					{/if}
				</g>
			{/if}
		{/if}
	</svg>
	<div class="panel" aria-live="polite">
		{#if selectedApp}
			<strong>{selectedApp.name}</strong>
			<span class="mono">· {selectedApp.tracker_count} tracker signatures · v{selectedApp.version}</span>
		{:else}
			<span class="hint">Tap any dot to see the app.</span>
		{/if}
	</div>
</figure>

<style>
	.swarm {
		margin: 0;
		width: 100%;
	}
	svg {
		display: block;
		overflow: visible;
		cursor: pointer;
	}
	.grid {
		stroke: var(--rule);
		stroke-width: 1;
	}
	.tick,
	.axis-title,
	.n {
		font-family: var(--font-mono);
		font-size: 12px;
		fill: var(--ink);
	}
	.axis-title {
		font-size: 12px;
	}
	.row-label {
		font-family: var(--font-body);
		font-weight: 600;
		font-size: 13px;
		fill: var(--ink);
	}
	.n {
		font-weight: 400;
	}
	.row,
	.dot {
		transition: opacity 400ms var(--ease-out);
	}
	.dim {
		opacity: 0.22;
	}
	.ci {
		stroke: var(--ink);
		stroke-width: 3;
		stroke-linecap: round;
		opacity: 0.35;
	}
	.median {
		stroke: var(--ink);
		stroke-width: 2;
	}
	.dot {
		cursor: pointer;
		outline: none;
	}
	.dot circle,
	.dot rect {
		fill: var(--cat);
		stroke: var(--paper);
		stroke-width: 1;
	}
	.dot circle.ring {
		fill: var(--paper);
		stroke: var(--cat);
		stroke-width: 2;
	}
	.dot.sel circle,
	.dot.sel rect,
	.dot:focus-visible circle,
	.dot:focus-visible rect {
		stroke: var(--amber);
		stroke-width: 3;
	}
	.note path {
		fill: none;
		stroke: var(--ink);
		stroke-width: 1;
	}
	.note text {
		font-family: var(--font-display);
		font-style: italic;
		font-size: 15px;
		fill: var(--ink);
	}
	.panel {
		min-height: 2.6em;
		font-size: 0.9rem;
		border-top: 1px solid var(--rule);
		padding-top: 0.4rem;
	}
	.hint {
		font-style: italic;
	}
</style>

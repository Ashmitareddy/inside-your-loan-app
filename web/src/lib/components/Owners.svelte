<script lang="ts">
	import { scaleLinear } from 'd3-scale';
	import type { Summary } from '#lib/data.js';

	let { owners, limit = 10 }: { owners: Summary['owners']; limit?: number } = $props();

	let width = $state(320);
	const rows = $derived(owners.slice(0, limit));
	const rowH = 46;
	const labelW = $derived(width < 520 ? 0 : 150);
	const m = { top: 30, right: 64, bottom: 52 }; // bottom holds tick labels + axis title
	const height = $derived(m.top + rows.length * rowH + m.bottom);
	const x = $derived(scaleLinear().domain([0, 1]).range([labelW, width - m.right]));
	// annotate the company with the widest loan-vs-bank gap
	const gap = $derived(
		rows.reduce<(typeof rows)[number] | null>((best, r) => {
			const d = r.by_category.loan.share - r.by_category.bank.share;
			return !best || d > best.by_category.loan.share - best.by_category.bank.share ? r : best;
		}, null)
	);
	const pct = (v: number) => `${Math.round(v * 100)}%`;
	const aria = $derived(
		rows
			.map(
				(r) =>
					`${r.parent_company}: code in ${r.apps} of ${r.n} apps (${pct(r.share)}); loan apps ${pct(r.by_category.loan.share)}, bank apps ${pct(r.by_category.bank.share)}`
			)
			.join('. ')
	);
</script>

<figure class="owners" bind:clientWidth={width}>
	<div class="legend" aria-hidden="true">
		<span><i class="bar"></i> all apps</span>
		<span><i class="dot-loan"></i> loan apps</span>
		<span><i class="sq-bank"></i> bank apps</span>
	</div>
	<svg {width} {height} role="img" aria-label={`Share of apps containing code from each company. ${aria}.`}>
		{#each [0, 0.25, 0.5, 0.75, 1] as t (t)}
			<line class="grid" x1={x(t)} x2={x(t)} y1={m.top - 8} y2={height - m.bottom + 4} />
			<text class="tick" x={x(t)} y={height - m.bottom + 18} text-anchor="middle">{pct(t)}</text>
		{/each}
		{#each rows as r, i (r.parent_company)}
			{@const y = m.top + i * rowH}
			{@const barY = labelW ? y + 10 : y + 18}
			<text class="name" x={0} y={labelW ? y + 22 : y + 11}>{r.parent_company}</text>
			<rect class="bar" class:lead={i === 0} x={x(0)} y={barY} width={x(r.share) - x(0)} height={16} />
			<text class="val" x={width} y={barY + 12} text-anchor="end">{r.apps}/{r.n}</text>
			<circle class="loan" cx={x(r.by_category.loan.share)} cy={barY + 8} r={5.5} />
			<rect class="bank" x={x(r.by_category.bank.share) - 5} y={barY + 3} width={10} height={10} />
		{/each}
		<text class="axis-title" x={width - m.right} y={height - 4} text-anchor="end">{labelW ? 'share of apps with ≥1 tracker from the company →' : 'share of apps →'}</text>
		{#if gap && labelW}
			<!-- wide screens only: on phones the copy beside the chart states these numbers -->
			{@const gi = rows.indexOf(gap)}
			{@const gy = m.top + gi * rowH + (labelW ? 10 : 18)}
			<g class="note">
				<text x={x(Math.max(gap.by_category.loan.share, gap.share)) + 12} y={gy + 2}>
					{gap.by_category.loan.apps}/{gap.by_category.loan.n} loan apps,
				</text>
				<text x={x(Math.max(gap.by_category.loan.share, gap.share)) + 12} y={gy + 18}>
					{gap.by_category.bank.apps}/{gap.by_category.bank.n} bank apps
				</text>
			</g>
		{/if}
	</svg>
</figure>

<style>
	.owners {
		margin: 0;
	}
	svg {
		display: block;
		overflow: visible;
	}
	.legend {
		display: flex;
		gap: 1rem;
		flex-wrap: wrap;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		margin-bottom: 0.25rem;
	}
	.legend i {
		display: inline-block;
		vertical-align: -1px;
		margin-right: 0.3rem;
	}
	.legend .bar {
		width: 18px;
		height: 10px;
		background: var(--ink);
		opacity: 0.8;
	}
	.dot-loan {
		width: 11px;
		height: 11px;
		border-radius: 50%;
		background: var(--coral);
	}
	.sq-bank {
		width: 10px;
		height: 10px;
		background: var(--moss);
	}
	.grid {
		stroke: var(--rule);
	}
	.tick,
	.val,
	.axis-title {
		font-family: var(--font-mono);
		font-size: 12px;
		fill: var(--ink);
	}
	.name {
		font-size: 13px;
		font-weight: 600;
		fill: var(--ink);
	}
	rect.bar {
		fill: var(--ink);
		opacity: 0.8;
	}
	rect.bar.lead {
		fill: var(--amber);
		opacity: 1;
	}
	.note text {
		font-family: var(--font-display);
		font-style: italic;
		font-size: 14px;
		fill: var(--ink);
	}
	.loan {
		fill: var(--coral);
		stroke: var(--paper);
		stroke-width: 1.5;
	}
	.bank {
		fill: var(--moss);
		stroke: var(--paper);
		stroke-width: 1.5;
	}
</style>

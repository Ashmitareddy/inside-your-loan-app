<script lang="ts">
	import { CATEGORIES, CATEGORY_LABEL, type App, type Summary } from '#lib/data.js';

	let {
		apps,
		groups,
		prevalence,
		rbiGroups = []
	}: {
		apps: App[];
		groups: string[];
		prevalence: Summary['permissions'];
		rbiGroups?: string[];
	} = $props();

	let width = $state(320);
	const cell = $derived(width < 420 ? 22 : 28);
	const nameW = $derived(Math.max(96, width - groups.length * cell - 44));
	const headH = 118;
	const rowH = $derived(cell - 4);
	const sections = $derived(
		CATEGORIES.map((c) => ({
			cat: c,
			apps: apps
				.filter((a) => a.category === c && a.has_report)
				.sort((p, q) => (q.sensitive_group_count ?? 0) - (p.sensitive_group_count ?? 0) || p.name.localeCompare(q.name))
		}))
	);
	const share = (g: string, c: string) => prevalence.find((p) => p.sensitive_group === g && p.category === c);
	// annotation: the two cells the story talks about, computed from the data
	const callouts = $derived(
		[
			['Call log', 'loan'],
			['Contacts', 'bank']
		]
			.map(([g, c]) => share(g, c))
			.filter((p) => p !== undefined)
			.map((p) => `${p!.sensitive_group}: ${p!.apps} of ${p!.n} ${CATEGORY_LABEL[p!.category].toLowerCase()}`)
	);
	const aria = $derived(
		CATEGORIES.map(
			(c) =>
				`${CATEGORY_LABEL[c]}: ` +
				groups.map((g) => `${g} ${share(g, c)?.apps}/${share(g, c)?.n}`).join(', ')
		).join('. ')
	);
</script>

<figure class="grid" bind:clientWidth={width} aria-label={`Sensitive permission groups requested, by app. Counts of apps: ${aria}.`} role="img">
	{#if callouts.length}
		<p class="callout">{callouts.join(' · ')}</p>
	{/if}
	<div class="head" style:height="{headH}px" style:padding-left="{nameW}px">
		{#each groups as g (g)}
			<div class="col-head" class:rbi={rbiGroups.includes(g)} style:width="{cell}px">
				<span>{g}{rbiGroups.includes(g) ? ' *' : ''}</span>
			</div>
		{/each}
	</div>
	{#each sections as s (s.cat)}
		<div class="section cat-{s.cat}">
			<div class="sec-row">
				<div class="sec-name" style:width="{nameW}px">
					{CATEGORY_LABEL[s.cat]} <span class="mono">n={s.apps.length}</span>
				</div>
				{#each groups as g (g)}
					{@const p = share(g, s.cat)}
					<div class="pct mono" style:width="{cell}px" title={`${p?.apps} of ${p?.n}`}>
						{p ? Math.round(p.share * 100) : ''}
					</div>
				{/each}
			</div>
			{#each s.apps as a (a.id)}
				<div class="row" style:height="{rowH}px">
					<div class="name" style:width="{nameW}px" title={a.name}>{a.name}</div>
					{#each groups as g (g)}
						{@const on = a.sensitive.includes(g)}
						<div class="c" style:width="{cell}px" style:height="{rowH}px">
							<span class:on class:rbi={rbiGroups.includes(g)}></span>
						</div>
					{/each}
				</div>
			{/each}
		</div>
	{/each}
	<p class="key mono">
		Filled = the app's manifest lists at least one permission in that group. Row numbers = % of
		apps in the category. * = phone resources named in RBI para 12(i).
	</p>
</figure>

<style>
	.grid {
		margin: 0;
		font-size: 12px;
	}
	.head {
		display: flex;
		align-items: flex-end;
	}
	.col-head {
		height: 100%;
		position: relative;
	}
	.col-head span {
		position: absolute;
		left: 50%;
		bottom: 4px;
		transform-origin: left bottom;
		transform: rotate(-60deg);
		white-space: nowrap;
		font-family: var(--font-mono);
		font-size: 12px;
	}
	.col-head.rbi span {
		font-weight: 600;
		text-decoration: underline;
		text-decoration-color: var(--amber);
		text-decoration-thickness: 3px;
	}
	.section {
		margin-bottom: 0.6rem;
	}
	.sec-row,
	.row {
		display: flex;
		align-items: center;
	}
	.sec-row {
		border-top: 2px solid var(--ink);
		padding-top: 2px;
		font-weight: 600;
	}
	.sec-name {
		font-size: 13px;
		line-height: 1.15;
		padding-right: 6px;
	}
	.sec-name .mono {
		font-size: 12px;
	}
	.pct {
		text-align: center;
		font-size: 12px;
	}
	.name {
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		padding-right: 6px;
		font-size: 12px;
	}
	.c {
		display: grid;
		place-items: center;
		border-left: 1px solid var(--rule);
	}
	.c span {
		width: 70%;
		height: 70%;
		border: 1px solid var(--rule);
	}
	.c span.on {
		background: var(--cat);
		border-color: var(--cat);
	}
	.c span.on.rbi {
		outline: 2px solid var(--amber);
		outline-offset: -1px;
	}
	.callout {
		font-family: var(--font-display);
		font-style: italic;
		font-size: 1rem;
		margin: 0 0 0.25rem;
		padding-left: 0.6rem;
		border-left: 3px solid var(--amber);
	}
	.key {
		font-size: 12px;
		max-width: 40rem;
		margin-top: 0.5rem;
	}
</style>

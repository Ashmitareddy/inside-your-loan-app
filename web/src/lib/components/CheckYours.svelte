<script lang="ts">
	import { CATEGORY_LABEL, exodusUrl, fmtDate, type App, type Tracker } from '#lib/data.js';

	let {
		apps,
		trackers,
		nGroups
	}: { apps: App[]; trackers: Record<string, Tracker>; nGroups: number } = $props();

	let q = $state('');
	let chosen = $state<App | null>(null);
	const norm = (s: string) => s.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]/g, '');
	const matches = $derived(
		q.trim().length === 0
			? []
			: apps
					.filter((a) => norm(a.name).includes(norm(q)) || norm(a.developer).includes(norm(q)))
					.slice(0, 6)
	);
	const owners = $derived.by(() => {
		if (!chosen) return [];
		const m = new Map<string, string[]>();
		for (const id of chosen.trackers) {
			const t = trackers[id];
			m.set(t.owner, [...(m.get(t.owner) ?? []), t.name]);
		}
		return [...m.entries()].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]));
	});
	function pick(a: App) {
		chosen = a;
		q = a.name;
	}
</script>

<div class="check">
	<label for="app-search" class="kicker">Search {apps.length} apps by name or developer</label>
	<input
		id="app-search"
		type="search"
		autocomplete="off"
		placeholder="e.g. KreditBee, SBI, Paytm"
		bind:value={q}
		oninput={() => (chosen = null)}
	/>
	{#if matches.length && !chosen}
		<ul class="results">
			{#each matches as a (a.id)}
				<li>
					<button type="button" class="cat-{a.category}" onclick={() => pick(a)}>
						<i></i>{a.name} <span class="mono">{CATEGORY_LABEL[a.category]}</span>
					</button>
				</li>
			{/each}
		</ul>
	{:else if q && !chosen}
		<p class="none">None of the apps in this set match “{q}”. The set is {apps.length} apps, chosen by rule.</p>
	{/if}

	{#if chosen}
		<article class="card cat-{chosen.category}" aria-live="polite">
			<header>
				<p class="kicker">{CATEGORY_LABEL[chosen.category]} · {chosen.developer}</p>
				<h3>{chosen.name}</h3>
			</header>
			{#if !chosen.has_report}
				<p>Exodus Privacy has no report for this app, so we have nothing to show. We don't fill gaps.</p>
			{:else}
				<div class="stats">
					<div><b class="num">{chosen.tracker_count}</b><span>tracker signatures</span></div>
					<div><b class="num">{chosen.sensitive_group_count}</b><span>of {nGroups} sensitive permission groups</span></div>
				</div>
				{#if owners.length}
					<h4>Code from</h4>
					<ul class="owners">
						{#each owners as [owner, names] (owner)}
							<li><b>{owner}</b> <span class="mono">{names.join(', ')}</span></li>
						{/each}
					</ul>
				{:else}
					<p>No known tracker signatures were found in this version.</p>
				{/if}
				{#if chosen.sensitive_perms.length}
					<h4>Sensitive permissions in the manifest</h4>
					<p class="perms mono">{chosen.sensitive_perms.join(' · ')}</p>
				{/if}
				<p class="src mono">
					Exodus report for v{chosen.version}, scanned {fmtDate(chosen.report_date)}.
					<a href={exodusUrl(chosen)} target="_blank" rel="noopener">Open the full report ↗</a>
				</p>
			{/if}
		</article>
	{/if}
</div>

<style>
	.check {
		max-width: 40rem;
	}
	input {
		width: 100%;
		min-height: 52px;
		font: inherit;
		font-size: 1.1rem;
		padding: 0.5rem 0.9rem;
		border: 2px solid var(--ink);
		background: var(--paper);
		color: var(--ink);
		border-radius: 0;
	}
	input:focus {
		outline: 3px solid var(--amber);
	}
	.results {
		list-style: none;
		padding: 0;
		margin: 0;
		border: 2px solid var(--ink);
		border-top: 0;
	}
	.results button {
		width: 100%;
		min-height: 48px;
		text-align: left;
		font: inherit;
		background: var(--paper);
		color: var(--ink);
		border: 0;
		border-bottom: 1px solid var(--rule);
		padding: 0.5rem 0.9rem;
		cursor: pointer;
		display: flex;
		gap: 0.5rem;
		align-items: center;
	}
	.results button:hover,
	.results button:focus-visible {
		background: var(--rule);
	}
	.results i {
		width: 10px;
		height: 10px;
		border-radius: 50%;
		background: var(--cat);
		flex: none;
	}
	.results .mono {
		margin-left: auto;
		font-size: 0.75rem;
	}
	.card {
		margin-top: 1rem;
		border: 2px solid var(--ink);
		border-left: 10px solid var(--cat);
		padding: 1rem 1.1rem 0.6rem;
		background: var(--paper);
	}
	.card h3 {
		margin-bottom: 0.6rem;
	}
	.card h4 {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		text-transform: uppercase;
		letter-spacing: 0.1em;
		margin: 1rem 0 0.3rem;
	}
	.stats {
		display: flex;
		gap: 2rem;
		flex-wrap: wrap;
	}
	.stats div {
		display: flex;
		flex-direction: column;
	}
	.num {
		font-family: var(--font-display);
		font-size: 2.6rem;
		line-height: 1;
	}
	.stats span {
		font-size: 0.85rem;
	}
	.owners {
		list-style: none;
		padding: 0;
		margin: 0;
	}
	.owners li {
		padding: 0.2rem 0;
		border-bottom: 1px solid var(--rule);
	}
	.owners .mono,
	.perms {
		font-size: 0.75rem;
	}
	.src {
		font-size: 0.75rem;
		margin-top: 1rem;
	}
	.src a {
		display: inline-block;
		min-height: 44px;
		line-height: 44px;
	}
	.none {
		font-style: italic;
	}
</style>

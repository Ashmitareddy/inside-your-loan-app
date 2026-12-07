<script lang="ts">
	// "What this means" and the methodology notes: the last two sections of the story
	import type story from '#lib/copy/story.json';

	let {
		means,
		method,
		f
	}: { means: typeof story.means; method: typeof story.method; f: (s: string) => string } = $props();
</script>

<!-- WHAT THIS MEANS -->
<section class="chapter wrap means" aria-labelledby="means-h">
	<p class="kicker">{means.kicker}</p>
	<h2 id="means-h">{means.headline}</h2>
	<ol>
		{#each means.items as it}
			<li><h3>{it.title}</h3><p>{@html f(it.body)}</p></li>
		{/each}
	</ol>
</section>

<!-- METHODOLOGY -->
<section class="chapter wrap method" aria-labelledby="method-h">
	<h2 id="method-h">{method.headline}</h2>
	{#each method.sections as s, i}
		<details open={i === 0}>
			<summary>{s.title}</summary>
			<div class="prose">{#each s.body as p}<p>{@html f(p)}</p>{/each}</div>
		</details>
	{/each}
</section>

<style>
	.chapter {
		padding-block: clamp(4rem, 12vw, 8rem);
	}
	.chapter h2 {
		max-width: 22ch;
	}
	.means ol {
		list-style: none;
		counter-reset: m;
		padding: 0;
		display: grid;
		gap: 1.5rem;
		max-width: 60rem;
	}
	.means li {
		counter-increment: m;
		border-top: 1px solid var(--ink);
		padding-top: 0.75rem;
		display: grid;
		grid-template-columns: 2.5rem 1fr;
		column-gap: 0.5rem;
	}
	.means li::before {
		content: counter(m, decimal-leading-zero);
		font-family: var(--font-mono);
		font-size: 0.85rem;
		grid-row: span 2;
		color: var(--ink);
	}
	.means h3,
	.means p {
		grid-column: 2;
		max-width: var(--measure);
	}
	.method details {
		border-top: 1px solid var(--ink);
		max-width: 48rem;
	}
	.method details:last-of-type {
		border-bottom: 1px solid var(--ink);
	}
	.method summary {
		cursor: pointer;
		min-height: 48px;
		display: flex;
		align-items: center;
		font-family: var(--font-display);
		font-size: 1.25rem;
		font-weight: 600;
	}
</style>

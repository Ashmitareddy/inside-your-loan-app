<script lang="ts">
	import { onMount } from 'svelte';
	import Hook from '#lib/components/Hook.svelte';
	import Scrolly from '#lib/components/Scrolly.svelte';
	import Beeswarm from '#lib/components/Beeswarm.svelte';
	import Owners from '#lib/components/Owners.svelte';
	import PermGrid from '#lib/components/PermGrid.svelte';
	import CheckYours from '#lib/components/CheckYours.svelte';
	import Closing from '#lib/components/Closing.svelte';
	import { makeFill } from '#lib/claims.js';
	import type { Network as NetData } from '#lib/data.js';
	import story from '#lib/copy/story.json';

	// Data is bundled into the page's JS (not serialised into the HTML), so the prerendered
	// HTML stays small and the headline paints first. Full claims with provenance: /data/claims.json
	import claims from '../../static/data/claims.min.json';
	import apps from '../../static/data/apps.json';
	import trackers from '../../static/data/trackers.json';
	import summary from '../../static/data/summary.json';
	import type { App, Claim, Summary, Tracker } from '#lib/data.js';
	const data = {
		claims: claims as Claim[],
		apps: apps as App[],
		trackers: trackers as unknown as Record<string, Tracker>,
		summary: summary as unknown as Summary
	};
	const fill = $derived(makeFill(data.claims));
	const f = (s: string) => fill(s);

	const SITE = 'https://inside-your-loan-app.vercel.app';
	const REPO = 'https://github.com/Ashmitareddy/inside-your-loan-app';
	const PORTFOLIO = 'https://ashmitareddy.vercel.app';

	let step1 = $state(0);
	let selectedApp = $state<string | null>(null);

	// hook chips: the eight most common tracker owners, all values from claims
	const chips = [1, 2, 3, 4, 5, 6, 7, 8].map((i) => ({
		label: f(`{claim:owner${i}_name}`),
		sub: f(`{claim:owner${i}_apps} of {claim:apps_with_report} apps`)
	}));

	// chapter 4 loads its data + component only when it approaches the viewport
	let netSection: HTMLElement;
	let net = $state<NetData | null>(null);
	let NetworkCmp = $state<typeof import('#lib/components/Network.svelte').default | null>(null);
	onMount(() => {
		const io = new IntersectionObserver(
			async (entries) => {
				if (!entries.some((e) => e.isIntersecting)) return;
				io.disconnect();
				const [mod, json] = await Promise.all([
					import('#lib/components/Network.svelte'),
					fetch('/data/network.json').then((r) => r.json())
				]);
				net = json;
				NetworkCmp = mod.default;
			},
			{ rootMargin: '800px 0px' }
		);
		io.observe(netSection);
		return () => io.disconnect();
	});

	const rbiGroups = ['Contacts', 'Call log', 'Storage & media', 'Phone state'];
</script>

<svelte:head>
	<title>{story.meta.title}</title>
	<meta name="description" content={f(story.meta.description)} />
	<link rel="canonical" href={SITE} />
	<meta property="og:type" content="article" />
	<meta property="og:title" content={story.meta.title} />
	<meta property="og:description" content={f(story.meta.description)} />
	<meta property="og:image" content={`${SITE}/og.png`} />
	<meta property="og:image:width" content="1200" />
	<meta property="og:image:height" content="630" />
	<meta property="og:url" content={SITE} />
	<meta name="twitter:card" content="summary_large_image" />
	<meta name="theme-color" content="#121417" />
	<link rel="icon" href="/favicon.svg" type="image/svg+xml" />
</svelte:head>

<a class="skip" href="#ch1">Skip to the findings</a>

<Hook chips={chips} headline={f(story.hook.headline)} dek={f(story.hook.dek)} />

<main>
	<!-- CH1 -->
	<section id="ch1" class="chapter wrap" aria-labelledby="ch1-h">
		<p class="kicker">{story.ch1.kicker}</p>
		<h2 id="ch1-h">{@html f(story.ch1.headline)}</h2>
		<div class="prose"><p>{@html f(story.ch1.intro)}</p></div>
		<Scrolly steps={story.ch1.steps.map(f)} bind:step={step1}>
			{#snippet graphic()}
				<Beeswarm
					apps={data.apps}
					stats={data.summary.category_stats.tracker_count}
					step={step1}
					bind:selected={selectedApp}
				/>
			{/snippet}
		</Scrolly>
		<p class="source-line ch1-source">{f(story.source)}</p>
	</section>

	<!-- CH2 -->
	<section id="ch2" class="chapter wrap" aria-labelledby="ch2-h">
		<p class="kicker">{story.ch2.kicker}</p>
		<h2 id="ch2-h">{@html f(story.ch2.headline)}</h2>
		<div class="two">
			<div class="prose">
				{#each story.ch2.body as p}<p>{@html f(p)}</p>{/each}
			</div>
			<div>
				<Owners owners={data.summary.owners} />
				<p class="source-line">{f(story.ch2.source)}</p>
			</div>
		</div>
	</section>

	<!-- CH3 -->
	<section id="ch3" class="chapter wrap" aria-labelledby="ch3-h">
		<p class="kicker">{story.ch3.kicker}</p>
		<h2 id="ch3-h">{@html f(story.ch3.headline)}</h2>
		<div class="two">
			<div>
				<div class="prose">
					{#each story.ch3.body as p}<p>{@html f(p)}</p>{/each}
				</div>
				<aside class="rbi" aria-labelledby="rbi-h">
					<p class="kicker" id="rbi-h">What the RBI says</p>
					{#each data.summary.rbi.quotes as q}
						<blockquote>
							<p>“{q.text}”</p>
						</blockquote>
					{/each}
					<p class="cite mono">
						<a href={data.summary.rbi.url} target="_blank" rel="noopener">{data.summary.rbi.document}</a>,
						para {data.summary.rbi.quotes[0].para}, issued {data.summary.rbi.issued}. Accessed {data.summary.rbi.accessed}.
						RE = regulated entity (bank/NBFC); DLA = digital lending app; LSP = lending service provider.
					</p>
					<p class="small">{@html f(story.ch3.rbi_note)}</p>
				</aside>
			</div>
			<div>
				<PermGrid
					apps={data.apps}
					groups={data.summary.sensitive_groups}
					prevalence={data.summary.permissions}
					{rbiGroups}
				/>
				<p class="source-line">{f(story.ch3.source)}</p>
			</div>
		</div>
	</section>

	<!-- CH4 -->
	<section id="ch4" class="chapter xray" aria-labelledby="ch4-h" bind:this={netSection}>
		<div class="wrap">
			<p class="kicker amber">{story.ch4.kicker}</p>
			<h2 id="ch4-h">{@html f(story.ch4.headline)}</h2>
			<div class="two">
				<div class="prose">
					{#each story.ch4.body as p}<p>{@html f(p)}</p>{/each}
				</div>
				<div>
					{#if NetworkCmp && net}
						<NetworkCmp {net} />
					{:else}
						<div class="net-placeholder" aria-hidden="true"></div>
					{/if}
					<p class="source-line">{f(story.source)}</p>
				</div>
			</div>
		</div>
	</section>

	<!-- CH5 -->
	<section id="ch5" class="chapter wrap" aria-labelledby="ch5-h">
		<p class="kicker">{story.ch5.kicker}</p>
		<h2 id="ch5-h">{@html f(story.ch5.headline)}</h2>
		<div class="prose"><p>{@html f(story.ch5.intro)}</p></div>
		<CheckYours apps={data.apps} trackers={data.trackers} nGroups={data.summary.sensitive_groups.length} />
	</section>

	<Closing means={story.means} method={story.method} {f} />
</main>

<footer class="xray">
	<div class="wrap">
		<p class="byline">
			Reported, analysed and built by <a href={PORTFOLIO}>Ashmita Reddy</a>.
			Code and data on <a href={REPO}>GitHub</a> (MIT; data keeps its source licence).
		</p>
		<p class="small">{@html f(story.credits)}</p>
	</div>
</footer>

<style>
	.skip {
		position: absolute;
		left: -999px;
		top: 0;
		background: var(--amber);
		color: var(--ink);
		padding: 0.75rem 1rem;
		z-index: 200;
	}
	.skip:focus {
		left: 0;
	}
	.chapter {
		padding-block: clamp(4rem, 12vw, 8rem);
	}
	.chapter h2 {
		max-width: 22ch;
	}
	.two {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 2rem;
	}
	@media (min-width: 960px) {
		.two {
			grid-template-columns: minmax(18rem, 0.8fr) minmax(0, 1.2fr);
			gap: 3.5rem;
			align-items: start;
		}
	}
	.rbi {
		border-top: 3px double var(--ink);
		border-bottom: 3px double var(--ink);
		padding: 1rem 0;
		margin: 1.5rem 0;
		max-width: var(--measure);
	}
	.rbi blockquote {
		margin: 0 0 0.8rem;
		font-family: var(--font-display);
		font-size: 1.15rem;
		line-height: 1.4;
		font-style: italic;
	}
	.cite {
		font-size: 0.75rem;
	}
	.small {
		font-size: 0.85rem;
	}
	.xray .amber,
	.xray .kicker {
		color: var(--amber);
	}
	#ch4 {
		padding-block: clamp(4rem, 12vw, 8rem);
	}
	.net-placeholder {
		aspect-ratio: 1 / 0.9;
		max-height: 620px;
		border: 1px solid rgb(242 237 228 / 0.2);
	}
	footer {
		padding-block: 3rem 4rem;
	}
	.byline {
		font-family: var(--font-display);
		font-size: 1.3rem;
	}
	footer a {
		display: inline-block;
		min-height: 44px;
	}
</style>

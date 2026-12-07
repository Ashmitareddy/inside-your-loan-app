<script lang="ts">
	import { onMount } from 'svelte';

	let {
		chips,
		headline,
		dek
	}: { chips: { label: string; sub: string }[]; headline: string; dek: string } = $props();

	let section: HTMLElement;
	let animated = $state(false);

	onMount(() => {
		if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
		let kill = () => {};
		(async () => {
			const [{ gsap }, { ScrollTrigger }] = await Promise.all([
				import('gsap'),
				import('gsap/ScrollTrigger')
			]);
			gsap.registerPlugin(ScrollTrigger);
			animated = true;
			const tl = gsap.timeline({
				defaults: { ease: 'power2.out' },
				scrollTrigger: { trigger: section, start: 'top top', end: 'bottom bottom', scrub: 0.6 }
			});
			tl.fromTo(section.querySelector('.shell'), { opacity: 1 }, { opacity: 0.1, duration: 1 })
				.fromTo(section.querySelector('.ribs'), { opacity: 0 }, { opacity: 1, duration: 0.6 }, 0.2)
				.fromTo(
					section.querySelectorAll('.chip'),
					{ opacity: 0, scale: 0.85 },
					{ opacity: 1, scale: 1, stagger: 0.12, duration: 0.4 },
					0.5
				)
				.fromTo(section.querySelector('.reveal'), { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.6 });
			kill = () => {
				tl.scrollTrigger?.kill();
				tl.kill();
			};
		})();
		return () => kill();
	});
</script>

<section class="hook xray" class:animated bind:this={section} aria-labelledby="hook-title">
	<div class="sticky">
		<div class="copy">
			<p class="kicker">An X-ray of India’s finance apps</p>
			<h1 id="hook-title">{@html headline}</h1>
			<p class="dek reveal">{@html dek}</p>
		</div>
		<figure class="phone" aria-label="Illustration: a phone seen as an X-ray, with tracker companies' code shown as chips inside">
			<div class="ribs" aria-hidden="true"><span class="notch"></span></div>
			<p class="scanlabel ribs" aria-hidden="true">Scan · static analysis</p>
			<ul class="chips">
				{#each chips as c (c.label)}
					<li class="chip">
						<span class="chip-label">{c.label}</span>
						<span class="chip-sub">{c.sub}</span>
					</li>
				{/each}
			</ul>
			<div class="shell" aria-hidden="true"></div>
		</figure>
	</div>
</section>

<style>
	.hook {
		position: relative;
	}
	.animated {
		height: 260vh;
	}
	.sticky {
		min-height: 100svh;
		display: grid;
		grid-template-columns: 1fr;
		align-items: center;
		gap: 1.5rem;
		padding: 4.5rem var(--gutter) 2.5rem;
		max-width: 76rem;
		margin-inline: auto;
	}
	.animated .sticky {
		position: sticky;
		top: 0;
		height: 100svh;
		padding-block: 1.5rem;
	}
	@media (min-width: 860px) {
		.sticky {
			grid-template-columns: 1.15fr 0.85fr;
		}
	}
	h1 {
		font-size: clamp(2.3rem, 7.5vw, 5rem);
		font-weight: 500;
		line-height: 1;
	}
	.hook :global(.big) {
		color: var(--amber);
		font-variant-numeric: lining-nums;
		font-weight: 700;
	}
	.dek {
		font-size: 1.05rem;
		max-width: 32rem;
	}
	.kicker {
		color: var(--amber);
	}

	/* the phone: plain HTML so its labels keep real text sizes at any width */
	.phone {
		position: relative;
		margin: 0;
		justify-self: center;
		width: min(82vw, 300px);
		aspect-ratio: 1 / 1.75;
		padding: 3.25rem 0.9rem 1rem;
		border-radius: 2rem;
		overflow: hidden;
	}
	.ribs {
		position: absolute;
		inset: 0;
		border-radius: inherit;
		border: 1.5px dashed color-mix(in srgb, var(--paper) 50%, transparent);
		background: repeating-linear-gradient(
			to bottom,
			color-mix(in srgb, var(--paper) 6%, transparent) 0 1px,
			transparent 1px 4px
		);
	}
	.notch {
		position: absolute;
		top: 0.75rem;
		left: 50%;
		width: 3.5rem;
		height: 0.45rem;
		translate: -50% 0;
		border-radius: 1rem;
		background: color-mix(in srgb, var(--paper) 40%, transparent);
	}
	p.scanlabel {
		position: absolute;
		inset: 1.75rem 0 auto;
		border: 0;
		background: none;
		margin: 0;
		text-align: center;
		font-family: var(--font-mono);
		font-size: 0.75rem;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: color-mix(in srgb, var(--paper) 65%, transparent);
	}
	.chips {
		position: relative;
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.6rem;
	}
	.chip {
		display: grid;
		gap: 0.1rem;
		padding: 0.4rem 0.3rem;
		text-align: center;
		background: var(--ink);
		border: 1.5px solid var(--amber);
		border-radius: 3px;
		box-shadow:
			-6px 0 0 -4.5px var(--amber),
			6px 0 0 -4.5px var(--amber);
	}
	.chip-label {
		font-family: var(--font-body);
		font-weight: 600;
		font-size: 0.875rem;
		line-height: 1.2;
		color: var(--paper);
	}
	.chip-sub {
		font-family: var(--font-mono);
		font-size: 0.75rem;
		line-height: 1.2;
		color: var(--amber);
		white-space: nowrap;
	}
	.shell {
		position: absolute;
		inset: 0;
		border-radius: inherit;
		background: var(--paper);
		pointer-events: none;
	}
	/* static version (no JS / reduced motion): already X-rayed */
	.hook:not(.animated) .shell {
		opacity: 0.1;
	}
	@media (max-width: 859px) {
		.animated .sticky {
			grid-template-rows: auto 1fr;
			align-content: start;
		}
		.phone {
			align-self: start;
			max-height: 56svh;
			aspect-ratio: auto;
		}
		h1 {
			font-size: clamp(2rem, 9vw, 3rem);
		}
	}
</style>

<script lang="ts">
	import { onMount, type Snippet } from 'svelte';

	// Sticky graphic + stepping text. Native scrolling always; Scrollama only reports
	// which step is in view. Without JS every step is simply shown in order.
	let {
		steps,
		step = $bindable(0),
		graphic
	}: { steps: string[]; step?: number; graphic: Snippet } = $props();

	let container: HTMLElement;

	onMount(() => {
		let scroller: { destroy: () => void } | null = null;
		(async () => {
			const { default: scrollama } = await import('scrollama');
			const s = scrollama();
			s.setup({ step: container.querySelectorAll('.step'), offset: 0.65 as never }).onStepEnter(
				({ index }: { index: number }) => (step = index)
			);
			scroller = s;
		})();
		return () => scroller?.destroy();
	});
</script>

<div class="scrolly" bind:this={container}>
	<div class="graphic">{@render graphic()}</div>
	<div class="steps">
		{#each steps as s, i (i)}
			<div class="step" class:active={i === step}>
				<div class="card">{@html s}</div>
			</div>
		{/each}
	</div>
</div>

<style>
	.scrolly {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		position: relative;
	}
	.graphic {
		min-width: 0;
		position: sticky;
		top: 0;
		padding-top: 0.75rem;
		background: var(--paper);
		/* phones: graphic stays on top; cards rise from below and slide under it */
		z-index: 2;
	}
	.steps {
		position: relative;
		z-index: 1;
	}
	/* phones: the card rests in the lower part of the screen, below the sticky graphic */
	.step {
		min-height: 100svh;
		display: flex;
		align-items: flex-start;
		padding-top: 60svh;
	}
	.step:first-child {
		margin-top: -10svh;
	}
	.card {
		background: var(--paper);
		border: 2px solid var(--ink);
		padding: 0.9rem 1.1rem;
		max-width: 30rem;
		box-shadow: 6px 6px 0 var(--ink);
		transition: opacity 400ms var(--ease-out);
		opacity: 0.55;
	}
	.step.active .card {
		opacity: 1;
	}
	.card :global(p:last-child) {
		margin-bottom: 0;
	}
	@media (min-width: 900px) {
		.scrolly {
			grid-template-columns: minmax(18rem, 0.75fr) minmax(0, 1.25fr);
			gap: 3rem;
		}
		.graphic {
			grid-column: 2;
			grid-row: 1;
			height: 100svh;
			display: flex;
			flex-direction: column;
			justify-content: center;
			padding: 0;
			background: none;
		}
		.steps {
			grid-column: 1;
			grid-row: 1;
		}
		.step {
			align-items: center;
			padding-top: 0;
			min-height: 100svh;
		}
		.step:first-child {
			margin-top: 0;
		}
	}
</style>

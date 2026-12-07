<script lang="ts">
	import { onMount } from 'svelte';
	import { select } from 'd3-selection';
	import { zoom, zoomIdentity, type ZoomTransform } from 'd3-zoom';
	import type { Network, NetNode } from '#lib/data.js';
	import { alpha, categoryColour, readPalette, type Palette } from '#lib/palette.js';
	import NetLegend from './NetLegend.svelte';

	let { net }: { net: Network } = $props();

	let P: Palette;
	let canvas: HTMLCanvasElement;
	let host3d: HTMLDivElement;
	let width = $state(320);
	let height = $derived(Math.min(Math.max(width * 0.9, 320), 620));
	let selected = $state<NetNode | null>(null);
	let mode = $state<'2d' | '3d'>('2d');
	let can3d = $state(false);
	let transform: ZoomTransform = zoomIdentity;

	const byId = $derived(new Map(net.nodes.map((n) => [n.id, n])));
	const neighbours = $derived.by(() => {
		const m = new Map<string, Set<string>>();
		for (const l of net.links) {
			if (!m.has(l.source)) m.set(l.source, new Set());
			if (!m.has(l.target)) m.set(l.target, new Set());
			m.get(l.source)!.add(l.target);
			m.get(l.target)!.add(l.source);
		}
		return m;
	});
	const twinIds = $derived(new Set(net.twins.flatMap((t) => t.apps.map((a) => `a:${a}`))));
	const radius = (n: NetNode) => (n.type === 'app' ? 4.5 : 2 + Math.sqrt(n.degree) * 1.3);
	const pad = 24;
	const px = (n: NetNode) => pad + n.x * (width - 2 * pad);
	const py = (n: NetNode) => pad + n.y * (height - 2 * pad);

	function draw() {
		if (!canvas || !P) return;
		const dpr = window.devicePixelRatio || 1;
		canvas.width = width * dpr;
		canvas.height = height * dpr;
		const ctx = canvas.getContext('2d')!;
		ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
		ctx.clearRect(0, 0, width, height);
		ctx.save();
		ctx.translate(transform.x, transform.y);
		ctx.scale(transform.k, transform.k);
		const hot = selected ? neighbours.get(selected.id) ?? new Set() : null;
		const lw = 1 / transform.k;
		for (const l of net.links) {
			const a = byId.get(l.source)!;
			const t = byId.get(l.target)!;
			const lit = selected && (l.source === selected.id || l.target === selected.id);
			ctx.strokeStyle = lit ? P.amber : alpha(P.paper, 0.09);
			ctx.lineWidth = lit ? 1.6 * lw : lw;
			ctx.beginPath();
			ctx.moveTo(px(a), py(a));
			ctx.lineTo(px(t), py(t));
			ctx.stroke();
		}
		for (const n of net.nodes) {
			const dim = hot && n.id !== selected!.id && !hot.has(n.id);
			ctx.globalAlpha = dim ? 0.2 : 1;
			ctx.beginPath();
			const r = radius(n) / Math.sqrt(transform.k);
			if (n.type === 'app' && n.category === 'bank') {
				ctx.rect(px(n) - r, py(n) - r, 2 * r, 2 * r);
			} else {
				ctx.arc(px(n), py(n), r, 0, Math.PI * 2);
			}
			if (n.type === 'tracker') {
				ctx.fillStyle = alpha(P.paper, 0.75);
				ctx.fill();
			} else {
				ctx.fillStyle = categoryColour(P, n.category);
				ctx.fill();
				if (twinIds.has(n.id)) {
					ctx.strokeStyle = P.amber;
					ctx.lineWidth = 2 * lw;
					ctx.stroke();
				}
			}
		}
		ctx.globalAlpha = 1;
		// annotation layer: name each twin group once, and the row of tracker-free apps
		if (!selected) {
			ctx.font = `italic ${14 / transform.k}px "Newsreader", serif`;
			ctx.fillStyle = P.amber;
			for (const t of net.twins) {
				const ns = t.apps.map((a) => byId.get(`a:${a}`)!).filter(Boolean);
				const cx = Math.max(...ns.map(px));
				const cy = ns.reduce((acc, n) => acc + py(n), 0) / ns.length;
				const label = t.names.map((n) => n.split(/[:\-–]/)[0].trim()).join(' + ');
				const text = `SDK twins: ${label}`;
				const right = (cx + transform.x / transform.k) * transform.k > width * 0.55;
				ctx.textAlign = right ? 'right' : 'left';
				const tx = right ? cx - 16 / transform.k : cx + 10 / transform.k;
				ctx.strokeStyle = P.ink;
				ctx.lineWidth = 4 / transform.k;
				ctx.strokeText(text, tx, cy - 12 / transform.k);
				ctx.fillText(text, tx, cy - 12 / transform.k);
				ctx.textAlign = 'left';
			}
			const bare = net.nodes.filter((n) => n.type === 'app' && n.degree === 0);
			if (bare.length) {
				ctx.fillStyle = alpha(P.paper, 0.8);
				ctx.fillText('apps with no tracker code found', pad, py(bare[0]) - 14 / transform.k);
			}
		}
		if (selected) {
			ctx.font = `600 ${13 / transform.k}px "Instrument Sans", sans-serif`;
			ctx.fillStyle = P.amber;
			ctx.fillText(selected.label, px(selected) + 8 / transform.k, py(selected) - 8 / transform.k);
		}
		ctx.restore();
	}

	function pick(ev: MouseEvent) {
		const rect = canvas.getBoundingClientRect();
		const [mx, my] = transform.invert([ev.clientX - rect.left, ev.clientY - rect.top]);
		let best: NetNode | null = null;
		let bestD = (22 / transform.k) ** 2; // generous tap radius
		for (const n of net.nodes) {
			const d = (px(n) - mx) ** 2 + (py(n) - my) ** 2;
			if (d < bestD) {
				bestD = d;
				best = n;
			}
		}
		selected = best && best.id !== selected?.id ? best : null;
	}

	$effect(() => {
		// redraw whenever size or selection changes
		void width;
		void height;
		void selected;
		if (mode === '2d') draw();
	});

	onMount(() => {
		P = readPalette();
		draw();
		const z = zoom<HTMLCanvasElement, unknown>()
			.scaleExtent([1, 6])
			// never trap native scrolling: one finger / plain wheel scroll the page;
			// two-finger pinch or ctrl+wheel (trackpad pinch) zoom the graph
			.filter((e: Event) => {
				if (e.type === 'wheel') return (e as WheelEvent).ctrlKey;
				if (e.type.startsWith('touch')) return (e as TouchEvent).touches.length > 1;
				return !(e as MouseEvent).button;
			})
			.on('zoom', (e) => {
				transform = e.transform;
				draw();
			});
		select(canvas).call(z);
		const nav = navigator as Navigator & { deviceMemory?: number };
		const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
		const gl = (() => {
			try {
				return !!document.createElement('canvas').getContext('webgl2');
			} catch {
				return false;
			}
		})();
		can3d =
			gl &&
			!reduced &&
			(nav.deviceMemory ?? 8) > 4 &&
			(navigator.hardwareConcurrency ?? 8) > 4 &&
			matchMedia('(min-width: 900px) and (pointer: fine)').matches;
	});

	let unmount3d: (() => void) | null = null;
	async function show3d() {
		mode = '3d';
		const { mount3d } = await import('#lib/net3d.js');
		unmount3d = await mount3d(host3d, net, { width, height }, P, twinIds);
	}
	function show2d() {
		unmount3d?.();
		unmount3d = null;
		mode = '2d';
		queueMicrotask(draw);
	}
</script>

<figure class="net" bind:clientWidth={width}>
	<p class="visually-hidden">
		Network of {net.nodes.filter((n) => n.type === 'app').length} apps, each linked to the
		{net.nodes.filter((n) => n.type === 'tracker').length} trackers whose code it contains.
		{net.twins.length} groups of apps share near-identical tracker sets:
		{net.twins.map((t) => t.names.join(', ')).join('; ')}. Use “Check yours” below to read any
		single app’s trackers as text.
	</p>
	<div class="stage" style:height="{height}px">
		<canvas
			bind:this={canvas}
			style:width="{width}px"
			style:height="{height}px"
			class:hidden={mode !== '2d'}
			onclick={pick}
			aria-hidden="true"
		></canvas>
		<div class="host3d" bind:this={host3d} class:hidden={mode !== '3d'}></div>
	</div>
	<div class="bar">
			<NetLegend />
		{#if can3d}
			<button type="button" onclick={() => (mode === '2d' ? show3d() : show2d())}>
				{mode === '2d' ? 'Open in 3D' : 'Back to 2D'}
			</button>
		{/if}
	</div>
	<p class="readout" aria-live="polite">
		{#if selected}
			<strong>{selected.label}</strong>
			{#if selected.type === 'app'}
				contains code from {selected.degree} trackers.
			{:else}
				({selected.owner}) appears in {selected.degree} apps.
			{/if}
		{:else}
			Tap a dot to light up its links. Pinch (or ctrl + scroll) to zoom.
		{/if}
	</p>
</figure>

<style>
	.net {
		margin: 0;
	}
	.stage {
		position: relative;
		border: 1px solid rgb(242 237 228 / 0.2);
	}
	canvas {
		display: block;
		touch-action: pan-x pan-y;
		cursor: crosshair;
	}
	.host3d {
		position: absolute;
		inset: 0;
	}
	.hidden {
		display: none;
	}
	.bar {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 1rem;
		flex-wrap: wrap;
		margin-top: 0.5rem;
	}
	button {
		font: inherit;
		font-size: 0.85rem;
		min-height: 44px;
		padding: 0 1rem;
		background: transparent;
		color: var(--paper);
		border: 1px solid var(--amber);
		cursor: pointer;
	}
	button:hover {
		background: var(--amber);
		color: var(--ink);
	}
	.readout {
		min-height: 3em;
		font-size: 0.9rem;
	}
</style>

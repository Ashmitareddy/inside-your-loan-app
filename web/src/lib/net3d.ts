// The optional 3D view of the chapter 4 network. Loaded only when a reader asks for it.
import type { Network, NetNode } from './data';
import { alpha, categoryColour, type Palette } from './palette';

export async function mount3d(
	host: HTMLElement,
	net: Network,
	size: { width: number; height: number },
	p: Palette,
	twinIds: Set<string>
): Promise<() => void> {
	const { default: ForceGraph3D } = await import('3d-force-graph');
	const g = new ForceGraph3D(host, { controlType: 'orbit' })
		.width(size.width)
		.height(size.height)
		.backgroundColor(p.ink)
		.graphData({
			nodes: net.nodes.map((n) => ({ ...n })),
			links: net.links.map((l) => ({ ...l }))
		})
		.nodeLabel((n: object) => (n as NetNode).label)
		.nodeColor((n: object) => {
			const nn = n as NetNode;
			if (nn.type === 'tracker') return p.paper;
			return twinIds.has(nn.id) ? p.amber : categoryColour(p, nn.category);
		})
		.nodeVal((n: object) => ((n as NetNode).type === 'tracker' ? 1 + (n as NetNode).degree / 3 : 2))
		.linkColor(() => alpha(p.paper, 0.18))
		.enableNodeDrag(false);
	// slow auto-rotate until the reader touches it
	let angle = 0;
	let spinning = true;
	const dist = 420;
	const spin = () => {
		if (!spinning) return;
		angle += 0.0025;
		g.cameraPosition({ x: dist * Math.sin(angle), z: dist * Math.cos(angle) });
		requestAnimationFrame(spin);
	};
	spin();
	host.addEventListener('pointerdown', () => (spinning = false), { once: true });
	return () => {
		spinning = false;
		(g as unknown as { _destructor?: () => void })._destructor?.();
		host.innerHTML = '';
	};
}

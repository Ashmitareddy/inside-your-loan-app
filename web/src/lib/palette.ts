// Canvas and WebGL can't read CSS variables, so the palette is read from global.css at
// runtime: the hex values are defined in one place only.
export type Palette = Record<'ink' | 'paper' | 'amber' | 'coral' | 'moss' | 'steel', string>;

export function readPalette(): Palette {
	const s = getComputedStyle(document.documentElement);
	const v = (name: string) => s.getPropertyValue(`--${name}`).trim();
	return {
		ink: v('ink'),
		paper: v('paper'),
		amber: v('amber'),
		coral: v('coral'),
		moss: v('moss'),
		steel: v('steel')
	};
}

/** '#f2ede4', 0.5 -> 'rgba(242,237,228,0.5)' */
export function alpha(hex: string, a: number): string {
	const n = parseInt(hex.replace('#', ''), 16);
	return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}

export function categoryColour(p: Palette, category: string | null | undefined): string {
	return category === 'loan' ? p.coral : category === 'bank' ? p.moss : p.steel;
}

// Copy never contains hand-typed numbers: it holds {claim:id} tokens that are replaced
// with values from claims.json at build time. An unknown id fails the build.
import type { Claim } from './data';

export function formatClaim(c: Claim): string {
	const v = c.value;
	switch (c.unit) {
		case 'percent':
			return `${Math.round(Number(v) * 100)}%`;
		case 'count':
		case 'trackers':
		case 'permission groups':
			return Number.isInteger(Number(v)) ? String(v) : Number(v).toFixed(1);
		case 'installs': {
			const n = Number(v);
			if (n >= 1e7) return `${n / 1e7} crore`;
			if (n >= 1e5) return `${n / 1e5} lakh`;
			return n.toLocaleString('en-IN');
		}
		case 'date':
			return new Date(String(v) + 'T00:00:00Z').toLocaleDateString('en-IN', {
				day: 'numeric',
				month: 'short',
				year: 'numeric',
				timeZone: 'UTC'
			});
		default:
			return String(v);
	}
}

export function makeFill(claims: Claim[]) {
	const byId = new Map(claims.map((c) => [c.id, c]));
	return function fill(text: string): string {
		return text.replace(/\{claim:([a-z0-9_]+)\}/g, (_, id: string) => {
			const c = byId.get(id);
			if (!c) throw new Error(`copy references unknown claim "${id}"`);
			return formatClaim(c);
		});
	};
}

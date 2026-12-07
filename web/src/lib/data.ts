// Types for the files in static/data, all written by pipeline/analysis/claims.py.

export type Category = 'loan' | 'bank' | 'payments' | 'investing' | 'baseline';
export const CATEGORIES: Category[] = ['loan', 'bank', 'payments', 'investing', 'baseline'];
export const CATEGORY_LABEL: Record<Category, string> = {
	loan: 'Loan apps',
	bank: 'Bank apps',
	payments: 'Payments / UPI',
	investing: 'Investing',
	baseline: 'Non-finance'
};

// What the page needs from a claim; claims.json adds n, description, source_file, computed_by
export interface Claim {
	id: string;
	value: number | string;
	unit: string;
}

export interface App {
	id: string;
	name: string;
	category: Category;
	developer: string;
	has_report: boolean;
	version: string | null;
	report_date: string | null;
	tracker_count: number | null;
	sensitive_group_count: number | null;
	trackers: number[];
	sensitive: string[];
	sensitive_perms: string[];
}

export interface Tracker {
	id: number;
	name: string;
	owner: string;
	country: string;
	categories: string[];
	apps: number;
}

export interface CatStat {
	n: number;
	median: number;
	ci_low: number;
	ci_high: number;
	min: number;
	max: number;
}

export interface Summary {
	n_apps_with_report: number;
	category_stats: Record<'tracker_count' | 'sensitive_group_count', Record<Category, CatStat>>;
	owners: {
		parent_company: string;
		country: string;
		apps: number;
		n: number;
		share: number;
		by_category: Record<Category, { apps: number; n: number; share: number }>;
	}[];
	permissions: { sensitive_group: string; category: Category; apps: number; n: number; share: number }[];
	sensitive_groups: string[];
	rbi: {
		document: string;
		reference: string;
		issued: string;
		url: string;
		accessed: string;
		quotes: { para: string; text: string }[];
		glossary: Record<string, string>;
	};
}

export interface NetNode {
	id: string;
	type: 'app' | 'tracker';
	label: string;
	category?: Category;
	owner?: string;
	degree: number;
	twin_group?: number | null;
	x: number;
	y: number;
}
export interface Network {
	nodes: NetNode[];
	links: { source: string; target: string }[];
	twins: {
		apps: string[];
		names: string[];
		developers: string[];
		categories: Category[];
		shared_trackers: string[];
		min_jaccard: number;
	}[];
}

// Exodus serves the newest report for a package at /latest/; with no report it 404s, so
// those apps link to the search page instead.
export const exodusUrl = (a: App) =>
	a.has_report
		? `https://reports.exodus-privacy.eu.org/en/reports/${a.id}/latest/`
		: `https://reports.exodus-privacy.eu.org/en/reports/search/${a.id}/`;

export function fmtDate(iso: string | null): string {
	if (!iso) return '—';
	const d = new Date(iso + 'T00:00:00Z');
	return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}

"""App-tracker network, tracker co-occurrence, and "SDK twins".

- Bipartite graph: app nodes <-> tracker nodes (an edge = the app contains that tracker's code).
- Tracker co-occurrence: weighted projection onto trackers (weight = apps containing both).
- Jaccard similarity between every pair of apps' tracker sets.
- SDK twins: connected groups of apps where each linked pair has Jaccard >= 0.9 and both
  apps contain >= 5 trackers. An observation about shared code, not a claim of anything else.

Output: data/processed/network.json (nodes with precomputed 2D positions, links, twins).
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path

import networkx as nx
import polars as pl
from networkx.algorithms import bipartite

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
TWIN_JACCARD = 0.9
TWIN_MIN_TRACKERS = 5
SEED = 7


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def find_twins(sets: dict[str, set], threshold=TWIN_JACCARD, min_size=TWIN_MIN_TRACKERS):
    g = nx.Graph()
    pairs = []
    big = {k: v for k, v in sets.items() if len(v) >= min_size}
    for a, b in itertools.combinations(sorted(big), 2):
        j = jaccard(big[a], big[b])
        if j >= threshold:
            g.add_edge(a, b, jaccard=j)
            pairs.append((a, b, j))
    groups = [sorted(c) for c in nx.connected_components(g)]
    return sorted(groups, key=lambda c: (-len(c), c[0])), pairs


def main() -> None:
    m = pl.read_parquet(PROC / "app_metrics.parquet").filter("has_report")
    tr = pl.read_parquet(PROC / "app_trackers.parquet")
    owners = pl.read_csv(ROOT / "data" / "curated" / "tracker_owner.csv")
    owner_of = dict(owners.select("tracker_name", "parent_company").iter_rows())

    # built in sorted order so edge order (and the exported link list) is stable
    sets: dict[str, set] = {}
    for pid, tid in tr.sort(["package_id", "tracker_id"]).select("package_id", "tracker_id").rows():
        sets.setdefault(pid, set()).add(tid)
    for pid in m["package_id"]:
        sets.setdefault(pid, set())

    B = nx.Graph()
    app_nodes = [f"a:{p}" for p in m["package_id"]]
    tr_names = dict(tr.select("tracker_id", "tracker_name").unique().iter_rows())
    tr_nodes = [f"t:{t}" for t in sorted(tr_names)]
    B.add_nodes_from(app_nodes, bipartite=0)
    B.add_nodes_from(tr_nodes, bipartite=1)
    B.add_edges_from((f"a:{p}", f"t:{t}") for p, ts in sets.items() for t in ts)

    # precomputed layout so phones need no physics; normalised to [0, 1].
    # Apps with no trackers have no edges: they go in a row along the bottom instead of
    # being flung to the edge by the force layout.
    connected = B.subgraph([n for n in B if B.degree(n) > 0])
    pos = nx.spring_layout(connected, seed=SEED, k=0.45, iterations=500)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    span_y = max(ys) - min(ys)
    isolates = sorted(n for n in B if B.degree(n) == 0)
    for i, n in enumerate(isolates):
        frac = (i + 1) / (len(isolates) + 1)
        pos[n] = (min(xs) + frac * (max(xs) - min(xs)), max(ys) + 0.12 * span_y)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]

    def norm(v, lo, hi):
        return round((v - lo) / (hi - lo), 4)

    co = bipartite.weighted_projected_graph(B, tr_nodes)
    top_pairs = sorted(co.edges(data="weight"), key=lambda e: (-e[2], e[0], e[1]))[:10]

    twins, twin_pairs = find_twins(sets)
    twin_of = {p: i for i, grp in enumerate(twins) for p in grp}
    cat = dict(m.select("package_id", "category").iter_rows())
    name = dict(m.select("package_id", "app_name").iter_rows())
    dev = dict(m.select("package_id", "developer").iter_rows())
    prevalence = {t: B.degree(f"t:{t}") for t in tr_names}

    nodes = [
        {
            "id": n,
            "type": "app",
            "label": name[n[2:]],
            "category": cat[n[2:]],
            "degree": B.degree(n),
            "twin_group": twin_of.get(n[2:]),
            "x": norm(pos[n][0], min(xs), max(xs)),
            "y": norm(pos[n][1], min(ys), max(ys)),
        }
        for n in app_nodes
    ] + [
        {
            "id": n,
            "type": "tracker",
            "label": tr_names[int(n[2:])],
            "owner": owner_of[tr_names[int(n[2:])]],
            "degree": prevalence[int(n[2:])],
            "x": norm(pos[n][0], min(xs), max(xs)),
            "y": norm(pos[n][1], min(ys), max(ys)),
        }
        for n in tr_nodes
    ]
    # every edge as {source: app, target: tracker}
    links = [
        {"source": u, "target": v} if u.startswith("a:") else {"source": v, "target": u}
        for u, v in B.edges()
    ]
    out = {
        "nodes": nodes,
        "links": links,
        "twins": [
            {
                "apps": grp,
                "names": [name[p] for p in grp],
                "developers": sorted({dev[p] for p in grp}),
                "categories": sorted({cat[p] for p in grp}),
                "shared_trackers": sorted(
                    tr_names[t] for t in set.intersection(*(sets[p] for p in grp))
                ),
                "min_jaccard": round(min(j for a, b, j in twin_pairs if a in grp and b in grp), 3),
            }
            for grp in twins
        ],
        "top_cooccurring_pairs": [
            {"a": tr_names[int(a[2:])], "b": tr_names[int(b[2:])], "apps": w}
            for a, b, w in top_pairs
        ],
        "max_jaccard_loan_pairs": round(
            max(
                (
                    jaccard(sets[a], sets[b])
                    for a, b in itertools.combinations(sorted(sets), 2)
                    if cat[a] == cat[b] == "loan"
                    and min(len(sets[a]), len(sets[b])) >= TWIN_MIN_TRACKERS
                ),
                default=0.0,
            ),
            3,
        ),
        "params": {"twin_jaccard": TWIN_JACCARD, "twin_min_trackers": TWIN_MIN_TRACKERS},
    }
    (PROC / "network.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"{len(nodes)} nodes, {len(out['links'])} links, {len(twins)} twin groups")
    for t in out["twins"]:
        print(t["names"], t["developers"], len(t["shared_trackers"]), t["min_jaccard"])


if __name__ == "__main__":
    main()

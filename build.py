#!/usr/bin/env python3
"""Build index.html for the Conway 99-graph page.

Re-skin with a better graph:
    python3 build.py [path/to/graph.edges] [label]
Defaults to the verified published twin-lift candidate (4327/4950). All scores are
recomputed from the edges file, so the numbers can never go stale.
Widget fragments are read read-only from ../conway99/.
"""
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE.parent / "conway99"
BUILD = 5


def load_edges(path):
    edges = []
    for line in pathlib.Path(path).read_text().splitlines():
        p = line.split()
        if len(p) >= 2 and p[0].isdigit() and p[1].isdigit():
            edges.append((int(p[0]), int(p[1])))
    return edges


def score(edges, n=99):
    adj = [set() for _ in range(n)]
    for a, b in edges:
        adj[a].add(b)
        adj[b].add(a)
    lam_good = mu_good = 0
    first_broken_link = None
    for a in range(n):
        for b in range(a + 1, n):
            c = len(adj[a] & adj[b])
            if b in adj[a]:
                if c == 1:
                    lam_good += 1
                elif first_broken_link is None:
                    first_broken_link = (a, b)
            elif c == 2:
                mu_good += 1
    deg_good = sum(1 for a in range(n) if len(adj[a]) == 14)
    return {
        "edges": len(edges),
        "lam_good": lam_good, "lam_total": len(edges),
        "mu_good": mu_good, "mu_total": n * (n - 1) // 2 - len(edges),
        "pairs_good": lam_good + mu_good, "pairs_total": n * (n - 1) // 2,
        "deg_good": deg_good,
        "caisc": deg_good + lam_good + mu_good, "caisc_total": 99 + n * (n - 1) // 2,
        "broken_links": len(edges) - lam_good,
        "first_broken_link": first_broken_link,
    }


def layout4d(edges, n=99, seed=11):
    """Deterministic 4D force-directed layout (Fruchterman-Reingold)."""
    E = np.array(edges)
    rng = np.random.default_rng(seed)
    pos = rng.normal(0, 1, (n, 4))
    pos /= np.linalg.norm(pos, axis=1, keepdims=True)
    k = 0.62
    for it in range(900):
        temp = 0.08 * (1 - it / 900) + 0.002
        d = pos[:, None, :] - pos[None, :, :]
        dist = np.linalg.norm(d, axis=2)
        np.fill_diagonal(dist, 1e9)
        F = ((k * k / dist ** 2)[:, :, None] * d / dist[:, :, None]).sum(axis=1)
        ev = pos[E[:, 1]] - pos[E[:, 0]]
        ed = np.linalg.norm(ev, axis=1, keepdims=True)
        fa = ev * (ed / k)
        np.add.at(F, E[:, 0], fa)
        np.add.at(F, E[:, 1], -fa)
        F -= pos * 0.35
        step = np.linalg.norm(F, axis=1, keepdims=True)
        pos += F / np.maximum(step, 1e-9) * np.minimum(step, temp)
    pos -= pos.mean(axis=0)
    pos *= 0.95 / np.linalg.norm(pos, axis=1).max()
    return [[round(float(x), 4) for x in p] for p in pos]


def gate_loop(html, fn, static_draw=False):
    """Viewport-gate a widget's rAF loop: it only runs while its canvas is
    near/in the viewport (IntersectionObserver, 100px rootMargin) and the
    document is visible. Offscreen = no animation frames at all."""
    needle = f"requestAnimationFrame({fn});"
    assert html.count(needle) >= 2, f"gate target {needle} not found twice"
    html = html.replace(needle, "__gate();")
    setup = (
        "var __vis=false,__raf=null;"
        "function __gate(){if(__vis&&!document.hidden&&__raf===null){"
        f"__raf=requestAnimationFrame(function(t){{__raf=null;{fn}(t);}});}}}}"
        "if(window.IntersectionObserver){new IntersectionObserver(function(es){"
        "__vis=es[0].isIntersecting;__gate();},{rootMargin:'100px'}).observe(canvas);}"
        "else{__vis=true;__gate();}"
        "document.addEventListener('visibilitychange',__gate);"
    )
    if static_draw:  # one static frame so the panel isn't blank before first scroll-in
        setup += f"{fn}(performance.now());"
    idx = html.rfind("})();")
    assert idx > 0
    return html[:idx] + setup + "\n  " + html[idx:]



def main():
    edges_path = sys.argv[1] if len(sys.argv) > 1 else str(SRC / "research-2026-12-30" / "candidate4327.edges")
    label = sys.argv[2] if len(sys.argv) > 2 else "published twin-lift candidate, independently verified by us"
    edges = load_edges(edges_path)
    sc = score(edges)
    print("graph:", edges_path, sc)
    assert sc["edges"] == 693 and sc["deg_good"] == 99, "expected 14-regular 99-graph attempt"

    duo = gate_loop((SRC / "duoprism-widget.html").read_text(), "frame", static_draw=True)
    bvls = gate_loop((SRC / "bvls243-widget.html").read_text(), "frame", static_draw=True)
    w99 = (SRC / "conway99-3d-template.html").read_text()
    a, b = sc["first_broken_link"]
    reps = [
        ("best attempt · 3,125/4,851 pairs obey · red = broken",
         f"{sc['pairs_good']:,}/{sc['pairs_total']:,} pairs obey the rule · red = broken"),
        ("Center dot is the one perfect dot.",
         f"This is the {label} — not a solution."),
        ("var defaults={a:1,b:18,showNon:false,next:'a',playing:true};",
         f"var defaults={{a:{a},b:{b},showNon:false,next:'a',playing:true}};"),
        ("__EDGES__", json.dumps([list(e) for e in edges], separators=(",", ":"))),
        ("__POS__", json.dumps(layout4d(edges), separators=(",", ":"))),
    ]
    for old, new in reps:
        assert old in w99, f"template patch target missing: {old[:60]}"
        w99 = w99.replace(old, new, 1)

    w99 = gate_loop(w99, "tick")
    pct_pairs = 100 * sc["pairs_good"] / sc["pairs_total"]
    pct_caisc = 100 * sc["caisc"] / sc["caisc_total"]

    html = PAGE.format(
        build=BUILD, duo=duo, bvls=bvls, w99=w99,
        pairs_good=f"{sc['pairs_good']:,}", pairs_total=f"{sc['pairs_total']:,}",
        pct_pairs=f"{pct_pairs:.1f}", caisc=f"{sc['caisc']:,}",
        caisc_total=f"{sc['caisc_total']:,}", pct_caisc=f"{pct_caisc:.2f}",
        lam_good=sc["lam_good"], mu_good=f"{sc['mu_good']:,}",
        broken_links=sc["broken_links"],
        broken_pairs=f"{sc['pairs_total'] - sc['pairs_good']:,}", label=label,
    )
    assert "sunflower" not in html.lower() and "phyllotaxis" not in html.lower()
    assert "cylinder" not in html.lower() and "cyl99" not in html
    (HERE / "index.html").write_text(html)
    print(f"wrote index.html ({len(html)} bytes), build {BUILD}")


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Conway's 99-Graph — 99 dots, one rule, nobody knows</title>
<meta name="description" content="99 dots, one rule. Nobody knows if it's possible. Interactive visualizations of Conway's 99-graph problem: the 9-dot and 243-dot versions that exist, and the best attempts at 99 with the breakage in red.">
<!-- conway99-site build {build} -->
<style>
:root{{
  --hatch-widget-bg:#07090f; --hatch-widget-surface:#0d1119;
  --hatch-widget-surface-muted:#111827; --hatch-widget-text:#e6edf3;
  --hatch-widget-muted:#93a4b8; --hatch-widget-border:#243044;
  --hatch-widget-accent:#2dd4bf; --hatch-widget-on-accent:#04211c;
  --hatch-widget-focus:#2dd4bf; --hatch-widget-shadow:rgba(0,0,0,.5);
  --teal:#2dd4bf; --purple:#a78bfa; --red:#f85050; --gold:#facc15;
}}
*{{box-sizing:border-box}}
body{{margin:0;background:#07090f;color:#e6edf3;
  font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}}
main{{max-width:760px;margin:0 auto;padding:24px 16px 64px}}
h1{{font-size:clamp(2rem,7vw,3.4rem);line-height:1.08;margin:40px 0 12px;letter-spacing:-.01em}}
h1 .grad{{background:linear-gradient(90deg,var(--teal),var(--purple));
  -webkit-background-clip:text;background-clip:text;color:transparent}}
h2{{font-size:1.5rem;margin:56px 0 10px;line-height:1.25}}
p{{margin:10px 0;color:#c9d6e3}}
.lede{{font-size:1.2rem;color:#e6edf3}}
.rule{{border:1px solid #243044;border-left:4px solid var(--teal);border-radius:12px;
  padding:16px 18px;background:#0d1119;margin:22px 0}}
.rule b{{color:#fff}}
.sizes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:10px;margin:18px 0}}
.size{{border:1px solid #243044;border-radius:12px;padding:14px;background:#0d1119;text-align:center}}
.size .n{{font-size:1.7rem;font-weight:800}}
.size .st{{font-size:.85rem;color:#93a4b8}}
.size.yes .n{{color:var(--teal)}} .size.no .n{{color:var(--gold)}}
.caption{{color:#93a4b8;font-size:.95rem;margin-top:8px}}
.bar-row{{margin:14px 0}}
.bar-label{{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;font-size:.95rem}}
.bar{{height:14px;border-radius:999px;background:#1b2436;overflow:hidden;margin-top:5px}}
.bar>i{{display:block;height:100%;border-radius:999px;
  background:linear-gradient(90deg,var(--purple),var(--teal))}}
.bar.ours>i{{background:linear-gradient(90deg,#7c6a2d,var(--gold))}}
small,.fine{{color:#93a4b8;font-size:.9rem}}
a{{color:var(--teal)}}
footer{{margin-top:72px;border-top:1px solid #243044;padding-top:18px;color:#93a4b8;font-size:.92rem}}
.kicker{{text-transform:uppercase;letter-spacing:.14em;font-size:.78rem;color:var(--teal);font-weight:700}}
</style>
</head>
<body>
<main>
  <div class="kicker">Conway's 99-graph problem</div>
  <h1>99 dots. One rule.<br><span class="grad">Nobody knows if it's possible.</span></h1>
  <p class="lede">In 2014, mathematician John Conway offered <b>$1,000</b> to anyone who could
  build this network — or prove it can't exist. The prize is still unclaimed.</p>

  <div class="rule">
    <b>The rule:</b> 99 dots, each linked to exactly 14 others.
    Any two <b>linked</b> dots share exactly <b>1</b> common neighbor — one triangle.
    Any two <b>unlinked</b> dots share exactly <b>2</b> — one quadrilateral.
    Every pair. No exceptions.
  </div>

  <p>That's it. That's the whole problem. Smaller and bigger versions of the same pattern
  are known to exist — but 99 sits in the gap, unsolved for over a decade.</p>

  <h2>Only five sizes can ever work</h2>
  <p>The math only allows five dot-counts for this pattern. Two are built. Three are open,
  and 99 is the smallest mystery.</p>
  <div class="sizes">
    <div class="size yes"><div class="n">9</div><div class="st">exists ✓</div></div>
    <div class="size no"><div class="n">99</div><div class="st">unknown — Conway's prize</div></div>
    <div class="size yes"><div class="n">243</div><div class="st">exists ✓</div></div>
    <div class="size no"><div class="n">6,273</div><div class="st">unknown</div></div>
    <div class="size no"><div class="n">494,019</div><div class="st">unknown</div></div>
  </div>

  <h2>The baby version: 9 dots</h2>
  <p>This one works. It's secretly a 4D shape — a triangle times a triangle — and its wiring
  wraps around like a donut (a torus, not a Klein bottle: the wraparound has no flip).
  Drag it, turn it in 4D, and watch its 3D shadow morph.</p>
  {duo}
  <p class="caption">9 dots, each linked to 4 others. Every linked pair shares exactly 1 neighbor;
  every unlinked pair shares exactly 2. The pattern, perfect — at baby size.</p>

  <h2>The big one that exists: 243 dots</h2>
  <p>Strangely, a <i>bigger</i> version was solved while 99 wasn't. Here every dot touches
  22 others, and the rule holds for all 29,403 pairs. Drag to rotate; tap any two dots
  to see their triangle or quadrilateral light up.</p>
  {bvls}
  <p class="caption">The 243-dot graph (Berlekamp–van Lint–Seidel), verified exactly:
  243 dots, 2,673 edges, zero broken pairs.</p>

  <h2>The 99: best attempt, breakage in red</h2>
  <p>Nobody has a perfect 99, so here's an honest near-miss you can spin: the
  {label}. Credit where it's due: this construction is <b>not ours</b> — it was
  published the same day this page went up (Dec 30, 2026) in a public note at
  kuber.studio, with the full graph matrix attached. Our part was checking it:
  we rebuilt the base construction ourselves and re-scored the published graph
  independently, pair by pair, before putting it on this page.
  The construction is a cheat code called a <b>twin lift</b>: take a known
  perfect pattern with 50 dots (the Hoffman–Singleton graph), keep one dot single,
  and double every other dot into a pair of twins. 2×50−1 = 99 dots, each linked
  to exactly 14 others, automatically. That base lift alone scores 4,313/4,950;
  a round of degree-preserving edits on top of it reaches the graph shown here.</p>
  <p>It obeys the rule for <b>{pairs_good} of {pairs_total} pairs ({pct_pairs}%)</b> —
  {caisc}/{caisc_total} ({pct_caisc}%) on the full scorecard. It looks <i>redder</i>
  than earlier attempts despite scoring higher, and that's the honest picture: the
  quadrilateral rule is nearly perfect ({mu_good}/4,158 unlinked pairs correct), while
  the triangle rule is where it bleeds (only {lam_good}/693 linked pairs have their
  single shared neighbor). Counted plainly, the damage is <b>{broken_pairs} broken
  pairs out of {pairs_total}</b> — and {broken_links} of those are broken <i>links</i>,
  which are the ones drawn red below (the rest are unlinked pairs with the wrong
  number of shared neighbors; toggle "Red non-links" to see them).
  It's also a proven <b>2-switch local optimum</b>: we checked every possible
  pair-swap of links, and no single swap improves the score — beating it needs
  a bigger, coordinated change. Use the 4D slider to tumble it; tap any two
  dots to test them.</p>
  {w99}
  <p class="caption">Dot color = how many broken pairs that dot is in (teal clean → red messy).
  A perfect graph would be all teal with zero red. We're not there. Nobody is.</p>

  <h2>How close is humanity?</h2>
  <p>Partial credit is scored out of 4,950 checks (every pair, plus each dot's link count).
  Here's the honest leaderboard — note that even the best is a near-miss, not a solution:</p>
  <div class="bar-row">
    <div class="bar-label"><span>Twin-lift candidate shown above (kuber.studio), independently verified by us</span><b>{caisc}/{caisc_total} · {pct_caisc}%</b></div>
    <div class="bar"><i style="width:{pct_caisc}%"></i></div>
  </div>
  <div class="bar-row">
    <div class="bar-label"><span>Base twin lift before edits (kuber.studio construction; rebuilt + verified by us)</span><b>4,313/4,950 · 87.13%</b></div>
    <div class="bar"><i style="width:87.13%"></i></div>
  </div>
  <div class="bar-row">
    <div class="bar-label"><span>Earlier public best (Thakkar &amp; Severini, 2026)</span><b>3,795/4,950 · 76.67%</b></div>
    <div class="bar"><i style="width:76.67%"></i></div>
  </div>
  <div class="bar-row">
    <div class="bar-label"><span>Published seed graph (Bouchet)</span><b>3,729/4,950 · 75.33%</b></div>
    <div class="bar"><i style="width:75.33%"></i></div>
  </div>
  <div class="bar-row">
    <div class="bar-label"><span>Our own from-scratch search</span><b>3,224/4,950 · 65.13%</b></div>
    <div class="bar ours"><i style="width:65.13%"></i></div>
  </div>
  <p class="fine">The twin-lift graph above, counted pair-by-pair: {lam_good}/693 linked pairs have their
  single shared neighbor, and {mu_good}/4,158 unlinked pairs have their two.
  The 4,327 graph comes from a same-day (Dec 30, 2026) note with a public matrix;
  we verified it independently (every degree, every pair) before treating it as the frontier.
  Scores use two denominators in the wild — pairs only (4,851) or pairs plus link counts
  (4,950) — so we show both rather than cherry-pick.</p>

  <h2>Symmetry is scaffolding, not the destination</h2>
  <p>The highest-scoring attempts are built with heavy symmetry — force the graph to repeat
  under a rotation, and the search gets much easier. But here's the twist: a <i>perfect</i>
  99-graph provably <b>cannot</b> have that kind of symmetry (order-7 and order-11 rotations
  were ruled out by Behbahani &amp; Lam in 2011). Only much weaker symmetry — a flip, or a
  fixed-point-free 3-cycle — remains possible.</p>
  <p>So symmetry is how you climb, then you have to break it to finish. The last stretch
  of this problem is, by proof, lopsided.</p>

  <h2>What <i>is</i> forced</h2>
  <p>Pick any dot in a perfect 99. Its 14 neighbors must pair up into 7 linked pairs —
  the rule leaves no choice. The other 84 dots are then forced too: each one links to
  exactly 2 of those 14, and every possible pairing gets exactly one dot.
  All the freedom — and all the difficulty — lives in how those outer 84 dots link
  <i>to each other</i>. That's the 504-edge puzzle nobody has cracked.</p>

  <h2>Why care?</h2>
  <p>It's a one-sentence problem that has resisted everyone, including Conway himself.
  Either there's a beautiful hidden structure with 99 dots, or a proof that the pattern
  breaks exactly there. Both answers would be worth knowing. We're searching, and this
  page will update as the red drains out of that ball.</p>

  <footer>
    Built by Joshua Garrett Watts (Holowatts) + Muse. Build {build}.
    Sources: <a href="https://en.wikipedia.org/wiki/Conway%27s_99-graph_problem">Wikipedia — Conway's 99-graph problem</a> ·
    <a href="https://arxiv.org/abs/2608.11211">Thakkar &amp; Severini, arXiv:2608.11211</a> ·
    <a href="https://kuber.studio/math/finite/dec-conway-scores/">twin-lift note (kuber.studio)</a> ·
    <a href="https://en.wikipedia.org/wiki/Hoffman%E2%80%93Singleton_graph">Hoffman–Singleton graph</a> ·
    <a href="https://en.wikipedia.org/wiki/Berlekamp%E2%80%93Van_Lint%E2%80%93Seidel_graph">the 243-dot graph</a>.
    Nothing on this page claims the problem is solved — because it isn't.
  </footer>
</main>
</body>
</html>
"""

if __name__ == "__main__":
    main()

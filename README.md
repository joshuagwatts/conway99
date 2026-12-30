# Conway's 99-Graph — public page

Live: https://joshuagwatts.github.io/conway99/

Plain-language page about Conway's 99-graph problem with five interactive
visualizations: the 9-dot duoprism, the solved 243-dot graph, the twin-lift
99-dot near-miss in 3D (4D turn slider, broken links in red), the Bouchet
seed as a twisted cylinder (9 rings of 11), and the 99 as smooth metaball
geometry (SDF raymarch). Build 2.

## Rebuild / re-skin with a better graph

```sh
python3 build.py [path/to/graph.edges] [label]
# default: ../conway99/twinlift4313.edges
#          "twin-lift graph, constructed and verified by us"
```

`build.py` recomputes every score on the page from the edges file (pairs
/4,851 and CAISc /4,950, lambda/mu split, broken-link count), recomputes the
4D force layout, and regenerates `index.html`. Bump `BUILD` in build.py each
deploy and verify the live page contains `conway99-site build N`.

Widget fragments are read read-only from `../conway99/`:
`duoprism-widget.html`, `bvls243-widget.html`, `conway99-3d-template.html`,
`conway99-cylinder-widget.html` (ids renamed c993d->cyl99 at build),
`conway99-smoothgeo-widget.html`. No sunflower/phyllotaxis (Joshua's call).

## Deploy

GitHub Pages repo `joshuagwatts/conway99`, branch `main`, root.
Push `index.html` + `README.md` with the legacy-github `gh_push.py` helper,
then verify via the Pages builds API and `curl` the live URL for the build
stamp before handing out the link.

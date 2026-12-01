# Explorer website (precomputed results)

An interactive website to browse simulations that were **computed in advance**; it does not simulate anything.
It is published with GitHub Pages from the `gh-pages` branch:
https://blog.giugliano.info/human-PV-long-dendrites/

* `build_data.py` runs, once, the single-synapse protocol of the study for every condition (short and long
  dendrite; passive, or with dendritic Ca<sub>LVA</sub> for each profile, density and activation range) and every
  synapse position, recording the membrane potential of every compartment every 0.5 ms. It writes
  `site/data/` (about 45 MB, not committed to `main`) and checks the somatic EPSPs against `results/`.
* `site/` is the website: `index.html`, `app.js` (the four tabs), `cell3d.js` (3D cell, three.js), `plot.js`
  (plots), `style.css`. It needs no build step.

To rebuild and publish (from the repository root, after `nrnivmodl mod`):

```bash
python explorer/build_data.py
cd explorer/site && python -m http.server 8000      # preview at http://localhost:8000
```

then copy the contents of `explorer/site/` (with `data/`) to the root of the `gh-pages` branch.

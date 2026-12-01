"""Precompute the data of the explorer website (explorer/site/data/).

The explorer does not simulate: it replays NEURON simulations computed here, once. Each simulation is the
single-synapse protocol of the study (protocols.run_site, unchanged), with in addition the membrane potential of
every compartment of the cell recorded every 0.5 ms, so that the website can show the voltage anywhere on the cell
(virtual electrodes) and as a colour map over the morphology (virtual voltage-sensitive dye).

Run from the repository root (after `nrnivmodl mod`):   python explorer/build_data.py
Output: explorer/site/data/{manifest.json, geometry_<morph>.json, sims/<condition>_<site>.bin}
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from neuron import h  # noqa: E402

from pvdend import calcium, studies  # noqa: E402
from pvdend.morphology import path_location  # noqa: E402
from pvdend.protocols import Result, get_cell, run_site, site_distances  # noqa: E402
from pvdend._paths import RESULTS_DIR  # noqa: E402

OUT = ROOT / "explorer" / "site" / "data"
FRAME_MS = 0.5                 # whole-cell movie: one frame every 0.5 ms ...
WIN = (-5.0, 100.0)            # ... from 5 ms before to 100 ms after the synaptic input
HIRES_MS = 0.05                # soma / synapse / tip traces
MU, VMAX = 255.0, 130.0        # mu-law coding of ΔV (mV) on 8 bits: fine near rest, coarse for large events


def mulaw(dv):
    """ΔV (mV) -> uint8, mu-law over ±VMAX (resolution ~0.02 mV near 0, ~2 mV at 100 mV)."""
    x = np.clip(dv / VMAX, -1, 1)
    y = np.sign(x) * np.log1p(MU * np.abs(x)) / np.log1p(MU)
    return np.round((y + 1) * 127.5).astype(np.uint8)


def segments(cell):
    """Global order of the compartments: every section of cell.all, every segment in it."""
    out = []
    for sec in cell.all:
        for i in range(sec.nseg):
            out.append((sec, (i + 0.5) / sec.nseg))
    return out


def geometry(cell):
    """3D points of every section, with the index of the first segment of each section in the global order."""
    soma = np.array([[cell.soma[0].x3d(i), cell.soma[0].y3d(i), cell.soma[0].z3d(i)] for i in range(cell.soma[0].n3d())]).mean(0)
    target = set(cell.target_path)
    secs, offset = [], 0
    h.distance(0, cell.soma[0](0.5))
    for sec in cell.all:
        n = sec.n3d()
        pts = [[round(sec.x3d(i) - soma[0], 2), round(sec.y3d(i) - soma[1], 2), round(sec.z3d(i) - soma[2], 2),
                round(sec.diam3d(i), 3)] for i in range(n)]
        arc = [round(sec.arc3d(i) / sec.L, 4) if sec.L else 0 for i in range(n)]
        name = sec.name().split(".")[-1]
        secs.append(dict(name=name, kind="soma" if "soma" in name else "axon" if "axon" in name else "dend",
                         target=sec in target, nseg=sec.nseg, seg0=offset, pts=pts, arc=arc,
                         dist=[round(cell.distance(sec((i + 0.5) / sec.nseg)), 1) for i in range(sec.nseg)]))
        offset += sec.nseg
    return dict(sections=secs, nseg=offset, tip_um=round(cell.tip_distance, 1))


def conditions(S):
    """Every condition of the study: short cell (passive), long cell passive and with each Ca_LVA variant."""
    base = studies.base_config(S)
    F = S["factors"]
    out = [("short", "none", 0.0, 0.0), ("long", "none", 0.0, 0.0)]
    for shift in F["ca_act_shift_mV"]:
        for g in F["g_ca_mS_cm2"]:
            for prof in F["profiles"]:
                out.append(("long", prof, g, shift))
    cfgs = []
    for morph, prof, g, shift in out:
        c = studies._cfg(base, S["single"]["overrides"], "single", prof, shift, g or 1.0, 1.0)
        key = f"{morph}_{prof}" + ("" if prof == "none" else f"_g{g:g}_s{shift:g}")
        cfgs.append(dict(key=key, morph=morph, profile=prof, g=g, shift=shift, cfg=c))
    return cfgs


def main():
    S = studies.spec()
    (OUT / "sims").mkdir(parents=True, exist_ok=True)
    manifest = dict(frame_ms=FRAME_MS, window_ms=WIN, hires_ms=HIRES_MS, mu=MU, vmax=VMAX, conditions=[],
                    note="Precomputed NEURON simulations (single synaptic input, 5 nS). Not a simulator.")
    check = []
    for morph in ("short", "long"):
        cell = get_cell(morph, studies.base_config(S))
        (OUT / f"geometry_{morph}.json").write_text(json.dumps(geometry(cell), separators=(",", ":")))
    for C in conditions(S):
        cfg, morph = C["cfg"], C["morph"]
        cell = get_cell(morph, cfg)
        gbar = calcium.configure(cell, cfg)
        segs = segments(cell)
        sites = [float(d) for d in site_distances(cfg, cell.tip_distance)]
        rows = []
        for d in sites:
            vecs = [h.Vector().record(sec(x)._ref_v, FRAME_MS) for sec, x in segs]
            tr = run_site(cell, cfg, d)
            v = np.array([np.array(vv) for vv in vecs])          # (nseg, frames from t = 0)
            i0, i1 = int(round((cfg.onset_ms + WIN[0]) / FRAME_MS)), int(round((cfg.onset_ms + WIN[1]) / FRAME_MS)) + 1
            v = v[:, i0:i1]
            dv = v - v[:, :1]                                     # relative to each compartment's resting value
            t = tr["t"]
            grid = np.arange(cfg.onset_ms + WIN[0], cfg.onset_ms + WIN[1] + 1e-9, HIRES_MS)
            hi = np.array([np.interp(grid, t, tr[k]) for k in ("v_soma", "v_syn", "v_tip")], dtype=np.float32)
            with open(OUT / "sims" / f"{C['key']}_{int(d)}.bin", "wb") as f:
                f.write(hi.tobytes())
                f.write(mulaw(dv.T).tobytes())                    # frames x nseg, row-major
            sec, x, _ = path_location(cell, cell.target_path, d)
            k = min(int(x * sec.nseg), sec.nseg - 1)               # the compartment that contains the synapse
            syn_index = next(i for i, (s, xx) in enumerate(segs) if s == sec and abs(xx - (k + 0.5) / sec.nseg) < 1e-9)
            rest = float(hi[0, 0])
            rows.append(dict(site=d, syn_seg=syn_index, rest=round(rest, 3),
                             peak_soma=round(float(hi[0].max() - hi[0, 0]), 4),
                             peak_syn=round(float(hi[1].max() - hi[1, 0]), 4),
                             peak_tip=round(float(hi[2].max() - hi[2, 0]), 4)))
        calcium.configure(cell, studies.base_config(S))           # leave the cell passive for the next condition
        target_idx = [i for i, (s, _) in enumerate(segs) if s in set(cell.target_path)]
        manifest["conditions"].append(dict(key=C["key"], morph=morph, profile=C["profile"], g=C["g"], shift=C["shift"],
                                           sites=rows, gbar_target=[round(float(x) * 1e3, 4) for x in gbar],
                                           target_segs=target_idx))
        # check against the stored results of the study (same protocol, same code)
        ref = Result.load(RESULTS_DIR / cfg.name).summary.query("morphology == @morph").set_index("site_um")
        for r in rows:
            if r["site"] in ref.index:
                check.append(abs(r["peak_soma"] - ref.loc[r["site"], "peak_soma_mV"]))
        print(f"{C['key']:32s} {len(rows)} sites")
    (OUT / "manifest.json").write_text(json.dumps(manifest, separators=(",", ":")))
    print(f"largest difference from the stored results (somatic EPSP): {max(check):.2g} mV")


if __name__ == "__main__":
    main()

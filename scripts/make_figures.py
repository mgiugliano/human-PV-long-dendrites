"""Make the six figures of the paper (Figs 1-3, Supplementary Figs S1-S3) as PDF and PNG in figures/.

Simulation results are read from results/ when present (the repository ships them), otherwise the
simulations are run and cached there. Run from the repository root after compiling the channels:

    nrnivmodl mod
    python scripts/make_figures.py            # use the cached results (about a minute)
    python scripts/make_figures.py --only 2   # a single figure: 1, 2, 3, S1, S2 or S3
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib
if __name__ == "__main__":  # command line: no display needed (notebooks keep their own backend)
    matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from pvdend import mechanism, plotting, studies  # noqa: E402
from pvdend._paths import FIGURES_DIR  # noqa: E402
from pvdend.protocols import get_cell  # noqa: E402

FILES = {"1": "Fig1_model_electrotonic", "2": "Fig2_factorial_mechanism", "3": "Fig3_noise",
         "S1": "FigS1_morphology", "S2": "FigS2_conditions", "S3": "FigS3_steady_current"}


class Data:
    """Loads (or computes) each ingredient only when a figure needs it."""

    def __init__(self, progress=None):
        self.S = studies.spec()
        self.cfg = studies.base_config(self.S)
        M = self.S["mechanism"]
        self.mech_cfg = self.cfg.replace(name="mechanism", ca_profile=M["profile"], g_ca_mS_cm2=M["g_ca_mS_cm2"],
                                         ca_act_shift_mV=M["ca_act_shift_mV"])
        self.progress = progress
        self._c = {}

    def _get(self, key, fn):
        if key not in self._c:
            self._c[key] = fn()
        return self._c[key]

    cells = property(lambda s: s._get("cells", lambda: {m: get_cell(m, s.cfg) for m in ("short", "long")}))
    imp = property(lambda s: s._get("imp", lambda: {m: mechanism.impedance_profile(m, s.cfg) for m in ("short", "long")}))
    single = property(lambda s: s._get("single", lambda: studies.grid("single", s.S, s.progress)))
    bias = property(lambda s: s._get("bias", lambda: studies.bias_grid(s.S, s.progress)))
    D = property(lambda s: s._get("D", lambda: mechanism.collect(s.mech_cfg)))
    noise = property(lambda s: s._get("noise", lambda: studies.noise_study(s.S, s.progress)[0]))

    @property
    def passive_and_ca(self):
        m = self.mech_cfg
        return self.single[(0.0, 1.0, 1.0)]["none"], self.single[(m.ca_act_shift_mV, m.g_ca_mS_cm2, 1.0)][m.ca_profile]


def figure(which: str, d: Data):
    """Return the matplotlib Figure for '1', '2', '3', 'S1', 'S2' or 'S3'."""
    if which == "1":
        return plotting.main_figure1(d.cells, d.imp, *d.passive_and_ca)
    if which == "2":
        return plotting.main_figure2(d.single, d.D)
    if which == "3":
        N = d.S["noise"]
        sp = d.noise
        return plotting.main_figure3(studies.evoked_spikes(sp, N), studies.contrast_example(sp, d.S),
                                     studies.cumulative_extra(sp, N), N, studies.EXAMPLE_PAIR, N["example_site_um"])
    if which == "S1":
        return plotting.supp_morphology_figure(d.cells)
    if which == "S2":
        return plotting.supp_conditions_figure(d.single)
    if which == "S3":
        return plotting.supp_steady_current_figure(d.bias)
    raise ValueError(which)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", choices=list(FILES), help="make one figure only")
    args = ap.parse_args()
    d = Data(progress=lambda name: print("  ", name))
    for which in ([args.only] if args.only else FILES):
        fig = figure(which, d)
        for p in plotting.save_figure(fig, FILES[which], folder=FIGURES_DIR, formats=("pdf", "png")):
            print(p)
        plt.close(fig)


if __name__ == "__main__":
    main()

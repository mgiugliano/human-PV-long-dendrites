"""Generate notebooks/paper_figures.ipynb (to run on your computer, inside the cloned repository) and
notebooks/paper_figures_colab.ipynb (the same notebook for Google Colab: it first installs NEURON and downloads the
repository). Only the setup cells differ.

Every NEURON simulation behind the figures is written out in the notebook itself: the channels, the synapse, the
current clamps, the recordings, the initialisation, the integration and the loops over synapse positions and
conditions. The package src/pvdend is used only to read the reconstruction into NEURON, to measure the traces and
to draw the figures. The stored results in results/ are read only in the last section, for the comparison.
Run:  python scripts/build_notebook.py
"""
import copy
from pathlib import Path

import nbformat as nbf

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
ROOT = Path(__file__).resolve().parents[1]
GH = "https://github.com/mgiugliano/human-PV-long-dendrites/blob/main/"
NRN = "https://www.neuronsimulator.org/en/latest/progref/"


def src(path, name):
    """Link to the line where `name` is defined in `path` (computed when the notebook is generated)."""
    for i, line in enumerate((ROOT / path).read_text().splitlines(), 1):
        if line.startswith((f"def {name}(", f"class {name}")):
            return f"[`{path.split('/')[-1]}`, line {i}]({GH}{path}#L{i})"
    raise KeyError(name)

def intro(where):
    return md(f"""# Long dendrites and dendritic Ca<sub>LVA</sub> in a human PV+ interneuron model

This notebook **builds the model and runs every simulation** behind the figures of the paper
(Figs 1–3 and Supplementary Figs S1–S3), and then checks the results against those of the paper.

**All the NEURON code is in the notebook.** Every cell that simulates shows the calls to the simulator: channel
insertion (`sec.insert`, `seg.<mechanism>.gbar`), the synapse (`h.Exp2Syn`, `h.NetStim`, `h.NetCon`), current
clamps (`h.IClamp`, `Vector.play`), recordings (`Vector.record`), the initialisation (`h.finitialize`,
`h.fadvance`), the integration (`h.continuerun`), the impedance (`h.Impedance`), and the loops over synapse
positions and conditions. The package in `src/pvdend/` is used only for three things that are not simulations:
reading the reconstructed morphology into NEURON (`get_cell`, with NEURON's `Import3d`), measuring the traces
(`measure`: peaks, rise times...) and drawing the figures (`plotting`).

* **The model.** The human layer 2/3 PV+ interneuron model of Yao *et al.* (2022, *Cell Reports* 38:110232; code
  doi:10.5281/zenodo.5771000), translated to Python for NEURON without changing any parameter, in two versions that
  differ in one basal dendrite only: the original one, ending 100.8 µm from the soma (*short*), and the same dendrite
  grown to 400 µm (*long*).
* **Run time.** With `QUICK = True` (default) every simulation is exactly as in the paper except the noisy-current
  study of Fig. 3, which uses 4 instead of 15 noise realisations per synapse position (80 instead of 300 inputs):
  Figs 1, 2 and S1–S3 come out identical to the paper and Fig. 3 slightly noisier. The whole notebook takes about
  20 minutes on a recent laptop and one to two hours on Colab's free tier. With `QUICK = False` it reproduces
  Fig. 3 exactly as well, in several more hours.
* **Try it.** Comments marked `TRY` in the code point to parameters that you can change, to see their effect on
  the simulations and on the figures. After a change, the comparison of Section 7 shows differences from the paper,
  as expected.
* **Nothing is precomputed.** Every result is simulated here. The stored results of the paper (`results/`) are
  read only in the last section, for the comparison.

{where}""")


LOCAL_SETUP = [
md("""## 0. Setup

This notebook runs inside the folder of the repository, after the installation steps of the README (`uv sync`,
then `uv run jupyter notebook notebooks/paper_figures.ipynb`). The first cell checks that Jupyter is using the
Python where NEURON is installed; the second compiles the ion channels of the model for that NEURON."""),
code(r'''# Step 1: check that this notebook runs on the Python where NEURON is installed
import os, sys
from pathlib import Path
print("Python", sys.version.split()[0], "-", sys.executable)
try:
    import neuron
except ImportError:
    raise ImportError("NEURON is not installed for this Python. Follow the README: in the repository folder run "
                      "'uv sync', then start Jupyter with 'uv run jupyter notebook notebooks/paper_figures.ipynb'.") from None
print("NEURON", neuron.__version__)
ROOT = Path.cwd().resolve().parent if Path.cwd().name == "notebooks" else Path.cwd().resolve()
assert (ROOT / "mod").is_dir() and (ROOT / "src" / "pvdend").is_dir(), f"{ROOT} is not the repository folder"
%cd {ROOT}'''),
code(r'''# Step 2: compile the ion channels of the model (mod/*.mod, NMODL) into a library that NEURON loads
# (with the nrnivmodl of this Python's NEURON, not another NEURON that may be installed on the computer)
import shutil
local = Path(sys.executable).parent / "nrnivmodl"
NRNIVMODL = str(local) if local.exists() else shutil.which("nrnivmodl")
!{NRNIVMODL} mod > nrnivmodl.log 2>&1 || (tail -40 nrnivmodl.log; false)
assert list(ROOT.glob("*/libnrnmech*")) + list(ROOT.glob("*/.libs/libnrnmech*")), "compilation failed: see nrnivmodl.log"
print("ion channels compiled with", NRNIVMODL)'''),
]

COLAB_SETUP = [
md("""## 0. Setup: install NEURON, download the model, compile the ion channels

Needed every time a new Colab session starts."""),
code(r'''# Step 1: install the NEURON simulator (https://nrn.readthedocs.io) from PyPI
%pip install -q neuron
import neuron
print("NEURON", neuron.__version__)'''),
code(r'''# Step 2: download this repository (morphologies, ion channels, code) and move into it
import os, sys
from pathlib import Path
ROOT = Path("/content/human-PV-long-dendrites")
if not ROOT.exists():
    !git clone --depth 1 https://github.com/mgiugliano/human-PV-long-dendrites {ROOT}
%cd {ROOT}'''),
code(r'''# Step 3: compile the ion channels of the model (mod/*.mod, NMODL) into a library that NEURON loads
!nrnivmodl mod > nrnivmodl.log 2>&1 || (tail -40 nrnivmodl.log; false)
assert list(ROOT.glob("*/.libs/libnrnmech*")) + list(ROOT.glob("*/libnrnmech*")), "compilation failed: see nrnivmodl.log"
print("ion channels compiled")'''),
]

cells = [
code(r'''QUICK = True   # True: fewer noise trials in Fig. 3 only. False: Fig. 3 exactly as in the paper too (several hours more)

# --- Guard: no stored result is read before Section 7 ---------------------------------------------------------------
# Python reports every file opened for reading (sys.addaudithook). Until Section 7, opening a file of stored results
# (results/, results_quick/, results_full/) stops the notebook with an error, and every other data file read from
# this folder is listed at the end of Section 6, so that you can see everything that comes from disk.
STORED = tuple(str(ROOT / d) + os.sep for d in ("results", "results_quick", "results_full"))
SKIP = (str(ROOT / ".venv") + os.sep, str(ROOT / "src") + os.sep)      # Python code, not data
GUARD = {"locked": True, "read": set()}
def _guard(event, args):
    if event != "open" or not GUARD["locked"] or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    mode, flags = args[1], args[2]
    if (mode and any(c in mode for c in "wax+")) or (mode is None and flags & (os.O_WRONLY | os.O_RDWR)):
        return                                                         # writing (figures) is allowed
    path = os.path.abspath(os.fsdecode(args[0]))
    if path.startswith(STORED):
        raise PermissionError(f"stored results must not be read before Section 7: {path}")
    if path.startswith(str(ROOT)) and not path.startswith(SKIP) and not path.endswith((".py", ".pyc")):
        GUARD["read"].add(os.path.relpath(path, ROOT))
sys.addaudithook(_guard)

# --- Where the package finds the model files, and where the figures are saved ------------------------------------------
os.environ["PVDEND_ROOT"] = str(ROOT)
os.environ["PVDEND_FIGURES"] = str(ROOT / ("figures_quick" if QUICK else "figures_full"))
os.environ["PVDEND_RESULTS"] = str(ROOT / ("results_quick" if QUICK else "results_full"))  # nothing is read from here
sys.path.insert(0, str(ROOT / "src"))

# --- Libraries: NumPy (arrays), pandas (tables), Matplotlib (figures) and NEURON (`h` is the simulator) ---------------
%matplotlib inline
import copy, itertools, json, time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display
from neuron import h

from pvdend import plotting, studies, mechanism           # figures, study definition, analysis of the traces
from pvdend.protocols import get_cell, measure, Result     # morphology reader, trace measures, result container
from pvdend.morphology import path_location

# --- Parameters -------------------------------------------------------------------------------------------------------
S = copy.deepcopy(studies.spec())          # the conditions of every study (configs/studies.json)
N = S["noise"]                             # the parameters of the noisy-current study (Section 6)
if QUICK:
    N["n_blocks"] = 4                      # 4 noise realisations (blocks) instead of 15
cfg = studies.base_config(S)               # the parameters shared by every simulation (configs/default.json)
# TRY: any parameter of cfg can be changed here, for every simulation below. For example:
#   cfg = cfg.replace(syn_weight_uS=0.010)   # peak synaptic conductance: 10 nS instead of 5 nS
#   cfg = cfg.replace(syn_tau2_ms=6.0)       # slower decay of the synaptic conductance (ms)
#   cfg = cfg.replace(celsius=37.0)          # temperature (°C)
#   cfg = cfg.replace(site_step_um=20.0)     # a synapse every 20 µm instead of every 10 µm (faster)
print(cfg.to_json())                       # all of them, with their units in the names (µm, ms, mV, µS, mS/cm²)
plotting.set_style()                       # fonts and line widths of the figures
FILES = {"1": "Fig1_model_electrotonic", "2": "Fig2_factorial_mechanism", "3": "Fig3_noise",
         "S1": "FigS1_morphology", "S2": "FigS2_conditions", "S3": "FigS3_steady_current"}
def show(fig, which):
    """Display a figure and save it (PDF, PNG) in figures_quick/ or figures_full/."""
    plotting.save_figure(fig, FILES[which], formats=("pdf", "png")); plt.show()
T0 = time.time()'''),

md(r"""## 1. The model and the two morphologies (Supplementary Fig. S1)

Each compartment obeys the cable equation

$$c_m \frac{\partial V}{\partial t} = \frac{d}{4R_a}\frac{\partial^2 V}{\partial x^2} - g_{\mathrm{pas}}(V-E_{\mathrm{pas}}) - I_h - \sum I_{\mathrm{active}} - I_{\mathrm{syn}} - I_{\mathrm{inj}}.$$

`get_cell` builds a cell in NEURON. Its code is not in this notebook: it is the class `PVCell` in
""" + src("src/pvdend/cell.py", "PVCell") + r""" of the package. It reads the reconstruction (`morphologies/*.swc`) into NEURON sections with NEURON's `Import3d`, sets the
number of segments (one every 40 µm as in the original model, one every 2 µm or less on the target dendrite) and
replaces the axon by the two 30 µm cylinders of the original model. The *target dendrite* is the basal path whose
tip lies closest to 100 µm from the soma (dend[27] → dend[29] → dend[30], 100.8 µm); in the long cell it is
extended to 400 µm by an unbranched section of constant diameter (0.43 µm).

The membrane properties are then set in the next cell, with the values of the original model
(`biophys_HL23PV.hoc`): passive membrane and $I_h$ everywhere, the active Na⁺, K⁺ and Ca²⁺ channels in the soma and
the axon only. The dendrites are passive."""),
code(r'''# Build the two cells in NEURON (src/pvdend/cell.py): 'short' is the original reconstruction, 'long' has the target
# dendrite grown to 400 µm. The membrane properties that get_cell inserts are set again below, explicitly.
cells = {m: get_cell(m, cfg) for m in ("short", "long")}

# Membrane properties of the original model (biophys_HL23PV.hoc of Yao et al. 2022), in every section:
# Ra, axial resistivity (Ω·cm); cm, membrane capacitance (µF/cm²); e_pas, leak reversal potential (mV);
# g_pas, leak conductance (S/cm²); gbar_Ih, density of the I_h channel (S/cm²).
# TRY: a smaller g_pas or Ra makes the dendrites electrotonically more compact (less attenuation to the soma).
ALL = dict(Ra=100, cm=2, e_pas=-83.92924122901199, g_pas=0.00011830111773572024, gbar_Ih=2.7671764064314368e-05)
# The active channels (NMODL files in mod/): Na⁺ (NaTg, Nap), K⁺ (K_P, K_T, Kv3_1, Im, SK), Ca²⁺ (Ca_HVA, Ca_LVA)
# and the intracellular Ca²⁺ concentration (CaDynamics). Only in the soma and in the axon; the dendrites are passive.
ACTIVE = ("NaTg", "Nap", "K_P", "K_T", "Kv3_1", "Im", "SK", "Ca_HVA", "Ca_LVA", "CaDynamics")
# Their densities (gbar_*, S/cm²), reversal potentials (ek, ena, mV) and kinetic parameters, in the soma ...
SOMATIC = dict(ek=-85, ena=50,
    gbar_NaTg=0.49958525078702043, vshiftm_NaTg=0, vshifth_NaTg=10, slopem_NaTg=9, slopeh_NaTg=6,
    gbar_Nap=0.008795461417521086, gbar_K_P=9.606092478937705e-06, gbar_K_T=0.0011701702607527396,
    gbar_Kv3_1=2.9921080101237565, gbar_Im=0.04215865946497755, gbar_SK=3.7265770903193036e-06,
    gbar_Ca_HVA=0.00017953651378188165, gbar_Ca_LVA=0.09250008555398015,
    gamma_CaDynamics=0.0005, decay_CaDynamics=531.0255920416845)
# ... and in the axon
AXONAL = dict(ek=-85, ena=50,
    gbar_NaTg=0.10914576408883477, vshiftm_NaTg=0, vshifth_NaTg=10, slopem_NaTg=9, slopeh_NaTg=6,
    gbar_Nap=0.001200899579358837, gbar_K_P=0.6854776593761795, gbar_K_T=0.07603372775662909,
    gbar_Kv3_1=2.988867483754507, gbar_Im=0.029587905136596156, gbar_SK=0.5121938998281017,
    gbar_Ca_HVA=0.002961469262723619, gbar_Ca_LVA=5.9457835817342756e-05,
    gamma_CaDynamics=0.0005, decay_CaDynamics=163.03538024059918)

for cell in cells.values():
    for sec in cell.all:                                   # everywhere: leak, I_h, axial resistance, capacitance
        sec.insert("pas"); sec.insert("Ih")               # sec.insert adds a mechanism to every segment of sec
        for name, value in ALL.items():
            setattr(sec, name, value)                     # e.g. sec.g_pas = 0.000118: the same in all its segments
    for seclist, params in ((cell.somatic, SOMATIC), (cell.axonal, AXONAL)):   # soma and axon: active channels
        for sec in seclist:
            for mech in ACTIVE:
                sec.insert(mech)
            for name, value in params.items():
                setattr(sec, name, value)
h.vshift_Kv3_1 = 0                                       # a global parameter of Kv3_1 (the same in every section)

# A summary of each cell, and the mechanisms present in the soma and at the tip of the target dendrite

for m, c in cells.items():
    n_seg = sum(sec.nseg for sec in c.all)
    print(f"{m:5s}: {len(list(c.all))} sections, {n_seg} compartments, target dendrite "
          f"{' → '.join(s.name().split('.')[-1] for s in c.target_path)}, tip {c.tip_distance:.1f} µm from the soma")
for name, sec in (("soma", cells["long"].soma[0]), ("target dendrite", cells["long"].target_path[-1])):
    print(f"{name}: mechanisms {sorted(sec.psection()['density_mechs'])}")
show(plotting.supp_morphology_figure(cells), "S1")      # Supplementary Fig. S1 (src/pvdend/plotting.py)'''),

md(r"""## 2. One synaptic input, step by step

A synapse is a conductance with a double-exponential time course,
$g_{\mathrm{syn}}(t) = w f (e^{-t/\tau_2} - e^{-t/\tau_1})$, $I_{\mathrm{syn}} = g_{\mathrm{syn}}(V - E_{\mathrm{syn}})$, with
$w = 5$ nS, $\tau_1 = 0.3$ ms, $\tau_2 = 3$ ms, $E_{\mathrm{syn}} = 0$ mV. The dendritic low-voltage-activated
Ca²⁺ conductance is the somatic Ca<sub>LVA</sub> channel of the model (`mod/Ca_LVA_dend.mod`), with an optional shift
$\Delta V$ of its activation:

$$I_{\mathrm{Ca}} = \bar g\, m^2 h\,(V - E_{\mathrm{Ca}}),\qquad
m_\infty = \frac{1}{1+e^{-(V'-\Delta V+30)/6}},\qquad h_\infty = \frac{1}{1+e^{(V'+80)/6.4}}\quad (V' = V+10\ \mathrm{mV}).$$

It is placed on the target dendrite of the long cell only, with a density $\bar g(d)$ that depends on the distance
$d$ from the soma: *uniform*, $\bar g(d) = g$, or *increasing*, $\bar g(d) = 2g\min(d/400\ \mu\mathrm{m}, 1)$, together
with the Ca²⁺ buffering and removal of the model (`CaDynamics`).

The three functions below contain all the NEURON code used by the single-synapse simulations of this notebook:
`set_dendritic_ca` inserts the channel, `steady_state_init` starts the cell from its resting state and
`simulate_synapse` runs one simulation."""),
code(r'''def set_dendritic_ca(cell, profile="none", g_mS=1.0, shift_mV=0.0):
    """Dendritic Ca_LVA on the target dendrite: 'none', 'uniform' or 'increasing' (long cell only).
    The cell is reused for every condition, so the channel is first removed from the whole dendrite."""
    for sec in cell.target_path:                                  # 1. remove the channel from the whole dendrite
        for mech in ("Ca_LVA_dend", "CaDynamics"):
            if h.ismembrane(mech, sec=sec):                       # is this mechanism in this section?
                sec.uninsert(mech)
    gbar = np.zeros(sum(sec.nseg for sec in cell.target_path))    # density in each segment, returned for the figures
    if cell.label != "long" or profile == "none":
        return gbar
    for sec in cell.target_path:                                  # 2. insert it again ...
        sec.insert("Ca_LVA_dend"); sec.insert("CaDynamics")
    for i, (seg, d) in enumerate(cell.path_segments()):           # ... and set it in every segment, at distance d (µm)
        # uniform: g everywhere; increasing: from 0 at the soma to 2g at 400 µm (the same mean density over 400 µm)
        shape = 1.0 if profile == "uniform" else 2 * min(d / cfg.gradient_span_um, 1.0)
        seg.Ca_LVA_dend.gbar = gbar[i] = shape * g_mS * 1e-3     # mS/cm² -> S/cm², the unit of NEURON
        seg.Ca_LVA_dend.vshift_act = shift_mV                    # shift of the activation curve (mV)
        seg.CaDynamics.gamma = cfg.cadyn_gamma                   # fraction of Ca²⁺ influx that stays free (unbuffered)
        seg.CaDynamics.decay = cfg.cadyn_decay_ms                # time constant of Ca²⁺ removal (ms)
    return gbar


def steady_state_init(v_init=cfg.v_init_mV):
    """Start from the steady state of the whole cell (at rest, or depolarised by a steady current).
    h.finitialize sets every voltage to v_init and every gate to its steady state at v_init; a few implicit
    (backward Euler) steps of 10^9 ms at negative times then relax every state variable of the cell to its
    true steady state. Time is reset to 0 and the recordings restart."""
    h.finitialize(v_init)
    dt = h.dt
    h.t, h.dt = -1e10, 1e9
    while h.t < -1e9:
        h.fadvance()
    h.t, h.dt = 0.0, dt
    h.fcurrent()
    h.frecord_init()


def simulate_synapse(cell, c, distance_um, bias_nA=0.0, gates=False):
    """One NEURON simulation: one synapse at `distance_um` on the target dendrite, activated once at
    c.onset_ms, with an optional steady somatic current. Returns the recorded traces (numpy arrays)."""
    h.celsius, h.dt = c.celsius, c.dt_ms                                  # temperature (°C), integration time step (ms)
    sec, x, actual = path_location(cell, cell.target_path, distance_um)   # section and position at that distance
    syn = h.Exp2Syn(sec(x))                                               # synaptic conductance
    syn.tau1, syn.tau2, syn.e = c.syn_tau1_ms, c.syn_tau2_ms, c.syn_e_mV
    stim = h.NetStim()                                                    # presynaptic spike(s)
    stim.start, stim.number, stim.interval, stim.noise = c.onset_ms, c.n_events, c.interval_ms, 0  # regular, no randomness
    nc = h.NetCon(stim, syn)                                              # connects the presynaptic spikes to the synapse
    nc.weight[0], nc.delay = c.syn_weight_uS, 0                           # peak conductance (µS)
    bias = h.IClamp(cell.soma[0](0.5))                                    # steady current, on from the start
    bias.delay, bias.dur, bias.amp = -1e12, 1e13, bias_nA

    # What to record: pointers (_ref_) to NEURON variables, sampled at every time step by h.Vector().record:
    # time, voltage at the soma, at the synapse and at the tip, synaptic conductance, Ca²⁺ concentration and current.
    rec = {"t": h._ref_t, "v_soma": cell.soma[0](0.5)._ref_v, "v_syn": sec(x)._ref_v,
           "v_tip": cell.target_path[-1](1.0)._ref_v, "g_syn": syn._ref_g}
    if h.ismembrane("CaDynamics", sec=sec):
        rec.update(cai_syn=sec(x)._ref_cai, ica_syn=sec(x)._ref_ica)
    rec["cai_soma"] = cell.soma[0](0.5)._ref_cai
    if gates and h.ismembrane("Ca_LVA_dend", sec=sec):
        rec.update(m=sec(x)._ref_m_Ca_LVA_dend, h=sec(x)._ref_h_Ca_LVA_dend)
    vecs = {k: h.Vector().record(ref) for k, ref in rec.items()}

    steady_state_init(c.v_init_mV)                                        # start from rest
    h.continuerun(c.tstop_ms)                                             # integrate the equations up to tstop (ms)

    out = {k: np.array(v) for k, v in vecs.items()}                       # the recordings, as NumPy arrays
    out.update(site_um=distance_um, site_actual_um=actual, section=sec.name().split(".")[-1], x=x, bias_nA=bias_nA)
    return out   # syn, stim, nc and bias are deleted by NEURON when the function returns'''),
code(r'''# One synaptic input on the long dendrite, without and with dendritic Ca_LVA.
# TRY: change these values and run this cell again, to see their effect on the EPSP at the synapse and at the soma.
SITE_UM = 300.0        # distance of the synapse from the soma (10 to 400 µm)
PROFILE = "uniform"    # density of Ca_LVA along the dendrite: "uniform" or "increasing"
G_MS = 2.5             # density of Ca_LVA (mS/cm²)
SHIFT_MV = -15.0       # shift of the activation of Ca_LVA (mV); 0 is the original channel of the soma
WEIGHT_NS = 5.0        # peak synaptic conductance (nS)

long_cell = cells["long"]
mech_cfg = cfg.replace(ca_profile="uniform", g_ca_mS_cm2=2.5, ca_act_shift_mV=-15.0)   # the condition of Fig. 2i-l (Section 4)
demo_cfg = cfg.replace(syn_weight_uS=WEIGHT_NS / 1e3)                                # nS -> µS, the unit of NEURON
traces = {}
set_dendritic_ca(long_cell, "none")                                       # passive dendrite
traces["passive dendrite"] = simulate_synapse(long_cell, demo_cfg, SITE_UM)
set_dendritic_ca(long_cell, PROFILE, G_MS, SHIFT_MV)                      # with Ca_LVA
traces[f"with Ca_LVA ({PROFILE}, {G_MS:g} mS/cm², shift {SHIFT_MV:g} mV)"] = simulate_synapse(long_cell, demo_cfg, SITE_UM)
set_dendritic_ca(long_cell, "none")                                       # back to the passive dendrite

fig, ax = plt.subplots(1, 2, figsize=(7.5, 2.7), layout="constrained")
for label, tr in traces.items():
    for a, where in zip(ax, ("v_syn", "v_soma")):
        a.plot(tr["t"] - cfg.onset_ms, tr[where], label=label)            # time from the input (ms)
    pre = tr["t"] < cfg.onset_ms                                          # before the input: the resting potential
    print(f"{label:45s} EPSP at the synapse {tr['v_syn'].max() - tr['v_syn'][pre][-1]:6.2f} mV, "
          f"at the soma {tr['v_soma'].max() - tr['v_soma'][pre][-1]:5.3f} mV")
for a, t in zip(ax, (f"At the synapse ({SITE_UM:g} µm)", "At the soma")):
    a.set(title=t, xlabel="Time from input (ms)", ylabel="V (mV)", xlim=(-5, 80))
ax[0].legend(fontsize=7); plt.show()'''),

md(r"""## 3. Every synapse position, every condition (Fig. 1, Fig. 2a–h, Supplementary Fig. S2)

The same simulation is now repeated with the synapse at every position along the target dendrite (every 10 µm), in
both cells, without dendritic Ca<sub>LVA</sub> and with it, for every combination of profile (uniform, increasing),
density ($g$ = 1 or 2.5 mS/cm²) and activation (original, or shifted by −15 mV). A Ca<sub>LVA</sub> *event* is counted
when the channel adds more than 10 mV to the peak depolarisation at the synapse or at the tip. `sweep` runs one
condition: one simulation per synapse position, each measured by `measure` (peaks, rise time, half-width...)."""),
code(r'''def sweep(c, profile="none", g_mS=1.0, shift_mV=0.0, bias_frac=0.0, name=""):
    """All synapse positions, both cells, one condition. Returns a Result (summary table + traces)."""
    # the parameters of this condition: a copy of c with these values changed
    c = c.replace(name=name, ca_profile=profile, g_ca_mS_cm2=g_mS, ca_act_shift_mV=shift_mV, soma_bias_frac=bias_frac)
    rows, trs, prof = [], {}, {}                          # measures, traces and density profile, for the figures
    for m in c.morphologies:
        cell = cells[m]
        bias = bias_frac * rheobase(m, profile, g_mS, shift_mV) if bias_frac else 0.0   # (runs its own simulations)
        gbar = set_dendritic_ca(cell, profile, g_mS, shift_mV)                          # insert the dendritic Ca_LVA
        prof[m] = pd.DataFrame({"distance_um": [d for _, d in cell.path_segments()], "gbar_Ca_LVA_S_cm2": gbar,
                                "area_um2": [seg.area() for seg, _ in cell.path_segments()]})
        sites = np.arange(c.site_start_um, cell.tip_distance + 1e-3, c.site_step_um).round(6)   # 10, 20, ... µm
        for d in sites:
            tr = simulate_synapse(cell, c, d, bias)       # one NEURON simulation per synapse position
            # its measures (measure, in src/pvdend/protocols.py)
            rows.append({"morphology": m, "site_um": d, "site_actual_um": tr["site_actual_um"],
                         "section": tr["section"], "bias_nA": bias, **measure(tr, c)})
            trs[(m, float(d))] = tr
        set_dendritic_ca(cell, "none")                    # back to the passive dendrite
    return Result(c, pd.DataFrame(rows), trs, prof)

def rheobase(m, profile="none", g_mS=1.0, shift_mV=0.0):
    """Defined in section 5 (not needed without a steady current)."""
    raise RuntimeError("run section 5 first")

# The conditions (configs/studies.json, "factors"): 2 activations (original, shifted by -15 mV) × 2 densities
# (1 and 2.5 mS/cm²) × 2 profiles (uniform, increasing), plus the passive dendrite. With cfg changed in Section 0
# (TRY: e.g. another synaptic weight), all of them run with the new values, and Figs 1, 2 and S2 show the effect.
F = S["factors"]
t0 = time.time()
none = sweep(cfg, name=studies._name("single", "none"))      # no dendritic Ca_LVA: the reference
single = {}                                                   # {(shift, g, 1.0): {"none" | profile: Result}}
for shift, g in itertools.product(F["ca_act_shift_mV"], F["g_ca_mS_cm2"]):
    single[(shift, g, 1.0)] = {"none": none}
    for prof in F["profiles"]:
        print(f"\r  running: {prof}, g = {g} mS/cm², shift = {shift} mV   ", end="")
        single[(shift, g, 1.0)][prof] = sweep(cfg, prof, g, shift, name=studies._name("single", prof, shift, g))
print(f"\n{1 + 8} conditions × {len(none.summary)} synapse positions in {(time.time() - t0) / 60:.1f} min")'''),
md(r"""Fig. 1 also needs the input impedance $Z_{\mathrm{in}}$ and the transfer impedance to the soma $Z_{\mathrm{tr}}$ at every
point of the target dendrite, computed by NEURON's `Impedance` class at 0 and 100 Hz around the resting state; their
ratio $Z_{\mathrm{tr}}/Z_{\mathrm{in}}$ is the attenuation of a voltage from that point to the soma."""),
code(r'''def impedance_profile(cell, freqs=(0.0, 100.0)):
    """Input and transfer impedance (MΩ) at every segment of the target dendrite, at each frequency (Hz)."""
    set_dendritic_ca(cell, "none")
    h.celsius, h.dt = cfg.celsius, cfg.dt_ms
    steady_state_init(cfg.v_init_mV)                     # the impedance is computed around the resting state
    imp = h.Impedance()                                  # NEURON's impedance tool (see "Where is the code?")
    imp.loc(0.5, sec=cell.soma[0])                       # transfer impedances are to the soma
    segs = cell.path_segments()
    out = {"distance_um": [d for _, d in segs]}
    for f in freqs:
        imp.compute(f, 1)                                # 1: include the linearised active conductances (I_h, soma)
        out[f"zin_{f:g}Hz_MOhm"] = [imp.input(seg.x, sec=seg.sec) for seg, _ in segs]     # Z_in at each point
        out[f"ztr_{f:g}Hz_MOhm"] = [imp.transfer(seg.x, sec=seg.sec) for seg, _ in segs]  # Z_tr, point -> soma
        if f == 0.0:                                     # Z_in of the soma at 0 Hz: read it now, after compute(0)
            out["zin_soma_0Hz_MOhm"] = imp.input(0.5, sec=cell.soma[0])
    return pd.DataFrame(out)

imp = {m: impedance_profile(cells[m]) for m in ("short", "long")}
display(imp["long"].iloc[::25, :5].round(1))            # a few rows of the table: every 25th segment
with_ca = single[(-15.0, 2.5, 1.0)]["uniform"]          # the condition shown in Fig. 1 next to the passive dendrite
show(plotting.main_figure1(cells, imp, none, with_ca), "1")   # Fig. 1 (src/pvdend/plotting.py)'''),
code(r'''# Somatic EPSP (mV) at a few distances on the long dendrite, every condition
rows = []
for (shift, g, _), res in single.items():
    for prof, r in res.items():
        s = r.summary.query("morphology == 'long'").set_index("site_um").peak_soma_mV
        rows.append({"activation": "original" if shift == 0 else "shifted", "g (mS/cm²)": g, "profile": prof,
                     **{f"{d} µm": round(s.get(float(d), np.nan), 2) for d in (100, 200, 300, 400)}})
display(pd.DataFrame(rows).drop_duplicates(subset=["profile", "100 µm", "200 µm", "300 µm"]))
show(plotting.supp_conditions_figure(single), "S2")     # Supplementary Fig. S2: every condition'''),

md(r"""## 4. Why only distal synapses trigger an event (Fig. 2i–l)

For the condition with the most robust events (uniform, 2.5 mS/cm², shifted activation):

1. the peak and the duration of the passive local EPSP along the dendrite (from the sweep without Ca<sub>LVA</sub>);
2. the sweep repeated with the decay of the synaptic conductance slowed to $\tau_2$ = 6, 10 and 20 ms;
3. the smallest synaptic weight (1–40 nS) that triggers an event, at 11 distances;
4. one event at 250 µm, with the gates $m$ and $h$ of the channel recorded."""),
code(r'''def local_peaks(c, profile, sites, weight_nS=None, tau2=None):
    """Peak depolarisation at the synapse, tip and soma for synapses at `sites` (long cell)."""
    if weight_nS is not None:
        c = c.replace(syn_weight_uS=weight_nS / 1e3)
    if tau2 is not None:
        c = c.replace(syn_tau2_ms=tau2)
    set_dendritic_ca(long_cell, profile, c.g_ca_mS_cm2, c.ca_act_shift_mV)
    out = {}
    for d in sites:
        tr = simulate_synapse(long_cell, c, d)
        pre = tr["t"] < c.onset_ms                        # baseline: before the input
        out[d] = {k: (tr[f"v_{k}"] - tr[f"v_{k}"][pre].mean()).max() for k in ("syn", "tip", "soma")}
    set_dendritic_ca(long_cell, "none")
    return out

t0 = time.time()
# 2. slower synaptic decay: extra depolarisation due to Ca_LVA, every 20 µm
tau = {}
for tau2 in mechanism.TAU2_VALUES:                       # 3, 6, 10, 20 ms
    a = local_peaks(mech_cfg, "uniform", mechanism.TAU_SITES, tau2=tau2)
    b = local_peaks(mech_cfg, "none", mechanism.TAU_SITES, tau2=tau2)
    tau[tau2] = pd.DataFrame([dict(distance_um=d, extra_local_mV=a[d]["syn"] - b[d]["syn"],
                                   extra_soma_mV=a[d]["soma"] - b[d]["soma"], extra_tip_mV=a[d]["tip"] - b[d]["tip"])
                              for d in mechanism.TAU_SITES])
# 3. threshold weight: every weight at every distance, with and without Ca_LVA (12 weights × 11 distances × 2)
rows = []
for prof in ("none", "uniform"):
    for w in mechanism.SCAN_WEIGHTS:                     # nS
        for d, p in local_peaks(mech_cfg, prof, mechanism.SCAN_SITES, weight_nS=w).items():
            rows.append(dict(profile=prof, weight_nS=w, distance_um=d, **{f"peak_{k}_mV": v for k, v in p.items()}))
scan = pd.DataFrame(rows)
# 4. one event at 250 µm, with the gates of the channel
example = {}
for prof in ("none", "uniform"):
    set_dendritic_ca(long_cell, prof, 2.5, -15.0)
    example[prof] = simulate_synapse(long_cell, mech_cfg.replace(ca_profile=prof), mechanism.EXAMPLE_SITE, gates=True)
set_dendritic_ca(long_cell, "none")
print(f"done in {(time.time() - t0) / 60:.1f} min")

# Ca_LVA steady states and time constants (the formulas of mod/Ca_LVA_dend.mod, in NumPy), for the figure
v = np.linspace(-100, 20, 241)
m_inf, m_tau, h_inf, h_tau = mechanism.ca_lva_rates(v, cfg.celsius, -15.0)
m0_inf, m0_tau, _, _ = mechanism.ca_lva_rates(v, cfg.celsius, 0.0)
rest = float(none.summary.vrest_syn_mV.mean())
# everything Fig. 2 needs, in one dictionary
D = dict(cfg=mech_cfg.replace(name="mechanism"), rest_mV=rest, h_rest=float(mechanism.ca_lva_rates(rest, cfg.celsius)[2]),
         gating=pd.DataFrame(dict(v=v, m_inf=m_inf, m_tau=m_tau, h_inf=h_inf, h_tau=h_tau, m0_inf=m0_inf, m0_tau=m0_tau)),
         impedance=imp, epsp={m: mechanism.local_epsp_shape(none, m) for m in ("short", "long")},
         scan=scan, thresholds=mechanism.thresholds(scan, "uniform"), tau=tau,
         example=example, example_site=mechanism.EXAMPLE_SITE)
display(D["thresholds"].set_index("distance_um").T)     # smallest weight (nS) that triggers an event, by distance
show(plotting.main_figure2(single, D), "2")               # Fig. 2 (src/pvdend/plotting.py)'''),

md(r"""## 5. Firing with a steady somatic current (Supplementary Fig. S3)

The rheobase $I_{\mathrm{rh}}$ of each cell (and of each Ca<sub>LVA</sub> condition) is the smallest 1 s current step at
the soma that evokes a spike, found by bisection to 2 pA. A steady current of 50 or 95% of $I_{\mathrm{rh}}$ is then
applied throughout, and the single-synapse sweep is repeated (2.5 mS/cm²); a spike is a crossing of 0 mV."""),
code(r'''_rheobase = {}
def rheobase(m, profile="none", g_mS=1.0, shift_mV=0.0):
    """Smallest 1 s somatic current step (nA) that evokes a spike, by bisection (2 pA)."""
    key = (m, profile, g_mS, shift_mV) if profile != "none" else (m, "none")
    if key in _rheobase:
        return _rheobase[key]
    cell = cells[m]
    set_dendritic_ca(cell, profile, g_mS, shift_mV)
    h.celsius, h.dt = cfg.celsius, cfg.dt_ms
    step = h.IClamp(cell.soma[0](0.5))                   # a current step at the soma ...
    step.delay, step.dur = 50.0, 1000.0                  # ... from 50 ms, lasting 1 s
    v = h.Vector().record(cell.soma[0](0.5)._ref_v)      # somatic voltage
    def fires(amp):
        """Does a step of `amp` nA evoke at least one spike (an upward crossing of 0 mV)?"""
        step.amp = amp
        steady_state_init(cfg.v_init_mV)
        h.continuerun(step.delay + step.dur + 20)
        a = np.array(v)
        return np.any((a[1:] >= 0) & (a[:-1] < 0))
    lo, hi = 0.0, 0.5                                    # the rheobase lies between lo and hi (nA)
    while not fires(hi):                                 # double hi until it fires
        lo, hi = hi, 2 * hi
    while hi - lo > 0.002:                               # bisection: halve the interval down to 2 pA
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if fires(mid) else (mid, hi)
    set_dendritic_ca(cell, "none")
    _rheobase[key] = hi
    return hi

for m in ("short", "long"):
    print(f"rheobase, {m} cell without dendritic Ca_LVA: {1e3 * rheobase(m):.0f} pA")

t0 = time.time()
B = S["bias"]
bias = {}                                                 # {(shift, g): {fraction: {profile: Result}}}
for shift, g in itertools.product(F["ca_act_shift_mV"], B["g_ca_mS_cm2"]):
    bias[(shift, g)] = {0.0: single[(shift, g, 1.0)]}    # no steady current: section 3
    for frac in B["fractions"][1:]:                       # 50 % and 95 % of the rheobase
        print(f"\r  running: shift = {shift} mV, {frac:.0%} of rheobase   ", end="")
        # the single-synapse sweep of Section 3, now with a steady current of frac × rheobase at the soma
        res = {"none": sweep(cfg, bias_frac=frac, name=studies._name("single", "none", frac=frac))}
        for prof in F["profiles"]:
            res[prof] = sweep(cfg, prof, g, shift, frac, name=studies._name("single", prof, shift, g, frac=frac))
        bias[(shift, g)][frac] = res
print(f"\ndone in {(time.time() - t0) / 60:.1f} min")
show(plotting.supp_steady_current_figure(bias), "S3")    # Supplementary Fig. S3 (src/pvdend/plotting.py)'''),

md(r"""## 6. A cell firing irregularly under noise (Fig. 3)

The soma receives $I(t) = \mu + \eta(t)$, with $\mu = 0.8\,I_{\mathrm{rh}}$ and $\eta$ an Ornstein–Uhlenbeck process
($d\eta = -\eta\,dt/\tau + \sigma\sqrt{2/\tau}\,dW$, $\sigma = 0.4\,I_{\mathrm{rh}}$, $\tau = 3$ ms), computed exactly on the
time grid, $\eta_{i} = a\,\eta_{i-1} + \sigma\sqrt{1-a^2}\,z_i$ with $a = e^{-\Delta t/\tau}$ (Gillespie 1996), and
played into a current clamp by NEURON (`Vector.play`). Each simulation (*block*) delivers 20 synaptic inputs, one
every 250 ms, and is repeated with **the same noise and no synapse**: the difference gives the spikes added by the
synapse. The cumulative number of extra spikes per input,
$C(t) = \frac{1}{N}\sum_j \big(\#\{t_k^{\mathrm{syn}} \le t\}_j - \#\{t_k^{\mathrm{no\,syn}} \le t\}_j\big)$, levels off
within about 60 ms; $C(60\ \mathrm{ms})$ is the number of extra spikes per input (95% confidence intervals: 1000
bootstrap resamples of the inputs). The blocks are independent, so they run in parallel on all processor cores."""),
code(r'''# The parameters of this study are in N (configs/studies.json, "noise"): mean current mu_frac and noise amplitude
# sigma_frac (fractions of each cell's rheobase), noise time constant tau_ms (ms), synapse positions sites_um (µm),
# inputs_per_block, period_ms between inputs, and n_blocks (noise realisations).
# TRY: e.g. N["sigma_frac"] = 0.2 (weaker noise) or N["mu_frac"] = 0.6 (lower firing rate), then run this cell and the
# next one again: Fig. 3 shows the effect. With QUICK = True this takes a few minutes.
def ou_current(n, dt, tau_ms, sigma, seed):
    """Ornstein-Uhlenbeck process, exact update on the time grid; x[0] from the stationary distribution."""
    rng = np.random.default_rng(seed)
    a = np.exp(-dt / tau_ms); b = sigma * np.sqrt(1 - a * a)   # memory of the previous step; size of the new part
    x = np.empty(n); x[0] = rng.normal(0, sigma)
    z = rng.normal(0, 1, n)
    for i in range(1, n):
        x[i] = a * x[i - 1] + b * z[i]
    return x


def noise_block(job):
    """One block: DC + OU noise at the soma, and a synapse at `site` (None: no synapse) activated every period_ms.
    Returns the somatic spike times. Runs in a separate process (a copy of this notebook's NEURON)."""
    label, m, profile, g, shift, site, block, rb = job
    cell = cells[m]
    set_dendritic_ca(cell, profile, g, shift)
    on, k, period = N["warmup_ms"], N["inputs_per_block"], N["period_ms"]   # first input at `on`, then every `period`
    tstop = on + k * period
    h.celsius, h.dt = cfg.celsius, cfg.dt_ms
    dc = h.IClamp(cell.soma[0](0.5))                     # mean current, on from the start
    dc.delay, dc.dur, dc.amp = -1e12, 1e13, N["mu_frac"] * rb
    noise = h.IClamp(cell.soma[0](0.5))                  # fluctuating current, one value per time step
    noise.delay, noise.dur = 0.0, tstop
    n = int(round(tstop / cfg.dt_ms)) + 2
    # the noise: seed 1000 + block, so that the runs with and without the synapse receive exactly the same noise
    i_vec = h.Vector(ou_current(n, cfg.dt_ms, N["tau_ms"], N["sigma_frac"] * rb, 1000 + block))
    t_vec = h.Vector(np.arange(n) * cfg.dt_ms)
    i_vec.play(noise._ref_amp, t_vec, True)              # NEURON sets noise.amp from i_vec at the times t_vec
    if site is not None:                                 # the synapse, as in Section 2, activated k times
        sec, x, _ = path_location(cell, cell.target_path, site)
        syn = h.Exp2Syn(sec(x))
        syn.tau1, syn.tau2, syn.e = cfg.syn_tau1_ms, cfg.syn_tau2_ms, cfg.syn_e_mV
        stim = h.NetStim()
        stim.start, stim.number, stim.interval, stim.noise = on, k, period, 0
        nc = h.NetCon(stim, syn)
        nc.weight[0], nc.delay = cfg.syn_weight_uS, 0
    spikes = h.Vector()                                  # spike detector: upward crossings of 0 mV at the soma
    det = h.NetCon(cell.soma[0](0.5)._ref_v, None, sec=cell.soma[0])   # a NetCon without target: only detects spikes
    det.threshold = 0.0
    det.record(spikes)
    steady_state_init(cfg.v_init_mV)
    h.continuerun(tstop)
    i_vec.play_remove()                                  # stop playing the noise into the clamp
    return label, site, block, np.array(spikes)

# the conditions: short cell, long cell without Ca_LVA, long cell with each profile and activation (2.5 mS/cm²)
conds = [("short", "short", "none", 1.0, 0.0), ("long, no Ca_LVA", "long", "none", 1.0, 0.0)]
conds += [(f"long, {p}, {'shifted' if s else 'original'}", "long", p, N["g_ca_mS_cm2"], s)
          for s in F["ca_act_shift_mV"] for p in F["profiles"]]
rb = {c[0]: rheobase(*c[1:]) for c in conds}             # each condition's rheobase sets mu and sigma
# one job per condition × synapse position (None: no synapse, same noise) × block
jobs = [(label, m, p, g, s, site, b, rb[label]) for label, m, p, g, s in conds
        for site in [None] + [d for d in N["sites_um"] if d <= cells[m].tip_distance + 1e-3]
        for b in range(N["n_blocks"])]
print(f"{len(jobs)} blocks of {(N['warmup_ms'] + N['inputs_per_block'] * N['period_ms']) / 1e3:g} s each")

import multiprocessing as mp, concurrent.futures as cf
t0 = time.time()
blocks = {}
if "fork" in mp.get_all_start_methods():                 # Linux (Colab), macOS: child processes copy the cells
    with cf.ProcessPoolExecutor(max_workers=os.cpu_count(), mp_context=mp.get_context("fork")) as ex:
        for i, (label, site, b, sp) in enumerate(ex.map(noise_block, jobs, chunksize=1)):
            blocks[(label, site, b)] = sp
            if (i + 1) % 24 == 0: print(f"  {i + 1}/{len(jobs)} blocks", flush=True)
else:                                                    # Windows: one after the other
    for i, job in enumerate(jobs):
        label, site, b, sp = noise_block(job); blocks[(label, site, b)] = sp
        if (i + 1) % 24 == 0: print(f"  {i + 1}/{len(jobs)} blocks", flush=True)
print(f"\ndone in {(time.time() - t0) / 60:.1f} min")

# spike times relative to each input; input j with and without the synapse share the same noise
on, k, period = N["warmup_ms"], N["inputs_per_block"], N["period_ms"]
w0, w1 = N["psth_window_ms"]
spikes = {}
for (label, _, _, _, _, site, b, _) in jobs:              # same order as the jobs: condition, site, block
    sp = blocks[(label, site, b)]
    for i in range(k):
        t_in = on + i * period
        spikes.setdefault((label, site), []).append(sp[(sp >= t_in + w0) & (sp < t_in + w1)] - t_in)
evoked = studies.evoked_spikes(spikes, N)                 # extra spikes per input, with bootstrap 95% CI
display(evoked.pivot(index="condition", columns="site_um", values="evoked").round(3))'''),
code(r'''# Fig. 3a: one input at 300 µm that evokes a spike only with dendritic Ca_LVA, simulated again with traces
site = N["example_site_um"]
found = studies.find_contrast_inputs(spikes, N, site)     # inputs followed by a spike with Ca_LVA but not without
b, i_in, _ = next((f for f in found if 15 <= f[2] <= 35), found[0])   # one whose spike comes 15-35 ms after it
t_in = on + i_in * period
contrast = dict(block=b, input=i_in, n_found=len(found), n_inputs=len(spikes[(studies.EXAMPLE_PAIR[0], site)]), site=site)
for label in studies.EXAMPLE_PAIR:
    _, m, p, g, s = next(c for c in conds if c[0] == label)
    cell = cells[m]
    set_dendritic_ca(cell, p, g, s)
    contrast[label] = {}
    for tag, where in (("syn", site), ("nosyn", None)):  # the same simulation as in noise_block, with and without
        h.celsius, h.dt = cfg.celsius, cfg.dt_ms         # the synapse, up to 150 ms after that input, recording V
        dc = h.IClamp(cell.soma[0](0.5)); dc.delay, dc.dur, dc.amp = -1e12, 1e13, N["mu_frac"] * rb[label]
        noise = h.IClamp(cell.soma[0](0.5)); noise.delay, noise.dur = 0.0, t_in + 150
        n = int(round((t_in + 150) / cfg.dt_ms)) + 2
        i_vec = h.Vector(ou_current(n, cfg.dt_ms, N["tau_ms"], N["sigma_frac"] * rb[label], 1000 + b))
        t_vec = h.Vector(np.arange(n) * cfg.dt_ms)
        i_vec.play(noise._ref_amp, t_vec, True)
        objs = []
        if where is not None:
            sec, x, _ = path_location(cell, cell.target_path, where)
            syn = h.Exp2Syn(sec(x)); syn.tau1, syn.tau2, syn.e = cfg.syn_tau1_ms, cfg.syn_tau2_ms, cfg.syn_e_mV
            stim = h.NetStim(); stim.start, stim.number, stim.interval, stim.noise = on, i_in + 1, period, 0
            nc = h.NetCon(stim, syn); nc.weight[0], nc.delay = cfg.syn_weight_uS, 0
            objs = [syn, stim, nc]
        t = h.Vector().record(h._ref_t); vs = h.Vector().record(cell.soma[0](0.5)._ref_v)
        steady_state_init(cfg.v_init_mV)
        h.continuerun(t_in + 150)
        i_vec.play_remove(); dc.amp = 0; del objs
        t, vs = np.array(t), np.array(vs)
        sel = t >= t_in - 100
        contrast[label][tag] = (t[sel] - t_in, vs[sel])
    set_dendritic_ca(cell, "none")

show(plotting.main_figure3(evoked, contrast, studies.cumulative_extra(spikes, N), N, studies.EXAMPLE_PAIR, site), "3")  # Fig. 3
print(f"Total run time: {(time.time() - T0) / 60:.0f} min")
print("Data files read from disk by Python in Sections 1-6 (no stored result: the guard would have stopped the notebook):")
for f in sorted(GUARD["read"]):
    print("   ", f)
print("(the .swc morphologies and the compiled ion channels are read by NEURON itself)")'''),

md("""## 7. Check against the paper

Here, and only here, the notebook reads the stored results of the paper (`results/`), to compare them with the
simulations above. The first line lifts the guard set in Section 0. The single-synapse simulations are deterministic, so they must match the paper to the last
digits. The noisy-current study uses the same noise seeds as the paper: in quick mode it reproduces exactly the paper's
results for its first 80 inputs per synapse position (out of 300), and with `QUICK = False` for all of them. The
table also shows the paper's results with all inputs and their 95% confidence interval."""),
code(r'''GUARD["locked"] = False        # from here on, the stored results of the paper may be read
paper = ROOT / "results"
def worst_difference(results):
    worst = 0.0
    for r in results:
        ref = pd.read_csv(paper / r.config.name / "summary.csv").set_index(["morphology", "site_um"])
        mine = r.summary.set_index(["morphology", "site_um"])
        common = mine.index.intersection(ref.index)
        for col in ("peak_soma_mV", "peak_syn_mV", "peak_tip_mV", "n_spikes_soma"):
            worst = max(worst, float(np.abs(mine.loc[common, col] - ref.loc[common, col]).max()))
    return worst
print(f"Single synaptic events (Figs 1, 2, S2): largest difference = {worst_difference(r for res in single.values() for r in res.values()):.2g} mV")
print(f"Steady current (Fig. S3):              largest difference = "
      f"{worst_difference(r for v in bias.values() for f, res in v.items() if f for r in res.values()):.2g} mV")
ref_scan = pd.read_csv(paper / "mechanism" / "scan_uniform_g2.5_s-15_m1_w12_s11.csv")
print(f"Threshold scan (Fig. 2):               largest difference = "
      f"{np.abs(ref_scan[['peak_syn_mV', 'peak_tip_mV', 'peak_soma_mV']].values - scan[['peak_syn_mV', 'peak_tip_mV', 'peak_soma_mV']].values).max():.2g} mV")
d_tau = max(np.abs(pd.read_csv(paper / "mechanism" / f"extra_uniform_g2.5_s-15_m1_tau2_{t:g}.csv")[["extra_local_mV", "extra_tip_mV"]].values
                   - tau[t][["extra_local_mV", "extra_tip_mV"]].values).max() for t in tau)
print(f"Synaptic decay (Fig. 2):               largest difference = {d_tau:.2g} mV")

# noisy current: the paper's spike times (stored in results/noise_psth/)
studies.RESULTS_DIR = paper
ref_spikes, _ = studies.noise_study(studies.spec())
ref = studies.evoked_spikes(ref_spikes, studies.spec()["noise"]).set_index(["condition", "site_um"])
# the same inputs as this run: with QUICK = True, the paper's first noise realisations only (same seeds)
n_inputs = len(next(iter(spikes.values())))
ref_same = studies.evoked_spikes({k: v[:n_inputs] for k, v in ref_spikes.items()}, N).set_index(["condition", "site_um"])
mine = evoked.set_index(["condition", "site_um"])
common = mine.index.intersection(ref.index)
print(f"Noisy current (Fig. 3), same {n_inputs} inputs per site as in the paper: largest difference = "
      f"{np.abs(mine.loc[common, 'evoked'] - ref_same.loc[common, 'evoked']).max():.2g} spikes per input")
cmp = pd.DataFrame({"this run": mine.loc[common, "evoked"], f"paper, same {n_inputs} inputs": ref_same.loc[common, "evoked"],
                    "paper, all inputs": ref.loc[common, "evoked"],
                    "paper 95% CI": [f"[{a:.3f}, {b:.3f}]" for a, b in ref.loc[common, ["ci_lo", "ci_hi"]].values]})
display(cmp.round(3))'''),
]


# --- Where is the code? A map of every function the notebook uses that is not written in its cells ------------------


P, M, MO, ST, PL, C = ("src/pvdend/protocols.py", "src/pvdend/mechanism.py", "src/pvdend/morphology.py",
                       "src/pvdend/studies.py", "src/pvdend/plotting.py", "src/pvdend/cell.py")
ROWS = [
    ("`get_cell`", src(P, "get_cell") + ", " + src(C, "PVCell"), "**NEURON.** Builds a cell: reads the `.swc` reconstruction with NEURON's `Import3d`, sets the number of segments, replaces the axon by the two-cylinder stub of the original model and inserts the channels of the original model (which Section 1 then sets again, explicitly, in the notebook)."),
    ("`path_location`", src(MO, "path_location"), "**NEURON.** Finds the section and the position on it at a given distance from the soma along the target dendrite (`h.distance`)."),
    ("`measure`", src(P, "measure"), "Measures the recorded traces (NumPy): peaks, rise times, half-widths, spikes."),
    ("`Result`", src(P, "Result"), "A container for the measures and traces of one condition."),
    ("`studies.spec`, `studies.base_config`", src(ST, "spec") + ", " + src(ST, "base_config"), "Read the parameters of the simulations from `configs/studies.json` and `configs/default.json`."),
    ("`studies._name`", src(ST, "_name"), "The name of a condition, as used in the folders of `results/`."),
    ("`mechanism.ca_lva_rates`", src(M, "ca_lva_rates"), "The rate equations of `mod/Ca_LVA_dend.mod`, copied in NumPy, to draw the activation and inactivation curves."),
    ("`mechanism.local_epsp_shape`, `mechanism.thresholds`", src(M, "local_epsp_shape") + ", " + src(M, "thresholds"), "Analysis of the simulated traces and of the threshold scan (NumPy, pandas)."),
    ("`studies.evoked_spikes`, `studies.find_contrast_inputs`, `studies.cumulative_extra`", src(ST, "evoked_spikes") + ", " + src(ST, "find_contrast_inputs") + ", " + src(ST, "cumulative_extra"), "Analysis of the simulated spike times: extra spikes per input, bootstrap 95% confidence intervals, the example inputs of Fig. 3."),
    ("`studies.noise_study`", src(ST, "noise_study"), "Used **only in Section 7**, to read the paper's stored spike times."),
    ("`plotting.set_style`, `plotting.save_figure`", src(PL, "set_style") + ", " + src(PL, "save_figure"), "Fonts and line widths of the figures; saving as PDF and PNG."),
    ("`plotting.supp_morphology_figure`", src(PL, "supp_morphology_figure"), "Assembles Supplementary Fig. S1 (Matplotlib)."),
    ("`plotting.main_figure1`", src(PL, "main_figure1"), "Assembles Fig. 1 (Matplotlib)."),
    ("`plotting.supp_conditions_figure`", src(PL, "supp_conditions_figure"), "Assembles Supplementary Fig. S2 (Matplotlib)."),
    ("`plotting.main_figure2`", src(PL, "main_figure2"), "Assembles Fig. 2 (Matplotlib)."),
    ("`plotting.supp_steady_current_figure`", src(PL, "supp_steady_current_figure"), "Assembles Supplementary Fig. S3 (Matplotlib)."),
    ("`plotting.main_figure3`", src(PL, "main_figure3"), "Assembles Fig. 3 (Matplotlib)."),
]
CODE_MAP = md("""## Where is the code?

**NEURON's own functions.** Every name that starts with `h.`, and the methods of the objects they create, belong to
the simulator, not to this repository: for example `imp = h.Impedance()` creates NEURON's impedance tool, and
`imp.loc`, `imp.compute`, `imp.input`, `imp.transfer` are its methods. They are documented in NEURON's programmer's
reference: [`h.Impedance`](""" + NRN + """analysis/programmatic/impedance.html),
[`h.Exp2Syn`, `h.IClamp` and the other mechanisms](""" + NRN + """modelspec/programmatic/mechanisms/mech.html),
[`h.NetStim`, `h.NetCon`](""" + NRN + """modelspec/programmatic/network/netcon.html),
[`h.Vector` (`record`, `play`)](""" + NRN + """programming/math/vector.html),
[`h.finitialize`, `h.fadvance`](""" + NRN + """simctrl/programmatic.html),
[`h.continuerun`](""" + NRN + """simctrl/stdrun.html).

**Functions of this repository.** The notebook also calls the functions below, from the package `src/pvdend/`.
Only the first two contain NEURON code; the others read parameters, analyse the simulated traces or draw the figures.
In the notebook, `name??` (for example `plotting.main_figure1??`) shows the source code of any of them.

| Function | Source | What it does |
|---|---|---|
""" + "\n".join(f"| {a} | {b} | {c} |" for a, b, c in ROWS) + """

**Nothing is read from stored results before Section 7.** Section 0 sets a guard: until Section 7, any attempt
to read a file in `results/` (or `results_quick/`, `results_full/`) stops the notebook with an error. At the end of
Section 6 the notebook lists every data file it has read from disk: only the parameters and the morphologies.""")

LOCAL_INTRO = intro("Run all the cells from top to bottom (**Run → Run All Cells**).")
COLAB_INTRO = intro("This is the Google Colab copy of `notebooks/paper_figures.ipynb`: it first installs NEURON and "
                    "downloads the repository. Run the cells from top to bottom (**Runtime → Run all**).")
for name, head in (("paper_figures", [LOCAL_INTRO, CODE_MAP] + LOCAL_SETUP), ("paper_figures_colab", [COLAB_INTRO, CODE_MAP] + COLAB_SETUP)):
    meta = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
            "language_info": {"name": "python"}}
    if name.endswith("colab"):
        meta["colab"] = {"provenance": [], "name": name + ".ipynb"}
    nbf.write(nbf.v4.new_notebook(cells=head + copy.deepcopy(cells), metadata=meta), ROOT / "notebooks" / f"{name}.ipynb")
    print(f"written notebooks/{name}.ipynb")

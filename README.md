# Long dendrites and dendritic Ca<sub>LVA</sub> channels in a human L2/3 PV+ interneuron model

*Work in progress.* Code and simulations for a forthcoming publication.
[![DOI](https://zenodo.org/badge/github/1478599111.svg)](https://doi.org/10.5281/zenodo.25400458)

## Aim: open science and reproducibility

This repository is meant to let anyone check, rerun and reuse every computer simulation of the study. In
practice this means:

* **Everything is public.** The model, the ion channels, the morphologies, every parameter, the code of every
  simulation and of every figure, and the stored results are in this repository, under an open licence.
* **Every figure can be rebuilt from scratch.** One notebook builds the model, runs all the simulations behind the
  figures and draws the figures. Nothing in it is precomputed.
* **The simulation code is readable, not hidden.** The notebook shows every call to the simulator in its cells,
  next to the equations of each protocol, so that a reader can see exactly what was simulated and how.
* **The software environment is fixed.** The Python version and the exact version of every package are recorded in
  the repository (`.python-version`, `uv.lock`), so that the same environment can be rebuilt on any computer.
* **The results are deterministic.** Every random number (the growth of the dendrite, the noisy currents, the
  bootstrap statistics) comes from a fixed seed, so a new run gives the same numbers as the stored ones.
* **Every new run is checked.** The last section of the notebook compares the new results with the stored results
  of the study and prints the differences.

## What is in this repository

| | What it is | Where |
|---|---|---|
| **The simulations** | The model and the code that run every simulation of the study and draw its figures. They run on your computer, or on Google Colab as a demonstration. | `src/`, `mod/`, `configs/`, `notebooks/`, `scripts/` |
| **The explorer** | An interactive webapp to browse **precomputed** results in 3D. It does **not** simulate anything: to run simulations, use the code above. | [mgiugliano.github.io/human-PV-long-dendrites](https://mgiugliano.github.io/human-PV-long-dendrites/) (source in `explorer/`) |

## Technologies

All the software used here is free and open source, except Google Colab, which is a free hosted service needed
only for the demonstration.

| Technology | What it does here |
|---|---|
| [NEURON](https://nrn.readthedocs.io) | The simulator. It solves the cable equation on the reconstructed cell and integrates the ion channels, synapses and current clamps. It is installed as a Python package ([`neuron` on PyPI](https://pypi.org/project/neuron/)). |
| [NMODL](https://nrn.readthedocs.io/en/latest/guide/hoc_chapter_11_old_reference.html) and `nrnivmodl` | The language of the ion channel models (`mod/*.mod`), and NEURON's tool that compiles them into a library that NEURON loads. |
| [Python](https://www.python.org) | The language of the model, the simulation protocols, the analysis and the figures. The original model was written in NEURON's older language, HOC; it was translated to Python without changing any parameter. |
| [NumPy](https://numpy.org), [pandas](https://pandas.pydata.org), [Matplotlib](https://matplotlib.org) | Numerical arrays, tables of results, and figures. |
| [Jupyter](https://jupyter.org) | The notebook that runs the simulations step by step, with text, equations and code together. |
| [uv](https://docs.astral.sh/uv/) | Installs the right Python version and the exact versions of all packages, in an environment that belongs to this folder only. |
| [Google Colab](https://colab.research.google.com) | Runs the same notebook in a web browser, with nothing to install, as a demonstration. |
| [Git](https://git-scm.com) and [GitHub](https://github.com) | Version history and public hosting of the code. |
| [GitHub Pages](https://pages.github.com) and [three.js](https://threejs.org) | Host the explorer webapp, and draw the cell in 3D in the browser. |
| [JSON](https://www.json.org) and [SWC](https://swc-specification.readthedocs.io) | The formats of the parameter files in `configs/` and of the reconstructed morphologies in `morphologies/`. |

## Running the simulations on your computer

You need [Git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
uv takes care of Python and of all the packages, so no Python needs to be installed beforehand. The steps work on
macOS and Linux. NEURON does not publish Python packages for Windows: on Windows, run the same steps inside
[WSL](https://learn.microsoft.com/windows/wsl/install) (Linux on Windows), or install NEURON with
[its Windows installer](https://nrn.readthedocs.io/en/latest/install/install_instructions.html).

```bash
git clone https://github.com/mgiugliano/human-PV-long-dendrites
cd human-PV-long-dendrites
uv sync
uv run nrnivmodl mod
uv run jupyter notebook notebooks/paper_figures.ipynb
```

What each step does:

1. `git clone` downloads the repository, and `cd` moves into its folder.
2. `uv sync` creates the folder `.venv` with Python 3.13 (the version written in `.python-version`) and installs
   NEURON, NumPy, pandas, Matplotlib and Jupyter at the exact versions recorded in `uv.lock`. If Python 3.13 is
   not on the computer, uv downloads it. This matters because NEURON publishes packages only for Python 3.10 to
   3.14: the default Python of a recent system may be newer, and NEURON cannot be installed for it.
3. `uv run nrnivmodl mod` compiles the ion channels in `mod/` with the NEURON just installed. It needs a C
   compiler (on macOS, the Xcode command line tools: `xcode-select --install`).
4. `uv run jupyter notebook ...` opens the notebook in the web browser, running on the Python of `.venv`. Run all
   its cells from top to bottom (**Run → Run All Cells**).

The notebook first checks that NEURON can be imported, and compiles the ion channels again, so that it always uses
the channels compiled for the NEURON it runs on. It then builds the two versions of the cell, runs every simulation
behind the figures, draws the figures and saves them in `figures_quick/` (or `figures_full/`). Its last section
compares the new results with the stored ones in `results/`.

By default (`QUICK = True`, in the first code cell after the setup) the study with a noisy somatic current uses
fewer noise realisations than the paper, and everything else is exactly as in the paper. `QUICK = False`
reproduces that study exactly as well, in a few more hours.

**Without uv.** Create a Python environment with a Python from 3.10 to 3.14, activate it, run
`pip install -r requirements.txt` and `nrnivmodl mod`, and start `jupyter notebook` from that same environment.
`requirements.txt` gives minimum versions only; `uv.lock` gives the exact ones.

## Where is the code?

* **The NEURON code of every simulation** is written out in the cells of `notebooks/paper_figures.ipynb`: the
  channels, the synapse, the current clamps, the recordings, the initialisation, the integration and the loops over
  synapse positions and conditions. Names that start with `h.` (and the methods of the objects they create, such as
  `imp.compute` of `h.Impedance`) belong to NEURON itself and are documented in
  [NEURON's programmer's reference](https://www.neuronsimulator.org/en/latest/progref/index.html).
* **The construction of the cell** (reading the reconstruction with NEURON's `Import3d`, segments, axon stub,
  channels of the original model) is in `src/pvdend/cell.py`.
* **The multi-panel figures** are assembled with Matplotlib in `src/pvdend/plotting.py`, one function per figure:
  `main_figure1`, `main_figure2`, `main_figure3`, `supp_morphology_figure`, `supp_conditions_figure` and
  `supp_steady_current_figure`.
* **The analysis of the traces and spike times** (peaks, rise times, extra spikes, bootstrap confidence intervals)
  is in `src/pvdend/protocols.py` (`measure`), `src/pvdend/mechanism.py` and `src/pvdend/studies.py`.

The notebook begins with a table of every function it uses from `src/pvdend/`, with a link to its source. In
Jupyter, `name??` (for example `plotting.main_figure1??`) shows the source of any function. The notebook also
sets a guard: until its last section, any attempt to read a file of stored results stops it with an error, and it
lists every data file it has read from disk.

## Running the simulations in the browser (demonstration)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/mgiugliano/human-PV-long-dendrites/blob/main/notebooks/paper_figures_colab.ipynb)

`notebooks/paper_figures_colab.ipynb` is the same notebook prepared for
[Google Colab](https://colab.research.google.com). Its setup cells install NEURON with pip and download this
repository into the Colab session; all the other cells are identical to those of `notebooks/paper_figures.ipynb`.
It needs a Google account, and it is much slower than a recent laptop because the free tier of Colab has few
processor cores. Both notebooks are generated by one script, `scripts/build_notebook.py`, so they cannot drift
apart.

## Redrawing the figures without simulating

```bash
uv run python scripts/make_figures.py
```

redraws all the figures from the stored results in `results/`. Setting the environment variable `PVDEND_RESULTS`
to an empty folder makes the same script run all the simulations first, with the code in `src/pvdend/`.

## The model

The human layer 2/3 parvalbumin-positive (PV+) interneuron model of Yao et al. (2022, *Cell Reports*; code
[doi:10.5281/zenodo.5771000](https://doi.org/10.5281/zenodo.5771000)), translated from HOC to Python for NEURON
without changing any parameter. One basal dendrite of the reconstruction is grown to a much greater length, and a
low-voltage-activated Ca<sup>2+</sup> conductance (Ca<sub>LVA</sub>) can be added to it with different spatial
profiles, densities and activation ranges. The original HOC files are kept in `original_model/` for comparison.

## Contents

| Folder or file | |
|---|---|
| `src/pvdend/` | the model (`cell.py`, `calcium.py`, `config.py`, `morphology.py`), the simulation protocols (`protocols.py`, `studies.py`, `mechanism.py`) and the figures (`plotting.py`) |
| `mod/` | NMODL files of the ion channels, unchanged from the original model, plus `Ca_LVA_dend.mod` (the same Ca<sub>LVA</sub> channel with a shiftable activation) |
| `morphologies/` | the original reconstruction and the grown one (SWC) |
| `original_model/` | the original HOC files, for reference |
| `configs/` | every parameter of every simulation (JSON) |
| `results/` | stored simulation results, used to redraw the figures and to check new runs (voltage traces reduced to those plotted) |
| `notebooks/paper_figures.ipynb` | builds the model and runs every simulation, with the NEURON code in its cells |
| `notebooks/paper_figures_colab.ipynb` | the same notebook for Google Colab |
| `scripts/make_figures.py` | redraws the figures from `results/` |
| `scripts/build_notebook.py` | generates the two notebooks (their text, equations and code) |
| `explorer/` | source of the explorer webapp, and `build_data.py`, which runs the NEURON simulations that the webapp replays (the published webapp is on the `gh-pages` branch) |
| `pyproject.toml`, `.python-version`, `uv.lock` | the software environment: Python version and exact package versions |
| `requirements.txt` | the same packages with minimum versions, for installing with pip |

## Licence

BSD 3-Clause (see `LICENSE`). The files of the original model (`mod/`, `original_model/`,
`morphologies/HL23PV.swc`) keep the terms of their original release
([doi:10.5281/zenodo.5771000](https://doi.org/10.5281/zenodo.5771000)).

Claude (Anthropic) was used as an AI programming assistant to write this code.

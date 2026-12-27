<div align="center">

# Qubit Lab

**Trace a quantum circuit from OpenQASM to physical gates.**

<img alt="OpenQASM 3" src="https://img.shields.io/badge/OpenQASM-3-101820?style=flat-square&labelColor=263440&color=5edcc8">
<img alt="Qiskit 2.6.3" src="https://img.shields.io/badge/Qiskit-2.6.3-21877e?style=flat-square&labelColor=263440">
<img alt="Compiler supports up to 16 qubits" src="https://img.shields.io/badge/Compiler-16_qubits-f6ae65?style=flat-square&labelColor=263440">

[Run locally](#run-locally) · [Compiler guide](Workbench.md) · [Simulator guide](Guide.md) · [Example circuit](Routing%20example.qasm)

</div>

How much does a single CX cost when the two qubits sit on opposite ends of a chip? Qubit Lab shows where Qiskit places each wire, which extra gates routing introduces, and which operations determine the finish time. Select a gate to follow it from the circuit diagram to the coupler map and schedule.

![Qubit Lab compiler showing the five-qubit Lima circuit, optimization levels, physical layout and timing](docs/screenshots/compiler.png)

## Same circuit, six fewer CX gates

Open the default five-qubit job, choose **Level 1** and open **Compare layouts**. The source asks for a CX between q0 and q4. On the historical [IBM Lima map](IBM-Lima-2021.json), physical sites 0 and 4 have no direct link. Watch what happens when Qiskit can choose the starting sites.

| Starting layout | Depth | CX gates | Estimated duration | Gate score |
| --- | ---: | ---: | ---: | ---: |
| Identity | 14 | 14 | 3.79 µs | 85.18% |
| Qiskit auto | **10** | **8** | **2.58 µs** | **91.16%** |

These are local results from [the included job](calibrated-job.json) with seed 42, Qiskit 2.6.3 and the March 15, 2021 Lima calibration. The gate score multiplies the individual gate success estimates. Use it to rank layouts. It omits readout, decoherence and correlated errors, so it cannot predict measured fidelity.

## Calibrated design trade-offs

For a calibrated target, **Search layouts** evaluates identity, Qiskit auto and distinct error-aware starting layouts. Rank the actual compiled candidates by maximum gate score, minimum estimated ASAP time, or minimum two-qubit gate count. Default ranking uses unrounded negative log-success (so long circuits remain distinguishable even when the displayed product rounds to zero); ties favor duration, two-qubit count, then depth. Each alternate objective uses the remaining metrics as deterministic tie-breakers.

Compare layouts shows the measured-on-model points and the three-objective non-dominated frontier for the finite candidate set. No claim is made of globally optimal placement or measured hardware fidelity. The selected candidate still undergoes the same operator or all-zero-state equivalence check, and its schedule and QPY are exportable. The optional `objective` field accepts `gate-error` (default), `duration` or `two-qubit`; alternate objectives require a calibration and `layout: "weighted"`.

The Instrument Slate layout uses the whole viewport on desktop, aligned editor/trace/map panels and a consistent mineral-teal palette through the simulator. Small screens keep circuit and table scrolling within their own panels. The checked-in earlier screenshots illustrate functionality; current desktop/mobile captures are uploaded by CI.

## Inside the lab

| [Calibration and timing](docs/screenshots/calibration.png) | [Statevector](docs/screenshots/statevector.png) | [Circuit lab](docs/screenshots/circuit.png) |
| :--- | :--- | :--- |
| [![Coupler errors and critical path](docs/screenshots/calibration.png)](docs/screenshots/calibration.png) | [![Phase disks and Bloch sphere](docs/screenshots/statevector.png)](docs/screenshots/statevector.png) | [![Circuit editor and outcome probabilities](docs/screenshots/circuit.png)](docs/screenshots/circuit.png) |
| Compare directional gate errors and follow the critical path. | Step through complex amplitudes and rotate the Bloch sphere. | Edit gates, sweep angles and compare seeded shot runs. |

**Just exploring?** Download and extract the [source ZIP](https://github.com/revankarsushant46-cyber/QubitLab/archive/refs/heads/main.zip). Open `Workbench.html` for the saved compiler run or `Qubit Lab.html` for the interactive simulator. Keep both files together. No account or installation is required for these views.

## Run locally

For fresh compilations, install **Node.js 20+** and **Python** with pip. The project was tested with Python 3.14. The Node server uses built-in modules.

```sh
git clone https://github.com/revankarsushant46-cyber/QubitLab.git
cd QubitLab
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash. Then run

```sh
python -m pip install -r requirements.txt
node lab.cjs
```

Open the URL printed in the terminal, usually [127.0.0.1:47855](http://127.0.0.1:47855/). Press **Ctrl+Enter** to compile and **Ctrl+C** in the terminal to stop the server. Set `QUBIT_PYTHON` to your Python executable if you use a different environment.

**Optional Blood Browser integration** · Install the [Blood Browser CLI](https://github.com/context-dot-dev/blood-browser/releases) on your PATH or set `BLOOD_BROWSER` to its executable path before starting the server. Qiskit compiles the circuit. Blood Browser independently checks coupler use, start times, depth and two-qubit counts for each level. It can also replay shot sweeps and run eight simulator checks.

## Reproduce the comparison

Run this from the repository root in the activated Python environment.

```python
import json
from pathlib import Path
from compile_circuit import analyze

job = json.loads(Path("calibrated-job.json").read_text(encoding="utf-8"))
report = analyze(job)
level = next(v for v in report["variants"] if v["level"] == 1)
for candidate in level["candidates"]:
    print(candidate["label"], candidate["depth"], candidate["two"],
          f'{candidate["ns"] / 1000:.2f} µs', f'{candidate["score"]:.2%}')
```

Run `python regression.py` to check candidate-ranking and Pareto invariants, layout-permutation and phase-corruption tests, QPY and OpenQASM round trips, physical connectivity, layout selection, calibration scoring and invalid inputs. The workbench also exports timing CSV, physical OpenQASM, QPY and JSON reports.

## Model limits

- **Compiler** · One register, 1–16 qubits, up to 512 straight-line OpenQASM 3 instructions. The [supported gates](Workbench.md#compiler-limits-and-interpretation) exclude measurements, resets and classical control.
- **Verification** · Through seven qubits, the compiler compares full operators with layout and global phase accounted for. At 8–16 qubits it checks the all-zero input plus up to two deterministic nonzero probes within a bounded supplemental work estimate, with one common global-phase alignment across probes. This remains sampled verification, not full operator proof.
- **Circuit lab** · A separate five-qubit, 24-gate simulator with its own circuit state. The BB84 view illustrates basis choice and sifting. It produces no usable cryptographic keys.
- **Hardware** · All runs are classical simulations. The local companion binds to loopback and never submits jobs to a QPU.

The [calibration guide](Workbench.md#calibrated-routing) documents the [Qiskit IBM Runtime Lima fixture](https://github.com/Qiskit/qiskit-ibm-runtime/tree/main/qiskit_ibm_runtime/fake_provider/backends/lima), profile format and scoring assumptions.

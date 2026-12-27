# Qubit Lab | Circuit workbench

Follow the [setup instructions](README.md#run-locally) first. On Windows you can then double-click **Start Lab.cmd** if the configured Python interpreter has the dependencies. The launcher opens the local workbench on 127.0.0.1, normally port 47855. Keep its terminal open for live compilation. To stop a manually launched server, press Ctrl+C in its terminal. A second instance uses a different port if needed.

## Calibrated routing

The default five-qubit job uses a historical snapshot of IBM Lima from March 15, 2021. The included [compact profile](IBM-Lima-2021.json) extracts native X, SX, RZ and CX error fractions and gate lengths from the [Qiskit IBM Runtime Lima fixture](https://raw.githubusercontent.com/Qiskit/qiskit-ibm-runtime/main/qiskit_ibm_runtime/fake_provider/backends/lima/props_lima.json). These numbers describe that snapshot only. The app does not contact an IBM account.

- Under **Transpiler target**, select **Import** to open a compact JSON profile or an IBM-style backend properties export with a gates array. Select a connected set of device IDs matching the number of logical wires. The order assigns local p0, p1, … to the listed device IDs. CX and CZ devices with calibrated X and SX on each site are supported. ECR-only profiles require a different basis. Unspecified RZ gates in the importer are virtual, with zero error and duration.
- In a compact profile, set name, date, basis, sites and instructions. Each instruction is an array of gate name, device IDs, duration in nanoseconds and error as a fraction. For instance, ["cx", [4, 3], 483.56, 0.0204] describes the 4 → 3 direction. The reverse direction may have different properties. A native Qiskit Target receives the per-instruction data. The comparison table and ASAP schedule use these durations.
- **Error-aware** runs Qiskit auto placement, identity placement, and distinct layouts from three seeded local searches. The search estimates communication cost on the device graph and takes single-site errors into account. Each level picks the routed candidate with the smallest sum of −log(1 − error) across native gates, breaking ties by estimated time and depth. **Compare layouts** displays the candidate results and starting device IDs.
- **Gate score** is the product of (1 − error) over native gates, expressed as a percentage. It is a heuristic ranking under independent errors. It is not experimental fidelity or a calibrated estimate of success. Decoherence, readout, crosstalk, idle errors and correlations are outside this model. Global optimality is not guaranteed. **Coupler map → Gate error** colors each link using its larger directional error. **Inspect couplers** lists individual timings, errors and usage.
- Select **Manual target** for the original connectivity and duration controls. The physical QASM, diagram, schedule and layout arrays use local indices. For imported devices, the mapping lists the corresponding hardware IDs. The full report contains the profile, candidate scores and every selected operation’s gate error. The CLI reads the compact profile inside the job JSON.

For an offline run in PowerShell, use `Get-Content -Raw calibrated-job.json | python compile_circuit.py > calibrated-results.json`. The Node companion adds the independent Blood Browser audit to interactive compilation. The saved preview includes the audit of its original example.



## Review a transpiler result

1. The editor starts with the included five-qubit routing example and its saved Qiskit results. Change the circuit or connectivity, then click **Compile** or press Ctrl+Enter. The four levels are fresh Qiskit transpiler runs with a shared seed and target. Results and downloads always describe the last successful compile.
2. Select optimization levels to compare depth, gate count, two-qubit depth and duration. The **Logical** diagram shows the input. **Physical** shows native instructions on the chosen coupling map. Click a symbol or step through the operations to inspect physical operands, angle in radians, layer and estimated time. Connectors may share a layer but occupy separate horizontal lanes for legibility.
3. Compare **Initial map** and **Final map**. Each q index is a logical wire and each p index is a physical site. The edge weight is the total two-qubit gate count in both directions. Choosing physical operations highlights the corresponding sites.
4. Switch to **Statevector** for the logical simulation. Pick an instruction to compute its output. The table shows at most the 64 largest nonzero probabilities above 10⁻¹⁵. The rightmost bit represents q0. Hover over local entropies for Bloch components. Snapshot JSON contains the gate index, top entries as [basis index, real, imaginary], count above threshold, and each qubit’s [X, Y, Z, entropy in bits].
5. Use **Export** for input or physical OpenQASM, QPY, a timing CSV, all-level JSON results, or a reproduction job. QPY retains Qiskit layout metadata and global phase. Treat externally supplied binary files as untrusted. The physical QASM is the physical gate sequence, so logical interpretation still needs the mapping. The report includes the mapping and source digest.

## Compiler limits and interpretation

The compiler accepts a bounded, straight-line subset of OpenQASM 3.0 with stdgates.inc and one indexed register of 1 to 16 qubits, at most 512 source instructions and 4,000 routed instructions per level. It supports id, x, y, z, h, sx, s, sdg, t, tdg, p, rx, ry, rz, cx, cy, cz, ch, swap, ccx, cswap, cp, crx, cry, crz and cu with numeric angles or simple products or quotients involving pi. Omit directives, measurements, barriers, classical control and resets. Imported programs are parsed as quantum circuits. Pasted Python is never executed.

Each logical wire has one physical site. Manual edges are bidirectional. Choose a line, ring, grid, full mesh, or edit the link list as JSON pairs of physical indices. Custom placement is a comma-separated permutation of the sites in logical wire order. Choose the native basis rz, sx, x plus either cx or cz. An isolated single site is allowed. Multi-site targets must be connected.

Qiskit checks the compiled operation through seven qubits by comparing the complete operator after accounting for input and output mappings and aligning global phase. The tolerance is 10⁻⁸ maximum absolute element error. For eight through sixteen qubits, the workbench compares deterministic sampled inputs: all-zero, an alternating nonzero computational basis state, and a complex product state with distinct wire phases and magnitudes. Supplemental probes are included under a conservative per-level allowance of 64,000,000 amplitude-gate operations (logical plus physical gate counts multiplied by state-vector size); the zero-input check is always performed. Input amplitudes are mapped to physical wires using the initial layout and decoded by the final layout. A single global phase aligned on the zero input is shared across the other checks, so a gate that only corrupts nonzero inputs or relative input phase can be detected. These samples do not prove equivalence on every possible input.

Timing is an ASAP estimate. A gate starts when all of its operand sites are free. For manual targets, single- and two-qubit durations default to 35 ns and 300 ns. RZ is virtual. The critical path is one longest dependency chain under these assumptions. The model excludes readout, alignment, buffering, crosstalk, calibrations and device-specific constraints. All results are local simulations. There is no QPU submission or pulse synthesis.

If installed, Blood Browser runs an independent scheduling check on each fresh compile via a local numeric-only page, inline for small jobs and over loopback for larger jobs. It recomputes site availability, timing, depth, and native two-qubit count and checks the couplers. Audit results accompany the exported report. Qiskit performs the quantum simulation and transpilation. The separate **Circuit lab** includes Blood Browser shot sweeps, reference checks and optional resource discovery.

## Run from Python or a shell

Dependencies are not bundled. Use Node 20 or later, Python with the packages in requirements.txt, and optionally the Blood Browser CLI. On other machines set QUBIT_PYTHON to the Python executable and BLOOD_BROWSER to the CLI executable if needed. Start with `node lab.cjs` or the Windows launcher. The server binds only to loopback. Keep it local.

To reproduce a job using PowerShell:

```powershell
Get-Content -Raw example-job.json | python compile_circuit.py > results.json
python regression.py
```

For a Python Qiskit circuit using the supported gate subset:

```python
from pathlib import Path
import json
from compile_circuit import analyze
from qiskit import QuantumCircuit, qasm3

qc = QuantumCircuit(4)
qc.h(0)
qc.cx(0, 3)
spec = json.loads(Path("example-job.json").read_text())
spec["source"] = qasm3.dumps(qc)
report = analyze(spec)
for variant in report["variants"]:
    print(variant["level"], variant["depth"], variant["two"], variant["error"])
```

For a single logical snapshot, pass a dictionary with source and at (zero for input, otherwise the number of completed instructions) to analyze. CLI jobs run Qiskit without the browser audit. For native Qiskit documentation see [transpile](https://quantum.cloud.ibm.com/docs/en/api/qiskit/compiler), [OpenQASM interoperability](https://quantum.cloud.ibm.com/docs/en/qiskit/interoperate-qiskit-qasm3) and [layout-aware operator comparison](https://quantum.cloud.ibm.com/docs/en/api/qiskit/qiskit.quantum_info.Operator).

## Additional views and static hosting

Work in the **compiler's Statevector tab** to inspect the current 16-qubit job. The top navigation links to a separate small-circuit simulator with editable phase disks, a draggable Bloch sphere, notebook comparisons and BB84 visualization. These environments use separate circuit state. Save source before navigating away. See the [simulator guide](Guide.md) for that simulator's distinct five-qubit limits and a guide to the experiments.

For static hosting, copy only Workbench.html and Qubit Lab.html into the web root. Keep their filenames and set Workbench.html as the default document. This serves a saved compilation and the interactive browser simulator. Launch the local companion for fresh Qiskit runs and Blood Browser checks.



## Placement objectives and finite Pareto frontier

For an explicitly calibrated profile with the `weighted` layout, set `objective` to `gate-error` (default), `duration`, or `two-qubit`. All four Qiskit optimization levels compile the same finite set of identity, auto and distinct heuristic layouts with the configured seed. Gate-error priority ranks accumulated negative log-success, then estimated duration, then native two-qubit count, then depth. Duration priority ranks duration followed by loss, depth-independent two-qubit count, then depth. Two-qubit priority ranks two-qubit count, loss, duration, then depth. Full objective ties preserve enumeration order.

The JSON report exposes each calibrated candidate's `loss`, `ns`, `two`, `depth`, `pareto`, and the selected `objective`. A candidate is non-dominated if no other compiled candidate is no worse in loss, time and two-qubit gate count and strictly better in at least one. This is an exact comparison of the computed model floats, not physical measurements or proof over all placements. The offline bundled example predates the explicit objective fields; its frontier is computed from its saved positive scores/time/2Q counts.

### Sampled verification report

The `verification` object identifies `full-operator` versus `statevector-probes`. The latter records each deterministic probe's name, maximum complex amplitude error and validity, the shared-zero-input global phase alignment policy, supplemental estimated work and budget. `valid` requires the largest checked error to be strictly below 1e-8. The work estimate is a bounded arithmetic proxy, not measured runtime; on larger circuits fewer probes may be selected. The workbench explicitly labels the proof scope, and its report export retains the evidence. Earlier cached example reports remain interpretable as the saved full-operator or zero-input checks they originally contained.

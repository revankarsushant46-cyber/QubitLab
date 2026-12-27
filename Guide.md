# Qubit Lab

Open **Qubit Lab.html** directly for an offline simulator. For Blood Browser integration, follow the [local setup](README.md#run-locally) and keep the terminal open. Select Statevector in the top navigation. A green dot means the browser is connected. Press Ctrl+C in the terminal when finished.

## Visualize code

The Statevector page in the top navigation shows each basis amplitude after every gate. Select a disk to inspect its exact simulated value rounded for display. Its filled area encodes probability and its hand points along the complex phase. Relative phase determines interference. The slider or Play moves through the circuit one gate at a time. The sphere represents one reduced state, including its purity. The Z panel is the covariance of two Z measurements. Zero covariance in one basis does not establish independence in all bases.

Choose **OpenQASM 3** to edit, import or download a circuit. Use the OpenQASM 3.0 header, stdgates.inc and one indexed qubit register. The supported subset consists of h, x, y, z, s, t, rx, ry, rz and cx. Rotation parameters accept numeric radians or simple multiples and fractions of pi. A terminal whole-register measurement is interpreted as a request for the preceding state. Exports describe the unitary circuit alone. The editor does not implement dynamic control, arbitrary expressions, resets or custom gate declarations.

**Qiskit Python** generates a runnable Python script for the current circuit. The companion never executes pasted Python. **Verify with Qiskit** runs the local reference.py checker on the selected gate list and compares every complex amplitude at each step. Install the packages in requirements.txt for the compiler and checker. Set QUBIT_PYTHON if python is not on PATH. The supplied five-qubit examples contain the same circuit in both languages.

## Try these experiments

1. In **Circuit lab**, open the title menu, choose **Qubit rotation**, then select Ry and enter 90°. Predict the two outcomes. Run 64 shots, then 4,096 shots. In **Notebook**, choose **Compare runs**. Sampling fluctuates, even if the odds are exactly equal.
2. Open the circuit menu by clicking the circuit title. Pick **Phase interference**, then **Sweep**. Run in Blood Browser with seed 42. H converts the relative phase into a measurable change. Try changing the step size, then export the results as CSV.
3. Pick **Bell pair**. The dot for either individual qubit moves to the center because its local state is mixed. The joint probabilities are 50% for 00 and 50% for 11. Select **View amplitudes** to inspect phase.
4. In **Chip design**, load the GHZ example. The example replaces your current circuit. Disable and enable the q0–q2 coupler. A line needs eight physical CX operations with this swap-back route. A triangle needs two. Try the last challenge to build a two-CX circuit that works on the line.
5. In **Quantum keys**, choose a photon. Switch Bob’s basis and repeat the trial. See which bits survive sifting. The visible random bits are classroom examples only. This is a partial BB84 model with no real key generation.
6. Choose **Blood Browser → Simulator checks** for eight reference circuits. **Library → Collect with Blood Browser** requests IBM's public module index through Node and extracts titles and links from filtered paths in Blood Browser. Only library refresh and opening external readings require internet access.

## Model and scope

This is a local classical statevector simulator for up to five qubits and 24 sequential gates. As in Qiskit, the rightmost bit is q0. Gates act from left to right. Measurements are independent samples in the Z basis after fresh preparation. An angle sweep adds an angle-dependent offset to the base seed. The same complete experiment reproduces the same samples. Sampling uses a deterministic teaching generator. The local and Blood Browser engines execute the same simulator source. The separate reference checks compare with analytic results.

The chip model uses three bidirectional sites with fixed logical placement, a simple SWAP route, and equal independent CX fault probabilities. It estimates the chance of no CX faults, not circuit fidelity. It does not model pulses, real calibration, fabrication or QPU execution. The notebook retains the latest 16 runs in this browser origin when storage is available. A port change or a different browser may show a separate notebook. Use CSV for durable records.

## Moving the tool

The repository contains the app, Node companion, Python reference checker, example files and Windows launcher. It excludes third-party binaries. To run the companion elsewhere, install Node.js 20 or newer and the official Blood Browser CLI. Use the executable name blood-browser.exe on Windows or blood-browser on Linux/macOS in the app directory, add it to PATH, or set BLOOD_BROWSER to its absolute path. Run `node lab.cjs` and open the printed loopback URL. Windows uses an experimental x64 build with AVX2. The local service listens on 127.0.0.1, normally port 47855, with an ephemeral port if occupied. Do not expose the companion on the public internet.

Tested with Blood Browser 0.1.6 for Windows x64. Its release asset SHA-256 was 7fde21bf2425a8541c73ebbd0ca68e36da756fa88885c28c70aa65c5d022884b. The browser runs only app-generated markup in the companion. See [Blood Browser releases](https://github.com/context-dot-dev/blood-browser/releases) for other platforms.

For static hosting see the [workbench guide](Workbench.md#additional-views-and-static-hosting). The static simulator runs simulations, sweeps, challenges and the built-in readings. Both Qiskit verification and Blood Browser integration require the local companion. Nothing is deployed by the launcher.

## Further reading

- [IBM Quantum Learning on single systems](https://quantum.cloud.ibm.com/learning/en/courses/basics-of-quantum-information/single-systems/quantum-information)
- [IBM Quantum Learning on quantum key distribution](https://quantum.cloud.ibm.com/learning/en/modules/computer-science/quantum-key-distribution)
- [IBM Quantum Learning on physical connectivity](https://quantum.cloud.ibm.com/learning/en/courses/quantum-computing-in-practice/running-quantum-circuits)
- [Blood Browser documentation](https://github.com/context-dot-dev/blood-browser)




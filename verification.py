"""Input-sensitive verification for routed circuits with too many wires for full operators.

The caller supplies a circuit with physical wire order (no Qiskit layout metadata).
All sampled states use one common global phase fitted to the zero-input result.
"""
import math
import numpy as np
from qiskit.quantum_info import Statevector

PROBE_WORK_BUDGET = 64_000_000
PROBE_THRESHOLD = 1e-8
PROBE_NAMES = ('zero', 'alternating-basis', 'complex-product')

def mapped_indices(n, placement):
    """Index vector mapping logical little-endian computational basis to sites."""
    if len(placement) != n or sorted(placement) != list(range(n)):
        raise ValueError('Invalid physical permutation in verification.')
    logical = np.arange(1 << n, dtype=np.int64)
    physical = np.zeros_like(logical)
    for logical_wire, site in enumerate(placement):
        physical |= ((logical >> logical_wire) & 1) << int(site)
    return physical

def probe_input(n, name):
    if name in ('zero', 'alternating-basis'):
        index = 0 if name == 'zero' else sum(1 << q for q in range(0, n, 2))
        return Statevector.from_int(index, 1 << n).data
    if name != 'complex-product':
        raise ValueError('Unknown verification probe.')
    vec = np.array([1.+0.j])
    for q in range(n):  # tensor higher-index logical wires on the left
        p = (3 + q % 5) / 10
        angle = (q + 1) * math.pi / (n + 2)
        single = np.array([math.sqrt(1-p), math.sqrt(p)*np.exp(1j*angle)])
        vec = np.kron(single, vec)
    return vec

def verify_probes(logical, physical, initial, final, reference_cache=None, *,
                  supplemental_budget=PROBE_WORK_BUDGET):
    """Check zero input plus up to two deterministic independent input states.

    A conservative work estimate multiplies state size by the sum of logical
    and physical gate counts. Supplemental probes consume at most the explicit
    allowance per verification level. The base zero probe is always evaluated.
    The estimate is not a measured CPU limit and excludes fixed overhead.
    """
    n = logical.num_qubits
    if physical.num_qubits != n:
        raise ValueError('Mismatched logical and physical verification widths.')
    if not 1 <= n <= 16:
        raise ValueError('Verification supports one to sixteen wires.')
    if type(supplemental_budget) is not int or supplemental_budget < 0:
        raise ValueError('Verification budget must be a nonnegative integer.')
    work = (logical.size() + physical.size()) * (1 << n)
    count = min(3, 1 + supplemental_budget // max(work, 1))
    if work == 0:
        count = 3
    before = mapped_indices(n, initial)
    after = mapped_indices(n, final)
    cache = {} if reference_cache is None else reference_cache
    shared_phase = None
    reports = []
    for name in PROBE_NAMES[:count]:
        if name not in cache:
            source = probe_input(n, name)
            reference = Statevector(source).evolve(logical).data
            cache[name] = (source, reference)
        source, reference = cache[name]
        encoded = np.zeros_like(source)
        encoded[before] = source
        observed = Statevector(encoded).evolve(physical).data[after]
        if not np.isfinite(observed).all() or not np.isfinite(reference).all():
            raise ValueError('Nonfinite amplitudes in verification.')
        if shared_phase is None:
            shared_phase = np.exp(1j*np.angle(np.vdot(reference, observed)))
        error = float(np.max(np.abs(observed - reference * shared_phase)))
        reports.append(dict(name=name,error=error,valid=error < PROBE_THRESHOLD))
    return dict(method='statevector-probes',probes=reports,
                phase_alignment='shared-zero-input',
                work_estimate_per_supplemental_probe=work,
                supplemental_budget=supplemental_budget,
                supplemental_work_estimate=work*(count-1))

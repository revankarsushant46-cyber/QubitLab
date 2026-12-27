"""Local reference engine. No user-supplied source is executed."""
import json
import sys
import qiskit
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector


def reference(circuit):
    n = circuit['n']
    state = Statevector.from_int(0, 2 ** n)
    def pairs():
        return [[float(z.real), float(z.imag)] for z in state.data]
    frames = [pairs()]
    for name, t, arg in circuit['g']:
        op = QuantumCircuit(n)
        if name == "CX":
            op.cx(arg, t)
        elif name in ("Rx", "Ry", "Rz"):
            from math import radians
            getattr(op, name.lower())(radians(arg), t)
        elif name in ("H", "X", "Y", "Z", "S", "T"):
            getattr(op, name.lower())(t)
        else:
            raise ValueError("Unsupported operation")
        state = state.evolve(op)
        frames.append(pairs())
    return {"version": qiskit.__version__, "states": frames}


if __name__ == "__main__":
    print(json.dumps(reference(json.loads(sys.argv[1]))))


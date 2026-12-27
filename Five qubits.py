from math import pi
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from qiskit import qasm3

qc = QuantumCircuit(5)
qc.h(0)
qc.cx(0, 1)
qc.cx(1, 2)
qc.y(3)
qc.t(1)
qc.rz(-pi/2, 2)
qc.s(0)
qc.x(4)
qc.rx(-pi/3, 3)
qc.ry(pi/8, 0)
qc.z(4)
qc.cx(4, 1)

state = Statevector.from_instruction(qc)
print(state.to_dict())
print(qasm3.dumps(qc))
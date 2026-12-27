OPENQASM 3.0;
include "stdgates.inc";
qubit[5] q;

h q[0];
ry(pi/3) q[2];
cx q[0], q[4];
cx q[2], q[1];
rz(pi/4) q[4];
cx q[4], q[3];
cx q[1], q[0];
cx q[2], q[4];
sx q[1];

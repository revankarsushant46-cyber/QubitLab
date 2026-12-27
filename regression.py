import json,sys,math,base64,io
from pathlib import Path
root = Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from compile_circuit import analyze, qpy, qasm3, Operator, parse
spec=json.loads((root / 'example-job.json').read_text())
def checked(**change):
    job={**spec,**change}
    out=analyze(job)
    print(out['n'],job['topology'],job['basis'],job['layout'],[v['depth'] for v in out['variants']],max(v['error'] for v in out['variants']))
    for v in out['variants']:
        assert v['valid'],v['error']
        qc=qpy.load(io.BytesIO(base64.b64decode(v['qpy'])))[0]
        if out['n']<=7:
            assert Operator.from_circuit(qc).equiv(Operator(parse(job['source'])))
            assert Operator(qc).equiv(Operator(qasm3.loads(v['qasm'])))
        for row in v['ops']:
            if len(row['q'])==2:assert sorted(row['q']) in out['edges']
    return out
checked()
checked(topology='mesh',layout='auto',basis='cz')
checked(topology='ring',layout=[2,0,4,3,1])
checked(topology='grid')
checked(topology='custom',edges=[[0,1],[0,2],[0,3],[0,4]])
header='OPENQASM 3.0; include "stdgates.inc"; '
checked(source=header+'qubit[1] q; h q[0];')
checked(source=header+'qubit[8] q; h q[0]; cx q[0],q[7];',layout='auto')
checked(source=header+'qubit[16] q; h q[0]; cx q[0],q[15];',layout='fixed')
checked(source=header+'qubit[3] q; h q[0]; cp(pi/4) q[1],q[2]; ccx q[2],q[0],q[1];')
for s in [{'source':header+'qubit[6] q; h q[8];'},{'topology':'custom','edges':[[0,1]]},{'layout':[0,1,2,2,3]}]:
    try:analyze({**spec,**s})
    except ValueError:continue
    raise AssertionError(s)
print('Verified compiled QPY and physical QASM roundtrips, edge constraints and bad inputs.')

# Calibration-aware regression and provenance checks
cal = json.loads((root/'calibrated-job.json').read_text())
profile = json.loads((root/'IBM-Lima-2021.json').read_text())
assert cal['calibration']==profile
run = checked(**cal)
lookup={(gate,tuple(q)):(ns,e) for gate,q,ns,e in profile['instructions']}
assert lookup['cx',(4,3)][0]!=lookup['cx',(3,4)][0]
for v in run['variants']:
    assert v['score']>=max(t['score'] for t in v['candidates'])-1e-12
    assert any(t['label']=='Identity' for t in v['candidates'])
    product=1.
    for op in v['ops']:
        ns,e=lookup[op['g'],tuple(op['q'])]
        assert abs(op['ns']-ns)<1e-8 and abs(op['error']-e)<1e-12
        product*=1-e
    assert abs(product-v['score'])<1e-12
for field,invalid in [('sites',[0,0,1,2,3]),('instructions',profile['instructions'][:-9])]:
    try:analyze({**cal,'calibration':{**profile,field:invalid}})
    except ValueError:continue
    raise AssertionError(field)
print('Verified calibration, directional timings, score selection and validation.')


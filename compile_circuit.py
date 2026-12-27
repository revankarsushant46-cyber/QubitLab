"""Qiskit transpilation and trace worker. Reads one JSON job on stdin."""
import os, sys, json, re, math, hashlib, io, base64
os.environ['QISKIT_PARALLEL'] = 'FALSE'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np
import qiskit
from qiskit import qasm3, transpile, qpy
from qiskit.quantum_info import Operator, Statevector
from verification import verify_probes, PROBE_THRESHOLD

def require(condition, message):
    if not condition:
        raise ValueError(message)

def parse(src):
    require(isinstance(src,str) and 0<len(src)<=20000,'Expected at most 20,000 source characters.')
    program = re.sub(r'//[^\n]*','',src).strip()
    require(program.endswith(';'),'Missing final semicolon.')
    stmts = [s.strip() for s in program[:-1].split(';')]
    require(len(stmts)>=3 and re.fullmatch(r'OPENQASM\s+3(?:\.0)?',stmts[0]),'Use OPENQASM 3.0; as the first statement.')
    require(re.fullmatch(r'include\s+"stdgates\.inc"',stmts[1]),'Use only include "stdgates.inc"; after the header.')
    reg = re.fullmatch(r'qubit\s*\[\s*(\d{1,2})\s*\]\s+([A-Za-z_]\w*)',stmts[2],re.ASCII)
    require(reg and 1<=int(reg[1])<=16,'Declare one register of 1 to 16 qubits after the include.')
    n,name = int(reg[1]),reg[2]
    require(len(stmts)<=515,'The compiler accepts at most 512 instructions.')
    allowed = 'id x y z h sx s sdg t tdg p rx ry rz cx cy cz ch swap ccx cswap cp crx cry crz cu'.split()
    for pos,st in enumerate(stmts[3:],4):
        bad=f'Statement {pos}: '
        op=re.fullmatch(r'([A-Za-z]+)\s*(?:\(([^()]{1,140})\))?\s+(.+)',st,re.S)
        require(op and op[1] in allowed,bad+'expected a supported unitary gate with indexed wires. Remove measures, barriers and custom definitions.')
        if op[2]:
            for a in op[2].split(','):
                require(re.fullmatch(r'\s*[+-]?\s*(?:pi|(?:\d{1,8}(?:\.\d{0,16})?|\.\d{1,16})(?:[eE][+-]?\d{1,2})?)(?:\s*[*/]\s*(?:pi|\d{1,8}(?:\.\d{0,16})?)){0,3}\s*',a),bad+'expected angles in radians such as pi/4 or -0.2.')
        qs=op[3].split(',')
        require(1<=len(qs)<=3,bad+'expected one to three indexed operands.')
        for wire in qs:
            m=re.fullmatch(re.escape(name)+r'\s*\[\s*(\d{1,2})\s*\]',wire.strip())
            require(m and int(m[1])<n,bad+'wire outside the register or missing index.')
    try:
        qc=qasm3.loads(program)
    except Exception as exc:
        raise ValueError('OpenQASM import: '+str(exc)[:320]) from exc
    require(all(math.isfinite(float(v)) for o in qc.data for v in o.operation.params),'Angles must be finite.')
    return qc

def target(n,spec):
    topo=spec['topology']
    pairs=[[i,i+1] for i in range(n-1)]
    if topo=='ring' and n>2:
        pairs.append([n-1,0])
    if topo=='mesh':
        pairs=[[i,j] for i in range(n) for j in range(i+1,n)]
    if topo=='grid':
        w=math.ceil(math.sqrt(n))
        pairs=[[i,j] for i in range(n) for j in (i+1,i+w) if j<n and (j==i+w or j%w)]
    if topo=='custom':
        pairs=spec.get('edges',[])
    require(topo in ['line','ring','mesh','grid','custom'],'Unknown topology.')
    require(isinstance(pairs,list) and len(pairs)<=120,'Invalid coupling map.')
    for pair in pairs:
        require(isinstance(pair,list) and len(pair)==2 and all(type(x)==int and 0<=x<n for x in pair) and pair[0]!=pair[1],'Invalid edge. Use two distinct site indices per pair, starting at 0.')
    edges=sorted(set(tuple(sorted(x)) for x in pairs))
    seen={0}
    for _ in range(n):
        for a,b in edges:
            if a in seen or b in seen:
                seen.update((a,b))
    require(len(seen)==n,'Disconnected chip. Connect all sites before compiling.')
    return [list(e) for e in edges]

def summarize(qc,clock,lookup=None):
    n=qc.num_qubits
    levels=[0]*n
    finish=[0.0]*n
    last=[None]*n
    ops=[]
    uses={}
    for inst in qc.data:
        kind=inst.operation.name
        sites=[qc.find_bit(q).index for q in inst.qubits]
        col=max(levels[q] for q in sites)
        q=max(sites,key=lambda k:finish[k])
        start=finish[q]
        dur=0 if kind=='rz' else clock[0 if len(sites)==1 else 1]
        err=None
        if lookup is not None:
            dur,err=lookup[kind,tuple(sites)]
        ops.append(dict(error=err,g=kind,q=sites,a=[float(v) for v in inst.operation.params],d=col,t=start,ns=dur,prev=last[q]))
        if len(sites)==2:
            link='-'.join(map(str,sorted(sites)))
            uses[link]=uses.get(link,0)+1
        for j in sites:
            levels[j]=col+1
            finish[j]=start+dur
            last[j]=len(ops)-1
    idx=last[max(range(n),key=finish.__getitem__)]
    while idx is not None:
        ops[idx]['critical']=True
        idx=ops[idx]['prev']
    return dict(ops=ops,depth=qc.depth(),gates=qc.size(),two=sum(uses.values()),
                twoDepth=qc.depth(filter_function=lambda i:len(i.qubits)==2),
                ns=max(finish),uses=uses,phase=float(qc.global_phase),hist=dict(qc.count_ops()))

def snapshot(qc,at):
    state=Statevector.from_int(0,2**qc.num_qubits)
    for inst in qc.data[:at]:
        state=state.evolve(inst.operation,qargs=[qc.find_bit(q).index for q in inst.qubits])
    vec=state.data
    probs=abs(vec)**2
    ids=np.flatnonzero(probs>1e-15)
    ids=ids[np.argsort(-probs[ids],kind='stable')]
    top=[[int(j),float(vec[j].real),float(vec[j].imag)] for j in ids[:64]]
    local=[]
    for i in range(qc.num_qubits):
        mat=np.moveaxis(vec.reshape([2]*qc.num_qubits),qc.num_qubits-i-1,0).reshape(2,-1)
        rho=mat@mat.conj().T
        xyz=[2*rho[1,0].real,2*rho[1,0].imag,(rho[0,0]-rho[1,1]).real]
        vals=np.linalg.eigvalsh(rho)
        entropy=-sum(p*math.log2(p) for p in vals if p>1e-14)
        local.append([float(x) for x in xyz]+[max(0,float(entropy))])
    return dict(at=at,top=top,nonzero=len(ids),local=local)

def analyze(spec):
    src=spec['source']
    qc=parse(src)
    n=qc.num_qubits
    if 'at' in spec:
        at=spec['at']
        require(type(at)==int and 0<=at<=qc.size(),'Snapshot index out of range.')
        return snapshot(qc,at)
    profile=spec.get('calibration')
    objective=spec.get('objective','gate-error')
    require(isinstance(objective,str) and objective in ('gate-error','duration','two-qubit'),'Unknown placement objective.')
    require(objective=='gate-error' or (profile is not None and spec.get('layout')=='weighted'),'Alternate objectives require calibrated placement search.')
    lookup=None
    if profile is not None:
        from calibration import build_target, candidate_layouts, score, rank_layout_trials
        device,lookup,cal_edges=build_target(profile,n,spec.get('basis'))
        edges=target(n,{'topology':'custom','edges':cal_edges})
    else:
        edges=target(n,spec)
    seed=spec['seed']
    require(type(seed)==int and 0<=seed<=2147483647,'Seed must be an integer between 0 and 2147483647.')
    layout=spec['layout']
    require(layout in ['fixed','auto'] or (profile is not None and layout=='weighted') or isinstance(layout,list) and all(type(i)==int for i in layout) and sorted(layout)==list(range(n)),'Layout must be a permutation of all site indices.')
    basis=spec['basis']
    require(basis in ['cx','cz'],'Choose CX or CZ.')
    clock=spec['clock']
    require(isinstance(clock,list) and len(clock)==2 and all(type(x) in (float,int) and 0<x<=100000 for x in clock),'Enter two positive gate durations, up to 100000 ns.')
    cmap=[x for e in edges for x in [e,e[::-1]]]
    out=dict(qiskit=qiskit.__version__,n=n,edges=edges,logical=summarize(qc,clock),variants=[],
             digest=hashlib.sha256(src.encode('utf8')).hexdigest(),snap=snapshot(qc,qc.size()))
    full=n<=7
    ref=Operator(qc).data if full else None
    probe_refs={}
    options={'target':device} if lookup else {'basis_gates':['rz','sx','x',basis],'coupling_map':cmap or None}
    if layout=='weighted':
        candidates=candidate_layouts(qc,lookup,seed)
    else:
        candidates=[('Qiskit auto' if layout=='auto' else 'Identity' if layout=='fixed' else 'Custom',
                     None if layout=='auto' else list(range(n)) if layout=='fixed' else layout)]
    for level in range(4):
        trials=[]
        for label,placement in candidates:
            phys=transpile(qc,**options,initial_layout=placement if n>1 else None,
                optimization_level=level,seed_transpiler=seed,num_processes=1,qubits_initially_zero=False)
            if phys.size()>4000 and len(candidates)>1:
                continue
            loss,elapsed=score(phys,lookup) if lookup else (0,0)
            trials.append(dict(loss=loss,ns=elapsed,depth=phys.depth(),label=label,phys=phys,
                               two=sum(len(i.qubits)==2 for i in phys.data)))
        require(trials,'No candidate met the 4000-operation limit.')
        best,frontier=rank_layout_trials(trials,objective) if lookup else (0,[0])
        trial=trials[best]
        loss,elapsed,winner,phys=trial['loss'],trial['ns'],trial['label'],trial['phys']
        require(phys.size()<=4000,'Routed circuit exceeds 4000 instructions. Reduce circuit size or increase connectivity.')
        data=summarize(phys,clock,lookup)
        if lookup:
            data.update(score=math.exp(-loss),winner=winner,objective=objective,candidates=[
                dict(label=row['label'],score=math.exp(-row['loss']),loss=row['loss'],ns=row['ns'],
                     depth=row['depth'],two=row['two'],pareto=i in frontier,
                     initial=row['phys'].layout.initial_index_layout() if row['phys'].layout else list(range(n)))
                for i,row in enumerate(trials)])
        init=phys.layout.initial_index_layout() if phys.layout else list(range(n))
        final=phys.layout.final_index_layout() if phys.layout else list(range(n))
        require(all(sorted(x['q']) in edges for x in data['ops'] if len(x['q'])==2),'Transpiler emitted a nonlocal operation.')
        physical=qc.__class__(n)
        physical.compose(phys,inplace=True)
        if full:
            vec=Operator.from_circuit(phys).data
            overlap=np.vdot(ref,vec)
            diff=float(np.max(abs(vec-ref*np.exp(1j*np.angle(overlap)))))
            verification=dict(method='full-operator',phase_alignment='operator')
        else:
            verification=verify_probes(qc,physical,init,final,probe_refs)
            diff=max(p['error'] for p in verification['probes'])
        buf=io.BytesIO()
        qpy.dump(phys,buf)
        data.update(level=level,initial=init,final=final,error=diff,full=full,
                    valid=diff<PROBE_THRESHOLD,verification=verification,qasm=qasm3.dumps(physical),qpy=base64.b64encode(buf.getvalue()).decode('ascii'))
        out['variants'].append(data)
    return out

if __name__=='__main__':
    try:
        print(json.dumps(analyze(json.load(sys.stdin)),allow_nan=False,separators=(',',':')))
    except Exception as exc:
        print(json.dumps({'error':str(exc)[:400] or type(exc).__name__}))


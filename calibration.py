"""Validate selected hardware properties and score native Qiskit circuits."""
import math
import random
from qiskit.transpiler import Target, InstructionProperties
from qiskit.circuit import Parameter
from qiskit.circuit.library import XGate, SXGate, RZGate, CXGate, CZGate

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def build_target(profile, n, basis):
    check(isinstance(profile,dict) and profile.get('basis')==basis,'Calibration and native basis must match.')
    sites=profile.get('sites')
    check(isinstance(sites,list) and len(sites)==n and all(type(i)==int and 0<=i<100000 for i in sites) and len(set(sites))==n,
          f'Choose exactly {n} distinct hardware sites for this circuit.')
    index={p:i for i,p in enumerate(sites)}
    group={g:{} for g in ('x','sx','rz',basis)}
    lookup={}
    pairs=set()
    for record in profile.get('instructions',[]):
        check(isinstance(record,list) and len(record)==4,'Each calibration row needs gate, sites, duration in ns and error.')
        gate,ids,ns,error=record
        check(gate in group and isinstance(ids,list) and len(ids)==(2 if gate==basis else 1)
              and all(type(p)==int and p in index for p in ids) and len(set(ids))==len(ids),'Bad gate name or site indices in profile.')
        check(type(ns) in (int,float) and 0<=ns<=1e7 and (gate=='rz' or ns>0),'Missing or invalid gate duration.')
        check(type(error) in (int,float) and 0<=error<1,'Gate error must be a fraction in [0,1).')
        q=tuple(index[i] for i in ids)
        check(q not in group[gate],f'Duplicate {gate} calibration for {ids}.')
        group[gate][q]=InstructionProperties(duration=ns*1e-9,error=error)
        lookup[gate,q]=(ns,error)
        if len(q)==2:
            pairs.add(tuple(sorted(q)))
    target=Target(num_qubits=n)
    mapping={'rz':RZGate(Parameter('theta')),'x':XGate(),'sx':SXGate(),'cx':CXGate(),'cz':CZGate()}
    for g,props in group.items():
        if g!=basis:
            check(len(props)==n,f'Need a {g} calibration on every selected site.')
        if props:
            target.add_instruction(mapping[g],props)
    if n>1:
        check(pairs,'No calibrated native couplers between the selected sites.')
    return target,lookup,[list(e) for e in sorted(pairs)]

def candidate_layouts(qc, lookup, seed):
    """Seed placement search with communication distance and local error estimates."""
    n=qc.num_qubits
    dist=[[0. if i==j else math.inf for j in range(n)] for i in range(n)]
    for (gate,q),(_,err) in lookup.items():
        if len(q)==2:
            i,j=q
            dist[i][j]=min(dist[i][j],-math.log1p(-err)+1e-5)
    for i in range(n):
        for j in range(n):
            if not math.isfinite(dist[i][j]):
                dist[i][j]=dist[j][i]*1.05
    for k in range(n):
        for i in range(n):
            for j in range(n):
                dist[i][j]=min(dist[i][j],dist[i][k]+dist[k][j])
    motions={}
    singles=[0]*n
    for ins in qc.data:
        sites=[qc.find_bit(q).index for q in ins.qubits]
        if len(sites)==1 and ins.operation.name!='rz':
            singles[sites[0]]+=1
        for i,a in enumerate(sites):
            for b in sites[i+1:]:
                motions[a,b]=motions.get((a,b),0)+1
    def cost(l):
        return sum(w*dist[l[a]][l[b]] for (a,b),w in motions.items())+sum(
            singles[q]*lookup['sx',(p,)][1] for q,p in enumerate(l))
    rng=random.Random(seed)
    base=list(range(n))
    choices={tuple(base):'Identity'}
    for attempt in range(3):
        layout=base.copy()
        if attempt:
            rng.shuffle(layout)
        score=cost(layout)
        for _ in range(n):
            best=None
            for i in range(n):
                for j in range(i+1,n):
                    layout[i],layout[j]=layout[j],layout[i]
                    test=cost(layout)
                    if test<score-1e-14:
                        best=(i,j)
                        score=test
                    layout[i],layout[j]=layout[j],layout[i]
            if best is None:
                break
            i,j=best
            layout[i],layout[j]=layout[j],layout[i]
        choices.setdefault(tuple(layout),'Weighted '+str(attempt+1))
    return [('Qiskit auto',None)]+[(label,list(q)) for q,label in choices.items()]

def score(phys, lookup):
    """Accumulate a ranking proxy. No claim of measured device performance."""
    loss=0.
    free=[0.]*phys.num_qubits
    for inst in phys.data:
        qs=tuple(phys.find_bit(q).index for q in inst.qubits)
        record=lookup.get((inst.operation.name,qs))
        check(record is not None,'Transpiler produced an instruction outside the calibrated target.')
        duration,error=record
        end=max(free[q] for q in qs)+duration
        for q in qs:
            free[q]=end
        loss-=math.log1p(-error)
    return loss,max(free)


# Rank only the layouts that were actually compiled, never the unsearched space.
OBJECTIVES = {
    'gate-error': lambda row: (row['loss'], row['ns'], row['two'], row['depth']),
    'duration': lambda row: (row['ns'], row['loss'], row['two'], row['depth']),
    'two-qubit': lambda row: (row['two'], row['loss'], row['ns'], row['depth']),
}

def rank_layout_trials(rows, objective):
    """Return winning index and non-dominated indices over (loss, latency, 2Q).
    Stable input order resolves exact ties. Loss is -log(success), avoiding
    saturation when the probability product underflows on long circuits.
    """
    check(isinstance(objective, str) and objective in OBJECTIVES, 'Unknown placement objective.')
    check(bool(rows), 'No compiled placement candidates.')
    metrics = [(r['loss'], r['ns'], r['two']) for r in rows]
    frontier = [i for i, m in enumerate(metrics)
                if not any(all(a <= b for a, b in zip(other, m))
                           and any(a < b for a, b in zip(other, m))
                           for j, other in enumerate(metrics) if j != i)]
    return min(range(len(rows)), key=lambda i: OBJECTIVES[objective](rows[i])), frontier

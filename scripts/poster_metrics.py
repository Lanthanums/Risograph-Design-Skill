"""Read-only measurements used by planning and saved-slide review."""
from evidence_metrics import assess as measure, edge_void, union_area


def voids(p,objects=None):
    x,y,x1,y1=p['canvas']['safe'];H=p['canvas']['height'];intervals=[]
    for o in objects or p['objects']:
        if o.get('duplicate_of') or o.get('layer')=='surface' or o['role'] in ('structure','navigation'):continue
        if o['kind']=='text' or o['role'] in ('graphic','data','relation'):
            r=o['rect']
            if r[2]>x and r[0]<x1:intervals.append((max(y,r[1]),min(y1,r[3])))
    if p.get('version') in ('3.6','3.7','3.8') and intervals:
        y1=min(y1,max(v[1] for v in intervals));y=max(y,min(v[0] for v in intervals))
    intervals.sort();gaps=[];end=y
    for a,b in intervals+[(y1,y1)]:
        if a>end and a>H*.2 and end<H*.85 and a-end>H*.08:
            r=[x,end,x1,a]
            intentional=any(v['rect'][1]<=end+1 and v['rect'][3]>=a-1 for v in p.get('intentional_voids',[]))
            gaps.append(dict(rect=r,share=round((a-end)/H,4),intentional=intentional))
        end=max(end,b)
    return gaps

def validate_reading(p):
    by={o['id']:o for o in p['objects']};nodes=p['reading_order'];errors=[]
    if [n['order'] for n in nodes]!=list(range(1,len(nodes)+1)):errors.append('Reading order indices are not sequential')
    expected=set(p.get('reading_graph',{}).get('node_ids',[]))
    if {n['region'] for n in nodes}!=expected:errors.append('Reading order misses a region')
    last=(-1,-1,-1)
    for n in nodes:
        members=[by[k] for k in n['objects'] if k in by]
        if not members:errors.append('Missing reading node '+n['region']);continue
        actual_y=min(o['rect'][1] for o in members);actual_x=min(o['rect'][0] for o in members)
        key=(n['band'],n['column'],actual_y)
        if key<last:errors.append('Reading order geometry inversion at '+n['region'])
        if n['band']==2 and abs(actual_x-n['x'])>2:errors.append('Reading column moved at '+n['region'])
        last=key
    edge_pairs=[[a['region'],b['region']] for a,b in zip(nodes,nodes[1:])]
    if p.get('reading_graph',{}).get('edges')!=edge_pairs:errors.append('Reading order graph edges differ')
    return errors

def assess(p):
    from poster_harmony import internal_void
    from auto_garnish import assess as element_assess
    return measure(p, empty=internal_void(p), elements=element_assess(p))

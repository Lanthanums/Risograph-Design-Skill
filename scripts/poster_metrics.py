"""Read-only measurements used by planning and saved-slide review."""
import math

from evidence_scale import scale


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

def union_area(rects):
    xs=sorted({r[i] for r in rects for i in (0,2)});area=0
    for x,x1 in zip(xs,xs[1:]):
        intervals=sorted((r[1],r[3]) for r in rects if r[0]<x1 and r[2]>x)
        end=-math.inf
        for y,y1 in intervals:
            area+=(x1-x)*max(0,y1-max(y,end));end=max(end,y1)
    return area

def assess(p):
    objects=p['objects'];page=p['canvas']['width']*p['canvas']['height'];body=p['scale_ladder']['body']
    # Bounds union is an explicitly named proxy, not filled-pixel coverage.
    visual=[o['rect'] for o in objects if o['kind']!='text' and o['role'] in ('data','relation') and not o.get('micro')]
    modules=[m for m in p.get('module_metrics',[]) if m['level']==2]
    metadata=[o for o in objects if o['kind']=='text' and o['role']=='meta']
    stats=[o['fit']['size']/body for o in objects if o['kind']=='text' and o.get('stat_tile')]
    levels=len({round(o['fit']['size']/5)*5 for o in objects if o['kind']=='text'})
    from poster_harmony import internal_void
    empty=internal_void(p);fails=[];warnings=[]
    if levels<3:fails.append('hierarchy requires at least 3 type levels')
    if body<18:fails.append('infographic body below 18pt')
    if stats and min(stats)<4:fails.append('stat tile numerals must be at least 4x body')
    metadata_weight=union_area([o['rect'] for o in metadata])/page
    if metadata_weight>.12:warnings.append('Metadata occupies over 12% of page; condense only in adapt mode or choose a larger canvas')
    if empty['share']>.08:fails.append('Internal empty rectangle exceeds 8%; change geometry/module weight')
    ratio=union_area(visual)/page
    policy=p.get('evidence_policy',scale(p.get('evidence',{}).get('level',0)))
    if not policy['presence_target'][0]<=ratio<=policy['presence_target'][1]:warnings.append(f'evidence_presence bounds={ratio:.3f} outside calibrated {policy["presence_target"]}')
    text_only=sum(m['text_only'] for m in modules)/max(1,len(modules))
    if text_only>policy['text_fraction'] and not p.get('evidence',{}).get('legacy'):fails.append('text-only module ratio exceeds evidence-scaled allowance')
    from auto_garnish import assess as element_assess
    elements=element_assess(p);fails.extend(elements['fails']);warnings.extend(elements['warnings'])
    edge=edge_void(p)
    (warnings if p.get('version')!='3.8' or p.get('evidence',{}).get('legacy') else fails).extend(edge['fails'])
    return dict(visual_area_ratio=round(ratio,4),evidence_presence=dict(bounds_proxy=round(ratio,4),target=policy['presence_target'],raster_ink=None),evidence_level=policy['level'],visual_area_method='union of semantic non-text object bounds; excludes substrate, card backs and garnish; not ink pixels',
                text_only_module_ratio=text_only,hierarchy_levels=levels,stat_numeral_ratio=stats,
                metadata_weight=round(metadata_weight,4),
                internal_void=empty,edge_void=edge,**{k:v for k,v in elements.items() if k not in ('fails','warnings')},fails=fails,warnings=warnings)

def edge_void(p):
    W=p['canvas']['width'];H=p['canvas']['height'];rects=[];body_rects=[]
    for o in p['objects']:
        if o.get('micro') or o.get('duplicate_of') or o.get('layer')=='surface':continue
        if o['kind']=='text':
            r=list(o['rect']);r[2]=r[0]+min(r[2]-r[0],o['fit']['width']);rects.append(r)
            if o.get('role') not in ('meta','navigation'):body_rects.append(r)
        elif o.get('role') in ('data','relation'):rects.append(o['rect']);body_rects.append(o['rect'])
    if not rects:return dict(fails=['edge_void: no source content'],bottom_unused=1)
    edges=dict(left=min(r[0] for r in rects)/W,top=min(r[1] for r in rects)/H,right=(W-max(r[2] for r in rects))/W,bottom=(H-max(r[3] for r in rects))/H)
    bottom=max(0,(p['canvas']['safe'][3]-max((r[3] for r in body_rects),default=0))/H)
    limit=p.get('evidence_policy',scale(0))['edge_limit'];fails=[]
    for k,v in edges.items():
        if v>limit:fails.append(f'edge_void: {k} {v:.3f} exceeds {limit:.3f}')
    if bottom>limit:fails.append(f'edge_void: continuous unused lower content interval {bottom:.3f} exceeds {limit:.3f}')
    return dict(**edges,bottom_unused=bottom,limit=limit,fails=fails,method='source text visible width and semantic forms; substrate/garnish excluded; footer cannot hide lower content void')

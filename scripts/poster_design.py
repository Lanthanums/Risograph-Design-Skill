"""Shared poster vocabulary, source roles and art direction primitives."""
import hashlib
import json

import typefit as tf

ROLES=('hook','hero_stat','parallel_set','argument','cta','facts','source','meta')

ARCHETYPES = {
    'type-hero': {'ratio': 5.5, 'hero_share': .34, 'decor_cap': .18},
    'numeral-hero': {'ratio': 9, 'hero_share': .30, 'decor_cap': .22},
    'diagram-hero': {'ratio': 4, 'hero_share': .32, 'decor_cap': .25},
    'banded': {'ratio': 5, 'hero_share': .32, 'decor_cap': .40},
    'staggered-modules': {'ratio': 4.5, 'hero_share': .28, 'decor_cap': .20},
    'statement': {'ratio': 4.8, 'hero_share': .40, 'decor_cap': .22},
}
INKS = {
    'cobalt-vermilion': {'main':['25488A','CA553D'],'accent':'F2BD4C','paper':'F5EEDD','body':'20252D'},
    'plum-ochre': {'main':['65385C','AA7135'],'accent':'C6D958','paper':'F4EEE4','body':'29232A'},
    'teal-coral': {'main':['166267','B94E61'],'accent':'EECF62','paper':'F0EFE1','body':'172E31'},
}

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def rgb(h):
    return tuple(int(h.lstrip('#')[i:i+2],16) for i in (0,2,4))

def multiply(a,b):
    return ''.join(f'{round(x*y/255):02X}' for x,y in zip(rgb(a),rgb(b)))

def contrast(a,b):
    def lum(h):
        v=[x/255 for x in rgb(h)]
        v=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in v]
        return sum(x*y for x,y in zip(v,(.2126,.7152,.0722)))
    lo,hi=sorted((lum(a),lum(b)))
    return (hi+.05)/(lo+.05)

def foreground(bg,inks):
    return max((inks['paper'],inks['body']),key=lambda c:contrast(c,bg))

def content_roles(content, overrides=None):
    """Leaf text and exact source paths; no paraphrasing or number inference."""
    result=[]
    def add(path,value,role,group=None):
        if value is None or str(value)=='':return
        result.append({'id':path,'source':path,'text':tf.source_text(value),'role':role,**({'group':group} if group else {})})
    for key in ('title','subtitle','body','cta','footer','date','venue','attribution'):
        role={'title':'hook','subtitle':'meta','body':'argument','cta':'cta','footer':'source','date':'facts','venue':'facts','attribution':'source'}[key]
        add(key,content.get(key),role,'event-facts' if key in ('date','venue') else None)
    for key,role,fields in (('key_number','hero_stat',('value','label')),('quote','hook',('text','attribution'))):
        raw=content.get(key)
        if isinstance(raw,dict):
            for field in fields:add(key+'.'+field,raw.get(field),'source' if field=='attribution' else role,key)
        else:add(key,raw,role,key)
    for key in ('blocks','data','process','comparison'):
        for i,row in enumerate(content.get(key,[])):
            if isinstance(row,dict):
                for field in (('value','label') if key=='data' else ('title','label','text','value')):
                    if field in row:add(f'{key}.{i}.{field}',row[field],'parallel_set' if key!='data' else 'facts',f'{key}.{i}')
            else:add(f'{key}.{i}',row,'parallel_set',f'{key}.{i}')
    raw=content.get('metadata')
    if isinstance(raw,dict):
        for k,v in raw.items():add('metadata.'+k,k+': '+str(v),'meta','metadata')
    elif isinstance(raw,list):
        for i,v in enumerate(raw):add(f'metadata.{i}',v,'meta','metadata')
    else:add('metadata',raw,'meta')
    chart=content.get('chart')
    if chart:
        add('chart.title',chart.get('title'),'facts','chart')
        add('chart.unit',chart.get('unit'),'facts','chart')
        for i,row in enumerate(chart['items']):
            add(f'chart.items.{i}.label',row['label'],'facts','chart')
            add(f'chart.items.{i}.value',row['value'],'hero_stat','chart')
    for path,role in (overrides or {}).items():
        if role not in ROLES:raise ValueError('Unknown semantic role '+str(role))
        found=[r for r in result if r['source']==path]
        if not found:raise ValueError('Role override has no source: '+path)
        found[0]['role']=role
    return result

def select_archetype(content,roles,density):
    if content.get('key_number'):return 'numeral-hero','explicit supplied number with its qualifier'
    if content.get('process') or content.get('chart'):return 'diagram-hero','explicit supplied relationship'
    if content.get('quote') and density=='sparse':return 'statement','supplied quotation dominates sparse content'
    if len(content.get('blocks',[]))>=3:return 'staggered-modules','parallel modules need a shared grid'
    if content.get('date') or content.get('venue'):return 'banded','event facts benefit from distinct information bands'
    return 'type-hero','title is the strongest supplied anchor'

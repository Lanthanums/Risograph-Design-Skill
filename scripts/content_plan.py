"""Shared Stage 0: source inventory, coverage ledger, lint and deterministic conversion.

No model/network calls. --from-spec is a lossless migration scaffold, not a semantic
summarizer. Author adapted modules explicitly; every source atom remains in the ledger.
"""
import argparse
import copy
import json
import re
from pathlib import Path

import plan_ledger as ledger
from plan_ledger import TYPES, VISUALS, NUMBERS, digest, words, leafs, inventory, module_basis

from source_evidence import choose_form


def text(value):
    return ledger.text(value)


def scaffold(spec, target='poster', copy_mode='verbatim'):
    purpose = 'standalone reading' if target == 'poster' else 'accompany a talk'
    return ledger.scaffold(spec, target, copy_mode, purpose=purpose)


def _validate_evidence(module, plan, profile):
    from source_profile import validate_module
    return validate_module(module, profile)


def lint(plan):
    result = ledger.lint(plan, text=text, evidence_for=evidence_for, validate_evidence=_validate_evidence)
    if 'evidence' not in result:
        return result
    errors, warnings = result['errors'], result['warnings']
    policy, evidence = result['policy'], result['evidence']
    modern = 'evidence' in plan
    l2 = [m for m in plan['modules'] if m.get('level') == 2]
    if plan.get('mode','infographic')=='infographic' and plan.get('target','poster')=='poster':
        low,high=policy['l2_range']
        if not low<=len(l2)<=high:(errors if modern else warnings).append(f'infographic requires {low}..{high} L2 modules at evidence={evidence["level"]:.3f}')
        if words(plan['thesis'])>policy['thesis_words']:(errors if modern else warnings).append('thesis exceeds evidence-scaled budget')
        for m in l2:
            if words(text(m))>policy['module_words']:(errors if modern else warnings).append(m['id']+': exceeds evidence-scaled L2 budget')
        from source_profile import TEXT_FORMS
        ratio=sum((m.get('visual') or (choose_form(m,evidence['profile']) if modern else VISUALS.get(m.get('info_type'),'text'))) in TEXT_FORMS for m in l2)/max(1,len(l2))
        if ratio>policy['text_fraction']:(errors if modern else warnings).append('text-only L2 ratio exceeds evidence-scaled allowance')
        count=words('\n'.join(text(m) for m in plan['modules'] if m.get('level')!=4))
        if not policy['word_budget'][0]<=count<=policy['word_budget'][1]:warnings.append(f'copy budget {count} words outside evidence-scaled {policy["word_budget"]}; preflight decides fit; do not pad copy')
        if sum(m.get('level')==1 for m in plan['modules'])>2:errors.append('L1 maximum is title + hero')
        if sum(m.get('level')==3 for m in plan['modules'])>8:errors.append('L3 maximum is 8 supporting modules')
    result['ok'] = not errors
    return result


def evidence_for(plan):
    from source_profile import profile
    atoms=inventory(plan['source']);prof=profile(atoms)
    # The source parser reads wording only. A relation the outline declares is
    # recorded on the atom's evidence here, marked as declared.
    declared={a['id']:a['relations'] for a in atoms if a.get('relations')}
    for row in prof['atoms']:
        for kind in declared.get(row['atom'],()):
            if not any(t['kind']==kind for t in row['evidence']):
                row['evidence'].append(dict(kind=kind,strength=.8,declared='outline structure',provenance=dict(atom=row['atom'],start=0,end=len(row['text']),quote=row['text'])))
    return ledger.evidence_level(plan, prof)


def annotate(plan):
    return ledger.annotate(plan, text=text, evidence_for=evidence_for)


def to_spec(plan):
    if plan.get('target') == 'deck':
        from deck_content_plan import to_spec as compile_deck
        return compile_deck(plan)
    result=lint(plan)
    if not result['ok']:raise ValueError('\n'.join(result['errors']))
    if plan.get('mode')=='editorial':
        spec=copy.deepcopy(plan['source'])
        if plan.get('target')=='poster':spec['mode']='editorial'
    else:
        content={'title':plan['thesis'],'modules':copy.deepcopy(plan['modules'])}
        for module in content['modules']:
            from source_profile import choose_form
            module.setdefault('visual',choose_form(module,result['evidence']['profile']) if 'evidence' in plan else VISUALS.get(module.get('info_type'),'text'))
            module['evidence_basis']=module_basis(module,result['evidence']['profile'])
            if module.get('group'):module['keep_together']=True
        spec=dict(artifact='poster',mode='infographic',content=content,canvas=copy.deepcopy(plan.get('canvas',{'preset':'a3_portrait'})),
                  meta=copy.deepcopy(plan.get('meta',{})),art_direction=copy.deepcopy(plan.get('art_direction',{})))
        spec['art_direction'].setdefault('archetype','auto')
        spec['art_direction'].setdefault('columns',2 if len(plan['modules'])>3 else 1)
        spec['art_direction'].setdefault('skeleton','bands')
    spec['content_plan']=dict(plan_sha256=digest(plan),source_sha256=plan['source_sha256'],
                              output_sha256=digest(spec.get('content',spec.get('pages'))))
    spec['evidence']=result['evidence']
    spec['evidence']['legacy']='evidence' not in plan
    if spec.get('mode') == 'infographic' and plan.get('target', 'poster') == 'poster':
        from evidence_scale import scale
        direction = spec['art_direction']
        if spec.get('meta', {}).get('lang') == 'en' and 'element_density' not in direction:
            direction.setdefault('ornament', 'focused')
        direction.setdefault('element_density', scale(result['evidence']['level'])['element_density'])
    return spec

def deck_outline(plan):
    """Compatibility alias for callers of the original unified compiler."""
    from deck_content_plan import deck_outline as compile_outline
    return compile_outline(plan)


def save(plan, path):
    ledger.save(plan, path, text=text)


def gate(spec,plan_path,skip=False,source_path=None):
    if skip:return dict(skipped=True,reason='explicit --skip-plan compatibility escape')
    import sys,os,shlex
    def command(*args):
        parts=[sys.executable,str(Path(__file__).resolve()),*map(str,args)]
        return '& '+' '.join("'"+s.replace("'","''")+"'" for s in parts) if os.name=='nt' else shlex.join(parts)
    repair=command('--from-spec',source_path or 'INPUT.json','--target','deck' if 'pages' in spec else 'poster','--out','content-plan.json','--to-spec','planned-spec.json')
    if not plan_path:raise ValueError('Stage 0 required. Run '+repair+'; then use --spec planned-spec.json --content-plan content-plan.json. Legacy escape: --skip-plan')
    plan=json.loads(Path(plan_path).read_text(encoding='utf-8-sig'));report=lint(plan)
    if not report['ok']:raise ValueError('Stage 0 lint failed:\n'+'\n'.join(report['errors'])+'\nRecheck: '+command('--plan',plan_path,'--lint'))
    binding=spec.get('content_plan',{})
    if binding.get('plan_sha256')!=digest(plan) or binding.get('output_sha256')!=digest(spec.get('content',spec.get('pages'))):
        raise ValueError('Stale/unbound content plan. Reconvert: '+command('--plan',plan_path,'--to-spec','planned-spec.json'))
    if spec.get('evidence') and spec['evidence']!={**report['evidence'],'legacy':'evidence' not in plan}:raise ValueError('Stale/unbound evidence profile')
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--from-spec');ap.add_argument('--plan');ap.add_argument('--out');ap.add_argument('--lint',action='store_true')
    ap.add_argument('--to-spec');ap.add_argument('--target',choices=['poster','deck'],default='poster')
    ap.add_argument('--annotate',action='store_true',help='compute evidence and opt into v3.8 semantic checks')
    ap.add_argument('--copy-mode',choices=['verbatim','adapt'],default='verbatim')
    args=ap.parse_args()
    if not args.from_spec and not args.plan:ap.error('--from-spec or --plan is required')
    plan=scaffold(json.loads(Path(args.from_spec).read_text(encoding='utf-8-sig')),args.target,args.copy_mode) if args.from_spec else json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
    if args.annotate:plan=annotate(plan)
    if args.out:save(plan,args.out)
    result=lint(plan);print(json.dumps(result,ensure_ascii=False,indent=2))
    if not result['ok']:return 1
    if args.to_spec:Path(args.to_spec).write_text(json.dumps(to_spec(plan),ensure_ascii=False,indent=2),encoding='utf-8')
    return 0

if __name__=='__main__':raise SystemExit(main())

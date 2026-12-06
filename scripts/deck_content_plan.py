"""Deck source inventory, coverage ledger, storyboard and deterministic conversion.

No model/network calls. --from-spec is a lossless migration scaffold, not a semantic
summarizer. Author adapted modules explicitly; every source atom remains in the ledger.
"""
import argparse
import copy
import json
import re
from pathlib import Path
from source_evidence import choose_form

import plan_ledger as ledger
from plan_ledger import TYPES, VISUALS, NUMBERS, digest, words, leafs, inventory, module_basis

_DECK_FIELDS = ledger.COPY_FIELDS | {'kicker', 'context'}


def text(value):
    return ledger.text(value, _DECK_FIELDS)


def scaffold(spec, target='deck', copy_mode='verbatim'):
    return ledger.scaffold(spec, target, copy_mode, purpose='accompany a talk')


def _validate_evidence(module, plan, profile):
    from deck_source_profile import validate_module

    module['visual'] = module.get('visual') or choose_form(module, profile)
    if 'storyboard' not in plan or module.get('visual') != 'step-flow':
        return validate_module(module, profile)

    ids = set(module.get('atoms', []))
    rows = {row['atom']: row for row in profile['atoms'] if row['atom'] in ids}
    data = module.get('visual_data', {})
    items = data.get('items') if isinstance(data, dict) else None
    if (not isinstance(items, list) or len(items) < 2
            or not all(isinstance(item, dict) and isinstance(item.get('label'), str)
                       and item['label'].strip() for item in items)):
        return [f"{module['id']}: step-flow needs at least two labeled source steps"], []
    content = plan['source'].get('content', plan['source'])
    process = content.get('process') if isinstance(content, dict) else None
    step_rows = [row for aid, row in rows.items() if re.fullmatch(r'process\.\d+', aid)] if isinstance(process, list) else []
    if len(step_rows) >= 2:
        # An ordered source process array carries sequence even if its sentences
        # use imperative verbs without "first" or "then".
        first = step_rows[0]
        tag = dict(kind='sequence', provenance=dict(atom=first['atom'], quote=first['text']))
        tagged = dict(first, evidence=[*first['evidence'], tag])
        profile = dict(profile, atoms=[tagged if row is first else row for row in profile['atoms']])

    if plan['copy_mode'] == 'adapt' and any('atom' in item for item in items):
        order = {aid: index for index, aid in enumerate(rows)}
        node_ids = [item.get('atom') for item in items]
        if (not all(isinstance(aid, str) and aid in order for aid in node_ids)
                or len(node_ids) != len(set(node_ids))
                or node_ids != sorted(node_ids, key=order.__getitem__)):
            return [f"{module['id']}: each adapted step needs a distinct, bound atom in source order"], []
        # Validate the source relation through the bound originals. The actual
        # displayed labels still pass through numeric and protected-copy checks.
        data = dict(module['visual_data'], items=[{'label': rows[aid]['text']} for aid in node_ids])
        module = dict(module, visual_data=data)

    return validate_module(module, profile)


def _lint_content(plan):
    return ledger.lint(plan, text=text, evidence_for=evidence_for, validate_evidence=_validate_evidence,
                       storyboard=isinstance(plan, dict) and 'storyboard' in plan)


def evidence_for(plan):
    from deck_source_profile import profile
    prof=profile(inventory(plan['source']))
    return ledger.evidence_level(plan, prof)


def annotate(plan):
    return ledger.annotate(plan, text=text, evidence_for=evidence_for, storyboard='storyboard' in plan)


def _uses_storyboard(plan):
    return 'storyboard' in plan or plan.get('mode') == 'storyboard'


def _compile(plan, result, require_storyboard=False):
    if plan.get('target') != 'deck':
        raise ValueError('Deck compiler requires target=deck')
    needs_board = require_storyboard or _uses_storyboard(plan)
    if needs_board:
        if 'storyboard' not in plan:
            raise ValueError('An authored deck requires plan.storyboard')
        for module in plan['modules']:
            page = module.get('page')
            if not isinstance(page, str) or not page.strip():
                raise ValueError(f"Module {module['id']!r} needs an explicit storyboard page")
    spec = copy.deepcopy(plan['source']) if plan.get('mode') == 'editorial' else deck_outline(plan)
    if needs_board:
        from deck_storyboard import validate_storyboard
        errors = validate_storyboard(plan, spec.get('pages', []), required=True)
        if errors:
            raise ValueError('\n'.join(errors))
        spec['storyboard'] = copy.deepcopy(plan['storyboard'])
        spec['meta'].setdefault('print_grammar', 'full')
        spec['meta'].setdefault('total', len(spec['pages']))
        if spec['meta']['total'] != len(spec['pages']):
            raise ValueError('meta.total must match the storyboard page count')
        result['storyboard'] = dict(status='BOUND', pages=len(spec['pages']))
    spec['content_plan']=dict(plan_sha256=result['plan_sha256'],source_sha256=plan['source_sha256'],
                              output_sha256=digest(spec.get('content',spec.get('pages'))))
    spec['evidence'] = dict(result['evidence'], legacy='evidence' not in plan)
    return spec


def lint(plan, *, require_storyboard=False):
    result = _lint_content(plan)
    if result['ok'] and (_uses_storyboard(plan) or require_storyboard):
        try:
            _compile(plan, result, require_storyboard)
        except ValueError as exc:
            result['ok'] = False
            result['errors'].extend(str(exc).splitlines())
    return result


def compile_plan(plan, *, require_storyboard=False):
    result = _lint_content(plan)
    if not result['ok']:
        raise ValueError('\n'.join(result['errors']))
    return _compile(plan, result, require_storyboard), result


def to_spec(plan):
    return compile_plan(plan)[0]

def deck_outline(plan):
    from collections import OrderedDict
    from deck_source_profile import DATA_FORMS
    evidence=evidence_for(plan);evidence['legacy']='evidence' not in plan
    prof=evidence['profile'];groups=OrderedDict();pages=[];slides=[];text_groups={};footers=[]
    for original in plan['modules']:
        if original.get('level') == 4:
            footers.append(original)
            continue
        m=copy.deepcopy(original);m.setdefault('visual',choose_form(m,prof) if 'evidence' in plan else VISUALS.get(m.get('info_type'),'text'));m['evidence_basis']=module_basis(m,prof)
        key=m.get('page',m['id'])
        if 'page' not in m and m.get('level')!=1 and m['visual'] not in DATA_FORMS and len(m.get('atoms',[]))==1:
            root=m['atoms'][0].split('.')[0];chunk=text_groups.get(root,0)
            key=f'text:{root}:{chunk}'
            # Keep a source paragraph family on a shared content slide, within
            # measured copy limits. No renamed repeated single-module slides.
            if len(groups.get(key,[]))>=2:
                chunk+=1;text_groups[root]=chunk;key=f'text:{root}:{chunk}'
        groups.setdefault(key,[]).append(m)
    for footer in footers:
        key = footer.get('page', next(reversed(groups), footer['id']))
        module = copy.deepcopy(footer)
        module.setdefault('visual', 'ticket')
        groups.setdefault(key, []).append(module)
    directions = plan.get('page_directions', {})
    if not isinstance(directions, dict):
        raise ValueError('page_directions must be an object keyed by page id')
    unknown = set(directions) - {str(key) for key in groups}
    if unknown:
        raise ValueError('Unknown page_directions page ids: ' + ', '.join(sorted(unknown)))
    for page_id,modules in groups.items():
        if sum(m.get('level') != 4 for m in modules)>4:raise ValueError(f'{page_id}: deck page supports 1..4 modules')
        forms={m['visual'] for m in modules};first=modules[0];title=first.get('headline') or first.get('body') or plan['thesis']
        if first.get('slide_kind')=='section':arch='divider'
        elif forms & {'bar-compare','bar-vertical','line-chart','ring','stacked-bar','pictogram-row'}:arch='chart'
        elif forms & {'big-number','stat-tile','stat-row'}:arch='data'
        elif forms & {'timeline'}:arch='timeline'
        elif forms & {'step-flow','takeaway-list'}:arch='numbered'
        elif forms & {'contrast-pair','versus','before-after'}:arch='versus'
        elif forms & {'pull-quote'}:arch='quote'
        else:arch='statement' if len(modules)==1 else 'features' if len(modules)<=3 else 'grid'
        page=dict(id=page_id,archetype=arch,title=title,modules=modules,notes='\n'.join(m.get('notes','') for m in modules),evidence=evidence,
                  art_direction=copy.deepcopy(plan.get('art_direction',{})),chart_backend=plan.get('chart_backend','shapes'))
        overrides = plan.get('page_directions', {}).get(str(page_id), {})
        if not isinstance(overrides, dict):
            raise ValueError('page_directions entries must be objects')
        overrides = copy.deepcopy(overrides)
        for key, kind in (('background', dict), ('element_pool', list)):
            if key in overrides:
                value = overrides.pop(key)
                if not isinstance(value, kind):
                    raise ValueError(f'{page_id}: {key} must be a {kind.__name__}')
                page[key] = value
        composition = overrides.pop('composition', 'auto')
        if composition != 'auto':
            from deck_editorial import bind
            bind(page, composition, overrides)
            arch = page['archetype']
        elif ('storyboard' in plan and len(modules) == 1 and first['visual'] == 'pull-quote'
              and first.get('body') and isinstance(first.get('visual_data', {}), dict)
              and not (set(first.get('visual_data', {})) - {'attribution', 'context'})):
            from deck_editorial import bind
            bind(page, 'quote', overrides)
        elif 'storyboard' in plan:
            section = (arch == 'divider' and len(modules) == 1
                       and not first.get('body') and not first.get('visual_data'))
            page['composition'] = 'classic-divider' if section else 'evidence-bands'
        if ('storyboard' in plan and arch == 'chart' and len(modules) == 1
                and first['visual'] in ('bar-compare', 'bar-vertical')
                and 2 <= len(first.get('visual_data', {}).get('items', [])) <= 3):
            # Compact comparisons keep labels grouped and leave a continuous
            # quiet margin. Dense charts keep the full-width default.
            page['art_direction'].setdefault('content_width', .7)
        page['art_direction'].update(overrides)
        for key, allowed in (
            ('type_plates', ('spot', 'quiet', 'off')),
            ('print_marks', ('rich', 'balanced', 'quiet', 'off')),
            ('paper_collage', ('auto', 'on', 'off')),
            ('list_order', ('unordered', 'ordered')),
            ('list_layout', ('auto', 'stack', 'side-by-side', 'columns')),
            ('paper_layout', ('auto', 'single', 'staggered')),
            ('quote_layout', ('auto', 'margin', 'broadside', 'folio', 'classic')),
            ('quote_priority', ('auto', 'featured', 'supporting')),
            ('case_collage', ('auto', 'on', 'off')),
            ('collage', ('auto', 'lists', 'rich', 'quiet', 'scene', 'off')),
        ):
            if key in page['art_direction'] and page['art_direction'][key] not in allowed:
                raise ValueError(f"{page_id}: {key} must be one of {', '.join(allowed)}")
        if 'title_keep_phrases' in page['art_direction']:
            phrases = page['art_direction']['title_keep_phrases']
            if not isinstance(phrases, list) or any(not isinstance(v, str) or not v.strip() for v in phrases):
                raise ValueError(f'{page_id}: title_keep_phrases must be a list of nonempty strings')
        if arch=='divider':page['index']=str(len(pages)+1)
        outline = dict(id=page_id, assertion=title, archetype=arch,
                       evidence_forms=sorted(forms), atoms=[a for m in modules for a in m['atoms']])
        if 'composition' in page:
            outline['composition'] = page['composition']
        pages.append(page)
        slides.append(outline)
    meta=copy.deepcopy(plan.get('meta',{}))
    if 'evidence' in plan:
        dialect=plan.get('art_direction',{}).get('dialect',meta.get('evidence_dialect','swiss'))
        if dialect=='auto':dialect='swiss'
        meta['evidence_dialect']=dialect
        meta.setdefault('dialect',[{'swiss':'C','collage':'A','doodle':'B'}.get(dialect,'C')])
    spec = dict(meta=meta,pages=pages,outline=slides,evidence=evidence)
    if 'backgrounds' in plan:
        spec['backgrounds'] = copy.deepcopy(plan['backgrounds'])
    return spec

def save(plan, path):
    ledger.save(plan, path, text=text)


def gate(spec,plan_path,skip=False,source_path=None,*,require_storyboard=False):
    if skip and require_storyboard:
        raise ValueError('--skip-plan cannot be combined with --require-storyboard')
    if skip:return dict(skipped=True,reason='explicit --skip-plan compatibility escape')
    import sys,os,shlex
    def command(*args):
        parts=[sys.executable,str(Path(__file__).resolve()),*map(str,args)]
        return '& '+' '.join("'"+s.replace("'","''")+"'" for s in parts) if os.name=='nt' else shlex.join(parts)
    repair=command('--from-spec',source_path or 'INPUT.json','--target','deck','--out','content-plan.json','--to-spec','planned-spec.json')
    if not plan_path:raise ValueError('Stage 0 required. Run '+repair+'; then use --spec planned-spec.json --content-plan content-plan.json. Legacy escape: --skip-plan')
    plan=json.loads(Path(plan_path).read_text(encoding='utf-8-sig'))
    if _uses_storyboard(plan) or 'storyboard' in spec or require_storyboard:
        compiled, report = compile_plan(plan, require_storyboard=True)
        if compiled != spec:
            raise ValueError('Stale/unbound storyboard spec. Recompile the content plan.')
        return report
    report=lint(plan)
    if not report['ok']:raise ValueError('Stage 0 lint failed:\n'+'\n'.join(report['errors'])+'\nRecheck: '+command('--plan',plan_path,'--lint'))
    binding=spec.get('content_plan',{})
    if binding.get('plan_sha256')!=digest(plan) or binding.get('output_sha256')!=digest(spec.get('content',spec.get('pages'))):
        raise ValueError('Stale/unbound content plan. Reconvert: '+command('--plan',plan_path,'--to-spec','planned-spec.json'))
    if spec.get('evidence') and spec['evidence']!={**report['evidence'],'legacy':'evidence' not in plan}:raise ValueError('Stale/unbound evidence profile')
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--from-spec');ap.add_argument('--plan');ap.add_argument('--out');ap.add_argument('--lint',action='store_true')
    ap.add_argument('--to-spec');ap.add_argument('--target',choices=['deck'],default='deck')
    ap.add_argument('--require-storyboard',action='store_true')
    ap.add_argument('--storyboard-out',help='write a human-readable storyboard Markdown file')
    ap.add_argument('--annotate',action='store_true',help='compute evidence and opt into v3.8 semantic checks')
    ap.add_argument('--copy-mode',choices=['verbatim','adapt'],default='verbatim')
    args=ap.parse_args()
    if not args.from_spec and not args.plan:ap.error('--from-spec or --plan is required')
    plan=scaffold(json.loads(Path(args.from_spec).read_text(encoding='utf-8-sig')),args.target,args.copy_mode) if args.from_spec else json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
    if args.annotate:plan=annotate(plan)
    if args.out:save(plan,args.out)
    result=lint(plan,require_storyboard=args.require_storyboard or bool(args.storyboard_out));print(json.dumps(result,ensure_ascii=False,indent=2))
    if not result['ok']:return 1
    if args.to_spec:Path(args.to_spec).write_text(json.dumps(to_spec(plan),ensure_ascii=False,indent=2),encoding='utf-8')
    if args.storyboard_out:
        from deck_storyboard import markdown
        output = Path(args.storyboard_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(markdown(plan, text),encoding='utf-8')
    return 0

if __name__=='__main__':raise SystemExit(main())

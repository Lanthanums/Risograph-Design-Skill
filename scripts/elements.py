#!/usr/bin/env python3
"""elements.py — the riso element library.

Every decoration is drawn by code. Nothing is loaded from a reference poster, a
previous deck or a stock asset: an element is a function of (ink colours, size,
seed, params) that returns a transparent RGBA image ready to drop on a slide.

The three dialects that were reverse-engineered from finished posters
(collage A, doodle-journal B, Swiss-geometric C) live in elements_a.py; the
remaining categories live in elements_b.py and register into the same registry.

Design rules baked into the generators:
  * hand-drawn means jittered control points AND varying stroke width, never a
    clean vector outline;
  * every shape gets ink unevenness (grain, small voids) so it reads as printed;
  * rotation, size and ink assignment are the caller's business — the element
    itself is drawn upright and unrotated so the composer can vary it per page.

Usage
-----
  python elements.py catalogue                 # list everything, grouped
  python elements.py sheet out.jpg [--group A] # render a contact sheet to eyeball
"""
import argparse
import json
import random
import sys

sys.dont_write_bytecode = True

from PIL import Image, ImageDraw, ImageFont

import textmetrics as tm
from elements_a import COPY_FIELDS, SCALE, element, px, canvas, grain, arc_pts, fit_text, text_image
from elements_b import REGISTRY
from runtime import prepare


def register_module(mod):
    """Pull in a sibling module's @element definitions."""
    for meta in getattr(mod, "REGISTRY", {}).values():
        REGISTRY.setdefault(meta["name"], meta)


def catalogue(category=None, dialect=None):
    items = []
    for m in REGISTRY.values():
        if category and m["category"] != category:
            continue
        if dialect and dialect not in m["dialects"]:
            continue
        items.append(m)
    return sorted(items, key=lambda m: (m["category"], m["name"]))


def render(name, palette, size=None, seed=0, allow_defaults=False, **kw):
    """Draw one element. `palette` = dict with ink / ink2 / paper / accent keys."""
    meta = REGISTRY.get(name)
    if not meta:
        raise KeyError(f"unknown element {name!r}")
    if not allow_defaults:
        missing=[key for key in COPY_FIELDS.get(name,()) if key not in kw]
        if missing:
            raise ValueError(f'Information element {name!r} requires supplied fields: {missing}')
    rng = random.Random(seed)
    if size is None:
        lo_w, hi_w, lo_h, hi_h = meta["size"]
        size = (rng.uniform(lo_w, hi_w), rng.uniform(lo_h, hi_h))
    ink = _rgb(palette.get("inkA", "#D7261E"))
    ink2 = _rgb(palette.get("inkB", "#1E1E1E"))
    paper = _rgb(palette.get("paper", "#EFE7D8"))
    return meta["fn"](ink, ink2, paper, size, rng, **kw)


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def sheet(path, group=None, cell=210, cols=6, palette=None):
    """Contact sheet of every registered element — the visual check."""
    palette = palette or {"paper": "#EFE7D8", "inkA": "#D7261E", "inkB": "#1E1E1E"}
    items = catalogue(dialect=group)
    if not items:
        raise SystemExit(f"no elements for group {group!r}")
    rows = (len(items) + cols - 1) // cols
    W, H = cols * cell, rows * (cell + 18)
    out = Image.new("RGB", (W, H), (239, 231, 216))
    d = ImageDraw.Draw(out)
    f = tm.font("Georgia", 10 * SCALE) or ImageFont.load_default()
    for i, meta in enumerate(items):
        r, c = divmod(i, cols)
        x0, y0 = c * cell, r * (cell + 18)
        d.rectangle([x0 + 4, y0 + 4, x0 + cell - 4, y0 + cell - 4],
                    outline=(190, 182, 168))
        img = render(meta["name"], palette, seed=1000 + i, allow_defaults=True)
        k = min((cell - 34) / max(1, img.width), (cell - 34) / max(1, img.height))
        img = img.resize((max(1, int(img.width * k)), max(1, int(img.height * k))),
                         Image.LANCZOS)
        out.paste(img, (x0 + (cell - img.width) // 2,
                        y0 + (cell - img.height) // 2), img)
        d.text((x0 + 8, y0 + cell + 2), f"{meta['name']}  [{'/'.join(meta['dialects'])}]",
               font=f, fill=(60, 55, 50))
    out.save(path, quality=90)
    return path


def write_markdown(path):
    """Generate the compact registry index; query the CLI for sizes and notes."""
    cats={}
    for m in catalogue():cats.setdefault(m['category'],[]).append(m['name'])
    out=['# Element index', '', f'**{len(REGISTRY)}** registered generators. Load only the needed dialect:', '',
         '```bash', 'python scripts/elements.py catalogue --dialect C --safe --limit 8',
         'python scripts/elements.py catalogue --dialect B --role hero --safe --json', '```', '',
         'The full registry includes self-lettered demo elements. Automatic composition',
         'uses the copy-free curated pool (`--safe`); do not invent facts with stamps',
         'or labels. Element functions generate transparent PNGs from palette/seed.',
         'Use `sheet OUTPUT/elements.png --group C` only for visual selection.', '']
    for cat,names in cats.items():
        out += ['## '+cat, '', ', '.join('`'+n+'`' for n in names), '']
    with open(path,'w',encoding='utf-8') as f:f.write('\n'.join(out))
    print(f'wrote {path} ({len(REGISTRY)} elements)')
    return path


def main():
    ap = argparse.ArgumentParser(description="riso element library")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("catalogue")
    c.add_argument("--json", action="store_true")
    c.add_argument("--dialect", choices=list('ABCDEF'))
    c.add_argument("--role", choices=['hero','support','micro'])
    c.add_argument("--safe", action="store_true", help="only copy-free automatic placement candidates")
    c.add_argument("--limit", type=int, help="maximum returned elements")
    c.add_argument('--lang',choices=['en','zh'],default='en',help='catalogue description language; does not change artwork')
    c.add_argument("--markdown", default=None,
                   help="regenerate references/elements.md from the registry")
    s = sub.add_parser("sheet")
    s.add_argument("out")
    s.add_argument("--group", default=None, help="dialect letter: A B C D E F")
    s.add_argument("--cols", type=int, default=6)
    a = ap.parse_args()
    if a.cmd == "catalogue":
        if a.limit is not None and a.limit<1:ap.error('--limit must be positive')
        selected=catalogue(dialect=a.dialect)
        if a.safe or a.role:
            from element_dialects import element_pool
            dialects=[a.dialect] if a.dialect else list('ABCDEF')
            allowed={n for d in dialects for role,n in element_pool(d,d)
                     if a.role is None or role==a.role}
            selected=[m for m in catalogue() if m['name'] in allowed]
        if a.limit is not None:selected=selected[:a.limit]
        selected=[dict(m,note_en=m['name'].replace('_',' ')+'; '+m['category']+' print element') for m in selected]
        if a.json:
            print(json.dumps([{k: v for k, v in m.items() if k != "fn"}
                              for m in selected], ensure_ascii=False, indent=2))
        elif a.markdown:
            write_markdown(a.markdown)
        else:
            cat = None
            for m in selected:
                if m["category"] != cat:
                    cat = m["category"]
                    print(f"\n[{cat}]")
                print(f"  {m['name']:<20} {','.join(m['dialects']):<8} "
                      f"size {m['size']}  {m['note_en'] if a.lang=='en' else m['note']}")
            print(f"\n{len(selected)} elements")
        return 0
    print(sheet(a.out, a.group, cols=a.cols))
    return 0


if __name__ == "__main__":
    prepare()
    sys.exit(main())

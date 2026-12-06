#!/usr/bin/env python3
"""compose.py — dialects, density profiles, and the automatic element layer.

Two complaints drove this module: every deck came out with the same skeleton,
and a page carried almost no decoration beyond a halftone field. The fix is to
make the *decorative vocabulary* a first-class, selectable thing:

  dialect   which element pool, which layout motifs, how loud the print grammar
            is, how heavy the stroke character — one primary + one secondary per
            deck, chosen from content domain and never repeated back-to-back
  density   how big and how many elements a page gets, driven by the scenario
            unless the user asks for something specific

Decoration placed by "find the gaps and fill them" scatters into confetti and
competes with the copy, so placement is *anchored*, in decreasing order of
legitimacy (see plan_page):

  attached  bound to a content anchor — under the title, off a big number's
            corner, beside a label; the reader can explain what it points at
  marginal  one small piece on the page edge farthest from the copy
  free      only into the largest remaining gap, few of them, and a hero only
            when that gap is genuinely large; there is no area floor to meet

Everything keeps a protection gap from the *measured* text rectangles from
textmetrics, and qa.py verifies it afterwards.
"""
import sys
sys.dont_write_bytecode = True
import math

import layout as lay
from canvas import DECK_CANVAS
from element_dialects import (ATTACH_NEAR, DIALECTS, DOMAIN_MAP, ELEMENT_SETS,
                              MOOD_ARCHETYPES, NUMBER_BEARING, TEXT_BEARING,
                              element_pool, pick_dialects)
from element_runtime import (append_history, apply_plan, content_obstacles,
                             free_rects, history_path, load_history)

# scenario -> how big and how many decorative elements a page gets.
#
# Every profile states *how many* AND *where*: a count alone would let
# decoration scatter into whatever holes the copy happened to leave and compete
# with the title. Three changes:
#
#   attached  elements bound to a content anchor (title, big number, label) —
#             the decorations a reader can explain ("it underlines the title")
#   free      unanchored extras, allowed only into the largest remaining gap
#             and only in small numbers; there is NO area floor any more —
#             a page with little room gets little decoration, and that is the
#             intended look, not a failure
#   hero_min_room  a hero appears only when the page genuinely has one: the
#             largest legal empty rectangle must be at least this share of the
#             page (mood archetypes use half). Otherwise the page goes hero-less.
DENSITY = {
    "speech": {
        "font_scale": 1.12, "hero_frac": (0.26, 0.44), "attached": (1, 2),
        "free": (0, 1), "element_scale": 1.15, "max_area": 0.22,
        "hero_min_room": 0.15,
        "note": "演讲：字大、元素少而大；装饰锚定标题与大数字，不填空",
    },
    "report": {
        "font_scale": 0.95, "hero_frac": (0.14, 0.26), "attached": (1, 2),
        "free": (0, 2), "element_scale": 0.85, "max_area": 0.18,
        "hero_min_room": 0.13,
        "note": "汇报：商务、克制；元素小而少，依附内容边缘",
    },
    "course": {
        "font_scale": 1.0, "hero_frac": (0.18, 0.32), "attached": (1, 2),
        "free": (0, 2), "element_scale": 0.90, "max_area": 0.22,
        "hero_min_room": 0.14,
        "note": "讲义：图表优先，元素服务于理解",
    },
    "proposal": {
        "font_scale": 0.98, "hero_frac": (0.18, 0.34), "attached": (1, 2),
        "free": (0, 2), "element_scale": 0.95, "max_area": 0.22,
        "hero_min_room": 0.14,
        "note": "提案：说服链清晰，元素强调而非装饰",
    },
    "poster": {
        "font_scale": 1.15, "hero_frac": (0.36, 0.58), "attached": (1, 3),
        "free": (1, 3), "element_scale": 1.30, "max_area": 0.38,
        "hero_min_room": 0.10,
        "note": "海报：满版、冲击力优先",
    },
    "zine": {
        "font_scale": 1.0, "hero_frac": (0.24, 0.44), "attached": (1, 3),
        "free": (1, 3), "element_scale": 1.05, "max_area": 0.34,
        "hero_min_room": 0.10,
        "note": "小志/漫画：密集、手作感、允许重叠",
    },
}
DEFAULT_SCENARIO = "report"

# ------------------------------------------------------- density levels (H)
# How much copy a content page should carry. The scenario decides the LOOK;
# the density level decides the WORDS. Page count follows from the source
# length: pages = ceil(content words / band midpoint), and the duration rule
# (25-40s per page) is only a ceiling, never a target.
DENSITY_LEVELS = {
    "D1": {"name": "海报型", "words": (0, 20), "body_min": 22,
           "use": "只在用户明确要求极简 / 海报感 / 一句话时使用"},
    "D2": {"name": "演讲伴随型", "words": (35, 60), "body_min": 22,
           "use": "演讲稿默认；封面 / 结尾 / 金句 / 大声明页不受限，但也不低于 8 词"
                  "（单词级大声明除外）"},
    "D3": {"name": "汇报型", "words": (60, 110), "body_min": 18,
           "use": "提案、汇报、方案默认"},
    "D4": {"name": "阅读型", "words": (110, 160), "body_min": 16,
           "use": "用户明确说发给别人读 / 详细时使用"},
}
DEFAULT_DENSITY = {"speech": "D2", "proposal": "D3", "report": "D3",
                   "course": "D3", "poster": "D1", "zine": "D2"}


SPEECH_WORD_BANDS={'D1':(0,20),'D2':(25,55),'D3':(45,85),'D4':(70,120)}


def density_band(scenario,level,override=None):
    """Word count is a configurable planning proxy, never a semantic score."""
    if override is not None:
        if not isinstance(override,(list,tuple)) or len(override)!=2 or any(
            isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in override) or not 0<=override[0]<override[1]:
            raise ValueError('meta.word_band must be [nonnegative lower, greater finite upper]')
        return tuple(override)
    return SPEECH_WORD_BANDS[level] if scenario in ('speech','proposal') else DENSITY_LEVELS[level]['words']


def infer_density(scenario, hint=None):
    """Resolve the density level: explicit user hint > scenario default.
    Unsure => D2 (never D1 unless asked)."""
    if hint and hint in DENSITY_LEVELS:
        return hint
    return DEFAULT_DENSITY.get(scenario, "D2")


def content_pages_for(words, level="D2", mood_pages=2):
    """How many pages the source text justifies: content pages carry the band
    midpoint of words; mood pages (cover, closing) come on top, capped by the
    duration rule separately."""
    lo, hi = DENSITY_LEVELS[level]["words"]
    mid = max(12.0, (lo + hi) / 2.0)
    n_content = max(1, math.ceil(words / mid))
    return n_content + mood_pages

# Page types that *are* the mood (a cover, a statement, a closing) may carry a
# hero at the full scenario share. Page types that carry information (data,
# grid, timeline...) get a hero at most at a reduced share, and only when the
# room is genuinely there — the content is already the protagonist.
CONTENT_HERO_SCALE = 0.55    # hero_frac multiplier on information pages
HERO_ROOM_CLIP = 0.62        # a hero never takes more than this of its room
QUIET_MIN = 0.10             # stop adding free/marginal items below this share

# Where a decoration may legally live, in priority order. Anything that cannot
# answer one of these three questions does not get drawn:
#   attached  — what does it point at? (bound to an anchor, protection-gap away)
#   marginal  — which page edge or corner does it live on? (far from anchors)
#   free      — which large empty region does it sit in? (largest gap only)
ATTACH_GAP = (11.0, 16.0)    # pts clear of the anchor's ink: near, never on it
# attached pieces punctuate the content, so they live inside the content
# frame — never bleeding off the page edge or into the header/footer bands
ATTACH_FRAME = DECK_CANVAS.attach_frame

def grammar_for(primary, secondary, print_grammar):
    """Print grammar is dialect-driven, not unconditional."""
    g = dict(DIALECTS[primary]["grammar"])
    if print_grammar == "none":
        return {"header": "none", "footer": "none", "reg_marks": False}
    if print_grammar == "full":
        g["header"] = g["header"] if g["header"] != "none" else "line"
        g["footer"] = "line"
    return g


# --------------------------------------------------------------- placement
def free_regions(text_rects, pad, bands=None, grid=6, canvas=None):
    """Legal placement rectangles for a page.

    Kept under its old name because callers import it, but it does NOT build a
    uniform grid. A 6x6 grid would cap every legal spot at one cell (~2.8% of
    the page), and most cells are clipped by the page title and the header/
    footer bands, so the composer would have almost nowhere to put decoration
    and would shrink every element to 1-3% of the page. The rectangles come
    from the real obstacle edges (see free_rects), and callers verify a
    candidate with `rect_clear` rather than by containment.
    """
    return free_rects(text_rects, pad, bands=bands, canvas=canvas)


def rect_clear(rect, obstacles):
    """Is `rect` free of every obstacle?

    This, not containment in a free rectangle, is the real placement rule: a
    small element may sit in a gap that no maximal rectangle describes exactly,
    and the tool must not drop a perfectly legal spot just because the derived
    rectangle around it is bigger than the element.
    """
    return not any(lay.intersection(rect, o) for o in obstacles)


def largest_free_rect(rects, canvas=None):
    """Biggest legal rectangle, given a list of rectangles (largest first).

    A hero element wants a large share of the page, so the composer asks for the
    roomiest rectangle rather than one grid cell. Accepts either the rectangle
    list from `free_rects` or a legacy occupancy grid, so older callers keep
    working.
    """
    canvas = canvas or DECK_CANVAS
    if not rects:
        return None
    first = rects[0]
    if isinstance(first, (list, tuple)) and len(first) == 4 and all(
            isinstance(v, (int, float)) for v in first):
        return tuple(first)
    rows, cols = len(rects), len(rects[0])          # legacy boolean grid
    heights = [0] * cols
    best = (0, 0, 0, 0, 0)
    for rr in range(rows):
        for cc in range(cols):
            heights[cc] = heights[cc] + 1 if rects[rr][cc] else 0
        stack = []
        for cc in range(cols + 1):
            h = heights[cc] if cc < cols else 0
            start = cc
            while stack and stack[-1][1] > h:
                idx, hh = stack.pop()
                start = idx
                area = hh * (cc - idx)
                if area > best[0]:
                    best = (area, idx, rr - hh + 1, cc - idx, hh)
            stack.append((start, h))
    if best[0] == 0:
        return None
    _a, c0, r0, w, h = best
    return (c0 * canvas.width / cols, r0 * canvas.height / rows,
            (c0 + w) * canvas.width / cols, (r0 + h) * canvas.height / rows)


def _max_rot_bbox(rect, deg=7.0):
    """Outer bounding box of `rect` after a rotation of at most `deg`.

    qa.py judges a placed element with its rotated bounding box, so planning has
    to reserve that much room: an element that fits exactly, unrotated, reads as
    a 7pt invasion of the text protection zone once it is turned.
    """
    import math as _m
    x0, y0, x1, y1 = rect
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    w, h = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    t = _m.radians(abs(deg))
    c, s = abs(_m.cos(t)), abs(_m.sin(t))
    return (cx - (w * c + h * s), cy - (w * s + h * c),
            cx + (w * c + h * s), cy + (w * s + h * c))


def _anchor_gap(box, anchors, items):
    """Clearance between a candidate box and the nearest piece of copy.

    Used to find *marginal* spots: the legal rectangle that is farthest from
    everything the reader is looking at. Falls back to all text rects when no
    typed anchors exist (e.g. a caller that passed bare tuples).
    """
    refs = [a["rect"] for a in anchors] or [it["rect"] for it in items]
    best = 1e9
    for ar in refs:
        dx = max(ar[0] - box[2], box[0] - ar[2], 0.0)
        dy = max(ar[1] - box[3], box[1] - ar[3], 0.0)
        best = min(best, math.hypot(dx, dy))
    return best


def plan_page(archetype, primary, secondary, scenario, rnd, text_rects,
              taken_area=0.0, protection=None, archetype_kind=None, canvas=None,
              exclusions=(), candidates=None, graphic_rect=None, graphic_element=None, graphic_recipe='auto'):
    """Apply the route density and canvas to the common placement algorithm."""
    import place_decor as pd
    canvas = canvas or DECK_CANVAS

    dens = DENSITY.get(scenario, DENSITY[DEFAULT_SCENARIO])
    return pd.plan_page(archetype, primary, secondary, scenario, rnd, text_rects,
                        dens=dens, taken_area=taken_area, archetype_kind=archetype_kind,
                        canvas=canvas, exclusions=exclusions, candidates=candidates,
                        graphic_rect=graphic_rect, graphic_element=graphic_element,
                        graphic_recipe=graphic_recipe)


def plan_rhythm(pages):
    """Record source anchors and intended hierarchy without adding pages/copy.

    Explicit archetypes win. This plan deliberately does not claim to evaluate
    argument quality; claim/support/anchor are user-provided planning metadata.
    """
    out=[]
    for i,p in enumerate(pages,1):
        anchors={k:p[k] for k in ("quote","hero","thesis","turning_point")
                 if p.get(k)}
        out.append({"page":i,"archetype":p.get("archetype","data"),
                    "roles":p.get("planning",{}),"emphasis_candidates":anchors})
    return out

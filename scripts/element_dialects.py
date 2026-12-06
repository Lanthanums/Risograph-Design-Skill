"""The legacy decoration vocabulary, seeded selection and safe element pools."""
import random

from elements_a import COPY_FIELDS
from elements_b import REGISTRY

ATTACH_NEAR = 60.0
MOOD_ARCHETYPES = {"cover", "statement", "quote", "closing", "divider"}

DIALECTS = {
    "A": {
        "name": "拼贴剪贴",
        "en": "collage",
        "pools": {
            "hero": ["torn_paper", "handcut_polygon", "grain_fade", "polaroid",
                     "newspaper_clipping", "airmail_envelope"],
            "support": ["washi_tape", "stamp_postmark", "ticket_stub",
                        "layered_stack", "luggage_tag", "rubber_stamp",
                        "zigzag_strip"],
            "micro": ["paperclip", "ransom_word", "stamp_postmark"],
        },
        "motifs": ["tabletop", "sticker_sheet", "spread", "band_split"],
        "grammar": {"header": "line", "footer": "line", "reg_marks": True},
        "stroke": "torn",
        "density_bias": 1.0,
        "palettes": ["C", "A", "E"],
    },
    "B": {
        "name": "涂鸦手帐",
        "en": "doodle journal",
        "pools": {
            "hero": ["scribble_circle", "scribble_fill", "thought_cloud",
                     "marker_frame", "speech_bubble", "sticky_note"],
            "support": ["wavy_underline", "hand_arrow", "asterisk", "spiral",
                        "checklist", "hand_brace", "double_underline",
                        "scribble_redact"],
            "micro": ["mini_doodle", "doodle_face", "starburst", "asterisk"],
        },
        "motifs": ["notebook_page", "annotation", "sticker_sheet", "list_form"],
        "grammar": {"header": "hand", "footer": "hand", "reg_marks": False},
        "stroke": "drawn",
        "density_bias": 1.15,
        "palettes": ["B", "F", "D"],
    },
    "C": {
        "name": "瑞士几何",
        "en": "swiss geometric",
        "pools": {
            "hero": ["arch", "blob", "circle_text_badge", "quarter_tiles",
                     "outline_letter", "stairs"],
            "support": ["pill", "stripe_band", "checkerboard", "zigzag_band",
                        "plus_grid", "scallop_block", "triangle_strip", "ring",
                        "line_screen"],
            "micro": ["plus_grid", "ring", "stripe_band", "circled_number"],
        },
        "motifs": ["band_split", "diagonal_cut", "badge_centre", "pure_type",
                   "swiss_grid"],
        "grammar": {"header": "line", "footer": "line", "reg_marks": True},
        "stroke": "precise",
        "density_bias": 0.95,
        "palettes": ["D", "C", "E"],
    },
    "D": {
        "name": "杂志模块",
        "en": "magazine grid",
        "pools": {
            "hero": ["newspaper_clipping", "paper_sheet", "blob", "ring",
                     "colour_bar"],
            "support": ["crop_marks", "fold_line", "caption_label",
                        "issue_stamp", "line_screen", "zigzag_strip",
                        "barcode"],
            "micro": ["printed_note", "caption_label", "circled_number",
                      "colour_bar"],
        },
        "motifs": ["magazine_grid", "spread", "list_form", "band_split"],
        "grammar": {"header": "rule", "footer": "rule", "reg_marks": True},
        "stroke": "precise",
        "density_bias": 1.05,
        "palettes": ["D", "C", "A"],
    },
    "E": {
        "name": "复古 OS / Y2K",
        "en": "retro OS",
        "pools": {
            "hero": ["os_window", "dialog_box", "pixel_icon", "progress_bar",
                     "grain_fade"],
            "support": ["progress_bar", "pixel_icon", "dot_screen",
                        "square_dot_screen", "barcode"],
            "micro": ["cursor_arrow", "pixel_icon", "printed_note"],
        },
        "motifs": ["stacked_windows", "band_split", "list_form", "badge_centre"],
        "grammar": {"header": "rule", "footer": "rule", "reg_marks": False},
        "stroke": "pixel",
        "density_bias": 1.0,
        "palettes": ["B", "F", "E"],
    },
    "F": {
        "name": "Zine 漫画",
        "en": "zine comic",
        "pools": {
            "hero": ["starburst", "speech_bubble", "marquee_band",
                     "scribble_fill", "handcut_polygon"],
            "support": ["starburst", "zigzag_strip", "loop_border", "asterisk",
                        "scribble_circle", "marquee_band"],
            "micro": ["mini_doodle", "starburst_badge", "circled_number",
                      "asterisk"],
        },
        "motifs": ["comic_panels", "badge_centre", "band_split", "pure_type"],
        "grammar": {"header": "marquee", "footer": "line", "reg_marks": False},
        "stroke": "loud",
        "density_bias": 1.25,
        "palettes": ["F", "B", "E"],
    },
}

# content domain -> (primary, secondary) preference
DOMAIN_MAP = [
    (("财务", "数据", "汇报", "finance", "data", "report", "quarter", "kpi"),
     ("D", "E")),
    (("教育", "学习", "笔记", "课程", "讲义", "education", "course", "note",
      "lecture", "study"), ("B", "A")),
    (("科技", "ai", "软件", "产品", "tech", "software", "product", "launch",
      "app"), ("E", "C")),
    (("环保", "自然", "地理", "能源", "climate", "energy", "nature"),
     ("C", "A")),
    (("文学", "人文", "演讲", "语言", "literature", "speech", "language",
      "humanities"), ("A", "C")),
    (("活动", "音乐", "青春", "社团", "music", "event", "festival", "club"),
     ("F", "C")),
]

TEXT_BEARING = frozenset(COPY_FIELDS)

# Elements that draw a number or glyph the spec never chose. A circled "53" beside
# a page title is a fact invented by the decorator, so these are excluded from the
# fallback pool even where a dialect lists them.
NUMBER_BEARING = {"circled_number", "asterisk", "mini_doodle", "starburst_badge",
                  "doodle_face"}

# Curated sets: what a press actually puts on a sheet — plates, rules, marks,
# texture. Used instead of the dialect pool when a dialect is listed here.
ELEMENT_SETS = {
    "D": {                       # magazine: plates, marks, rules
        "hero": ["paper_sheet", "layered_stack", "blob"],
        "support": ["ring", "line_screen", "crop_marks", "fold_line"],
        "micro": ["zigzag_strip", "plus_grid"],
    },
    "A": {                       # collage: pasted paper, stamps, tape
        "hero": ["handcut_polygon", "layered_stack"],
        "support": ["stamp_postmark", "rubber_stamp", "washi_tape"],
        "micro": ["paperclip", "zigzag_strip"],
    },
    "B": {
        "hero": ["scribble_circle", "scribble_fill", "marker_frame", "sticky_note"],
        "support": ["wavy_underline", "hand_arrow", "hand_brace", "double_underline"],
        "micro": ["spiral"],
    },
    "C": {
        "hero": ["arch", "blob", "ring", "stairs", "quarter_tiles", "outline_letter"],
        "support": ["pill", "stripe_band", "checkerboard", "zigzag_band",
                    "plus_grid", "scallop_block", "triangle_strip", "line_screen"],
        "micro": ["plus_grid", "ring", "stripe_band"],
    },
    "E": {
        "hero": ["pixel_icon", "cursor_arrow"],
        "support": ["progress_bar", "pixel_icon", "dot_screen", "square_dot_screen"],
        "micro": ["cursor_arrow"],
    },
    "F": {
        "hero": ["starburst", "speech_bubble", "marquee_band", "scribble_fill",
                 "handcut_polygon"],
        "support": ["zigzag_strip", "loop_border", "marquee_band"],
        "micro": ["zigzag_strip"],
    },
}


def _norm(s):
    return (s or "").lower()


def pick_dialects(text_blob, scenario, seed, history=None, forced=None,
                  self_key=None):
    """Choose a primary and a secondary dialect.

    Rule from the brief: user choice > content domain > seeded random, and never
    reuse the primary+major-motif combination of the last three decks.
    """
    rnd = random.Random(seed)
    if forced:
        primary = forced[0]
        secondary = forced[1] if len(forced) > 1 else _other(primary, rnd)
        return primary, secondary, "user"
    # A rebuild keeps its recorded choice even after unrelated builds intervene.
    if self_key:
        for rec in reversed((history or {}).get("decks", [])):
            if (rec.get("deck"), rec.get("seed")) == self_key:
                if rec.get("primary") in DIALECTS and rec.get("secondary") in DIALECTS:
                    return rec["primary"], rec["secondary"], rec.get("chosen_by", "domain")
    blob = _norm(text_blob)
    scored = []
    for keys, (a, b) in DOMAIN_MAP:
        hit = sum(1 for k in keys if k in blob)
        if hit:
            scored.append((hit, a, b))
    recent = set()
    for rec in (history or {}).get("decks", [])[-3:]:
        # rebuilding the same deck (same title + seed) is not a "recent deck" —
        # otherwise a second build of one spec drifts to another dialect and the
        # deck stops being reproducible
        if self_key and (rec.get("deck"), rec.get("seed")) == self_key:
            continue
        recent.add((rec.get("primary"), rec.get("secondary")))

    def fresh(pair):
        return pair not in recent

    if scored:
        scored.sort(key=lambda x: -x[0])
        # walk every domain match before falling back to random, so the same
        # content does not produce the same dialect three decks in a row
        for hit, a, b in scored:
            for cand in ((a, b), (b, a)):
                if fresh(cand):
                    return cand[0], cand[1], "domain"
    letters = list(DIALECTS)
    rnd.shuffle(letters)
    for a in letters:
        b = _other(a, rnd)
        if (a, b) not in recent:
            return a, b, "random"
    return letters[0], _other(letters[0], rnd), "random"


def _other(primary, rnd):
    pool = [d for d in DIALECTS if d != primary]
    rnd.shuffle(pool)
    return pool[0]


def element_pool(primary, secondary, exclusions=(), candidates=None):
    """Primary supplies 3/4 of the pool, the secondary the rest — that is what
    keeps a deck from looking like a single style sampler.

    Two filters run before an element is allowed on a page:

    1. `TEXT_BEARING` — a few library elements render their own copy, which no
       spec can edit. `colour_bar` is a labelled swatch strip ("grass green /
       overprint / rice white"), `issue_stamp` is "VOL. 03 / ISSUE 07 / MAR
       2024", `ransom_word` spells RETURN. Using one puts a stranger's sentence
       on the page.
    2. `circled_number` / `asterisk` / `mini_doodle` / `starburst_badge` draw a
       number or glyph the spec never chose — a "53" in a circle next to a page
       title is decoration made of a fact that does not exist. Sets that are
       decoration rather than data are curated per dialect in `ELEMENT_SETS`;
       anything not listed there falls back to the dialect pool as before.
    """
    def take(d, share):
        curated = ELEMENT_SETS.get(d)
        if curated:
            return [(role, n) for role, names in curated.items()
                    for n in names if n in REGISTRY and n not in TEXT_BEARING | NUMBER_BEARING] * (2 if share > 0.5 else 1)
        out = []
        for role, names in DIALECTS[d]["pools"].items():
            for n in names:
                if n in TEXT_BEARING or n in NUMBER_BEARING:
                    continue
                if n in REGISTRY:
                    out += [(role, n)] * (2 if share > 0.5 else 1)
        return out
    pool = take(primary, 1.0)
    pool += take(secondary, 0.0)
    # An intentionally empty pool is valid; no fallback adds unprovided copy.
    if candidates is not None:
        unknown=set(candidates)-set(REGISTRY)
        if unknown:raise ValueError(f'Unknown decoration candidates: {sorted(unknown)}')
        pool=[(r,n) for r,n in pool if n in candidates]
    unknown=set(exclusions)-set(REGISTRY)
    if unknown:raise ValueError(f'Unknown element exclusions: {sorted(unknown)}')
    return [(r,n) for r,n in pool if n not in exclusions]

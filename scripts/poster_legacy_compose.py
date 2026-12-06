"""Compatibility composition policies for legacy poster specs."""

from element_dialects import (ATTACH_NEAR, DIALECTS, DOMAIN_MAP, ELEMENT_SETS,
                              MOOD_ARCHETYPES, NUMBER_BEARING, TEXT_BEARING as COPY_ELEMENTS,
                              element_pool, pick_dialects)
from element_runtime import (append_history, apply_plan, content_obstacles,
                             free_rects, history_path, load_history)

TEXT_BEARING = COPY_ELEMENTS - NUMBER_BEARING

POSTER_DENSITY = {
        "font_scale": 1.15, "hero_frac": (0.36, 0.58), "attached": (1, 3),
        "free": (1, 3), "element_scale": 1.30, "max_area": 0.38,
        "hero_min_room": 0.10,
        "note": "海报：满版、冲击力优先",
    }


def plan_page(archetype, primary, secondary, scenario, rnd, text_rects,
              taken_area=0.0, protection=None, archetype_kind=None, canvas=None,
              exclusions=(), candidates=None, graphic_rect=None, graphic_element=None, graphic_recipe='auto'):
    """Apply the route density and canvas to the common placement algorithm."""
    import place_decor as pd
    if canvas is None or canvas.artifact != 'poster':
        raise ValueError('A poster canvas is required')

    dens = POSTER_DENSITY
    return pd.plan_page(archetype, primary, secondary, scenario, rnd, text_rects,
                        dens=dens, taken_area=taken_area, archetype_kind=archetype_kind,
                        canvas=canvas, exclusions=exclusions, candidates=candidates,
                        graphic_rect=graphic_rect, graphic_element=graphic_element,
                        graphic_recipe=graphic_recipe)

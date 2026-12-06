"""Editable marks with the same shape and source-binding contract in both routes."""

import math
from glyphs import glyph
from native_vectors import bounds
from source_evidence import TEXT_FORMS

FORMS = (
    "text",
    "big-number",
    "stat-tile",
    "pictogram-row",
    "bar-compare",
    "bar-vertical",
    "line-chart",
    "stat-row",
    "ring",
    "stacked-bar",
    "step-flow",
    "before-after",
    "versus",
    "timeline",
    "icon-bullet",
    "pull-quote",
    "stamp",
    "ticket",
    "takeaway-list",
    "key-statement",
    "contrast-pair",
    "concept-stack",
    "hub-spoke",
    "definition-card",
    "summary-box",
    "keyword-band",
)

ICON_BY_TYPE = dict(
    statistic="person",
    claim="chat",
    process_step="arrow",
    comparison="document",
    part_whole="box",
    timeline="calendar",
    definition="book",
    quote="chat",
    example="bulb",
    cta="flag",
    logistics="location",
    source="document",
)


def mark_writers(p):
    """Build the three callbacks used by editable module layout.

    Each probe may restore a different objects list on the same page. Resolve
    that list on every write so discarded trials cannot absorb later marks.
    """

    def rect(oid, r, color, role="data", **extra):
        ob = dict(id=oid, kind="rect", rect=r, fill=color, role=role, rotation=0, **extra)
        p["objects"].append(ob)
        return ob

    def path(oid, paths, color=p["ink_plan"]["main"][1], role="relation", **extra):
        ob = dict(
            id=oid,
            kind="path",
            paths=paths,
            rect=bounds(paths, 1),
            line=color,
            line_width=1.8,
            role=role,
            rotation=0,
            **extra,
        )
        p["objects"].append(ob)
        return ob

    def node(mid, members, r, band=1, col=0):
        members = [o for o in members if o and o["kind"] == "text"]
        if not members:
            return
        p["regions"].append(dict(id=mid, rect=r, objects=[o["id"] for o in members], column=col))
        p["reading_order"].append(
            dict(
                order=len(p["reading_order"]) + 1,
                region=mid,
                objects=[o["id"] for o in members],
                band=band,
                column=col,
                x=members[0]["rect"][0],
            )
        )

    return rect, path, node


def visual_data(module):
    data = dict(module.get("visual_data", {}))
    people = data.get("unit") in ("people", "participants", "participant", "人")
    data.setdefault("icon", "person" if people else ICON_BY_TYPE.get(module.get("info_type"), "document"))
    return data


def statistic(p, mid, d, frame, val, *, number_size, show_icon=True):
    tx, yy, tw = frame
    objs, ink, body = p["objects"], p["ink_plan"], p["scale_ladder"]["body"]
    value = d.get("value", "")
    label = d.get("label", "")
    if d.get("unit") and d["unit"] not in label:
        label += " (" + d["unit"] + ")"
    if not str(value) or not label:
        raise ValueError(mid + ": statistic requires value + label")
    wide = tw > 500
    label_width = tw * 0.46 if wide else tw
    number = val("visual_data.value", value, tx, yy, label_width, number_size, True, "hero_stat")
    number["stat_tile"] = True
    labelob = val("visual_data.label", label, tx, number["rect"][3] + 3, label_width, body)
    yy = labelob["rect"][3] + 12
    # A count uses exactly that many symbols; a percent uses a proportional
    # ring. No invented pictogram scale or additional factual label.
    raw = str(value).replace(",", "")
    countable = d.get("unit", "") in (
        "people",
        "participants",
        "participant",
        "samples",
        "sample",
        "users",
        "user",
        "visits",
        "visit",
        "tools",
        "tool",
        "人",
        "件",
        "份",
        "次",
        "个",
        "本",
        "台",
        "册",
        "套",
        "只",
        "辆",
        "户",
    ) or (p.get("evidence", {}).get("legacy") and not d.get("unit"))
    if wide and countable and raw.isdigit() and 1 <= int(raw) <= 40:
        n = int(raw)
        cols = min(8, n)
        size = min(48, (tw * 0.49) / cols - 6)
        gx = tx + tw * 0.51
        gy = number["rect"][1]
        for j in range(n):
            xx = gx + (j % cols) * (size + 6)
            sy = gy + (j // cols) * (size + 8)
            objs.append(
                glyph(
                    d.get("icon", "person"),
                    [xx, sy, xx + size, sy + size],
                    ink["main"][0],
                    mid + "-count-" + str(j),
                    number["id"],
                )
            )
        yy = max(yy, gy + math.ceil(n / cols) * (size + 8) + 10)
    elif wide and (raw.endswith("%") or d.get("unit") == "%") and 0 <= float(raw.rstrip("%")) <= 100:
        fraction = float(raw.rstrip("%")) / 100
        radius = 72
        cx = tx + tw * 0.76
        sy = number["rect"][1] + radius
        for j, (frac_start, frac_end) in enumerate(((0, fraction), (fraction, 1))):
            outer = [
                [
                    cx
                    + radius
                    * math.cos(-math.pi / 2 + (frac_start + (frac_end - frac_start) * k / 48) * math.tau),
                    sy
                    + radius
                    * math.sin(-math.pi / 2 + (frac_start + (frac_end - frac_start) * k / 48) * math.tau),
                ]
                for k in range(49)
            ]
            inner = [
                [
                    cx
                    + radius
                    * 0.62
                    * math.cos(-math.pi / 2 + (frac_start + (frac_end - frac_start) * k / 48) * math.tau),
                    sy
                    + radius
                    * 0.62
                    * math.sin(-math.pi / 2 + (frac_start + (frac_end - frac_start) * k / 48) * math.tau),
                ]
                for k in range(48, -1, -1)
            ]
            paths = [outer + inner]
            objs.append(
                dict(
                    id=mid + "-proportion-" + str(j),
                    kind="path",
                    rect=bounds(paths),
                    paths=paths,
                    closed=True,
                    fill=ink["main"][j],
                    role="data",
                    rotation=0,
                    anchor=number["id"],
                )
            )
        yy = max(yy, sy + radius + 12)
    elif show_icon:
        size = 28
        gx = tx + tw - size
        gy = number["rect"][1] + 8
        if number["fit"]["width"] + size + 12 < tw:
            objs.append(
                glyph(
                    d.get("icon", "document"),
                    [gx, gy, gx + size, gy + size],
                    ink["main"][1],
                    mid + "-glyph",
                    number["id"],
                )
            )
    p["hero"]["object_ids"].append(number["id"])
    return yy


def pictograms(p, mid, d, frame, val):
    tx, yy, tw = frame
    objs, ink = p["objects"], p["ink_plan"]
    n = d.get("count")
    k = d.get("highlight", n)
    if not isinstance(n, int) or not 1 <= n <= 100 or not isinstance(k, int) or not 0 <= k <= n:
        raise ValueError(mid + ": count 1..100 and highlight 0..count required")
    cols = min(n, 10)
    size = min((tw - 10 * (cols - 1)) / cols, 55)
    pitch = size + 10
    for j in range(n):
        gx = tx + (j % cols) * pitch
        gy = yy + (j // cols) * (size + 9)
        objs.append(
            glyph(
                d.get("icon", "person"),
                [gx, gy, gx + size, gy + size],
                ink["main"][0] if j < k else ink["main"][1],
                mid + "-icon-" + str(j),
                mid + "-heading",
            )
        )
    yy += math.ceil(n / cols) * (size + 9) + 10
    if d.get("label"):
        yy = val("visual_data.label", d["label"], tx, yy, tw)["rect"][3] + 10
    return yy


def stat_row(p, mid, d, frame, val, start):
    tx, yy, tw = frame
    objs, body = p["objects"], p["scale_ladder"]["body"]
    items = d.get("items", [])
    if not 1 <= len(items) <= 4:
        raise ValueError(mid + ": stat-row supports 1..4 points")
    cell = tw / len(items)
    for j, item in enumerate(items):
        ob = val(
            f"visual_data.items.{j}.value",
            item["value"],
            tx + j * cell,
            yy,
            cell - 12,
            body * 3,
            True,
            "hero_stat",
        )
        val(f"visual_data.items.{j}.label", item["label"], tx + j * cell, ob["rect"][3] + 8, cell - 12, body)
    yy = max(o["rect"][3] for o in objs[start:]) + 12
    return yy


def labeled_items(p, mid, d, frame, val, *, icon):
    tx, yy, tw = frame
    objs, ink, body = p["objects"], p["ink_plan"], p["scale_ladder"]["body"]
    size = 34
    if icon:
        objs.append(
            glyph(
                d.get("icon", "document"),
                [tx, yy, tx + size, yy + size],
                ink["main"][1],
                mid + "-glyph",
                mid + "-heading",
            )
        )
    if d.get("items"):
        for j, item in enumerate(d["items"]):
            label = val(f"visual_data.items.{j}.label", item["label"], tx + 45, yy, tw - 45, body, True)
            yy = label["rect"][3] + 8
            if item.get("text"):
                yy = (
                    val(f"visual_data.items.{j}.text", item["text"], tx + 45, yy, tw - 45, body)["rect"][3]
                    + 10
                )
    return yy


def stamp(p, mid, left, width, start, path):
    tx, tw = left, width
    objs, ink = p["objects"], p["ink_plan"]
    displayed = [o for o in objs[start:] if o["kind"] == "text"]
    if displayed:
        right = min(tx + tw, max(o["rect"][0] + o["fit"]["width"] for o in displayed) + 8)
        top = displayed[0]["rect"][1] - 5
        bottom = max(o["rect"][3] for o in displayed) + 5
        path(
            mid + "-stamp",
            [[[tx - 6, top], [right, top], [right, bottom], [tx - 6, bottom], [tx - 6, top]]],
            ink["main"][0],
            role="structure",
            anchor=displayed[0]["id"],
        )


def record_module(p, m, visual, region, members, bottom, node, band, col):
    mid = m["id"]
    rx, ry, rw, rh = region
    if bottom > ry + rh + 1:
        raise ValueError(
            f"{mid}: needs {bottom - ry:.1f}pt; allocated {rh:.1f}pt. Increase module weight or choose fewer columns; preserve copy."
        )
    node(mid, members, [rx, ry, rx + rw, ry + rh], band, col)
    p["module_metrics"].append(
        dict(
            id=mid,
            level=m.get("level"),
            visual=visual,
            rect=[rx, ry, rx + rw, ry + rh],
            text_only=visual in TEXT_FORMS,
            weight=m.get("weight", 1),
            group=m.get("group"),
        )
    )

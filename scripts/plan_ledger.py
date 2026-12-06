"""Source inventory and two-way provenance checks shared by both plan compilers."""

import copy
import json
import os
import shlex
import sys
import re
from pathlib import Path

from artifact_io import digest, write_json
from evidence_scale import scale
from source_evidence import UNIT

TYPES = (
    "statistic",
    "claim",
    "process_step",
    "comparison",
    "part_whole",
    "timeline",
    "definition",
    "quote",
    "example",
    "cta",
    "logistics",
    "source",
)
VISUALS = dict(
    statistic="big-number",
    claim="icon-bullet",
    process_step="step-flow",
    comparison="bar-compare",
    part_whole="stacked-bar",
    timeline="timeline",
    definition="icon-bullet",
    quote="pull-quote",
    example="icon-bullet",
    cta="stamp",
    logistics="ticket",
    source="ticket",
)
NUMBERS = re.compile(r"(?<!\w)[+-]?\d+(?:[,.]\d+)*(?:%|[A-Za-z]+)?")


def words(s):
    return len(re.findall(r"[A-Za-z0-9_]+(?:[-’'][A-Za-z0-9_]+)*|[\u3400-\u9fff]", str(s)))


COPY_FIELDS = frozenset(
    (
        "headline",
        "body",
        "label",
        "value",
        "text",
        "title",
        "attribution",
        "unit",
        "items",
        "steps",
        "before",
        "after",
        "visual_data",
        "count",
        "highlight",
    )
)


def text(value, fields=COPY_FIELDS):
    if isinstance(value, dict):
        return "\n".join(text(v, fields) for k, v in value.items() if k in fields)
    if isinstance(value, list):
        return "\n".join(text(item, fields) for item in value)
    return str(value) if value is not None else ""


def leafs(value, path=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from leafs(v, f"{path}.{k}" if path else k)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from leafs(v, f"{path}.{i}")
    elif value is not None and str(value).strip():
        yield path, str(value)


def inventory(spec):
    """One independently auditable source field per atom, preserving paragraphs."""
    atoms = []
    for path, value in leafs(spec.get("content", spec.get("pages", spec))):
        if "pages" in spec and any(
            part in ("archetype", "color", "size", "pct", "element_pool", "reverse", "offsets")
            for part in path.split(".")
        ):
            continue
        root = path.split(".")[0]
        kind = {
            "key_number": "statistic",
            "data": "statistic",
            "chart": "comparison",
            "process": "process_step",
            "comparison": "comparison",
            "quote": "quote",
            "cta": "cta",
            "footer": "source",
            "date": "logistics",
            "venue": "logistics",
            "metadata": "logistics",
            "attribution": "source",
            "subtitle": "logistics",
        }.get(root, "claim")
        atom = dict(
            id=path,
            text=value,
            info_type=kind,
            group=root if root in ("process", "comparison", "blocks", "data") else None,
            protected=[value] if kind == "quote" else [],
        )
        if path.split(".")[-1] in ("value", "count", "pct", "percentage"):
            parent = spec.get("content", spec.get("pages", spec))
            try:
                for part in path.split(".")[:-1]:
                    parent = parent[int(part)] if isinstance(parent, list) else parent[part]
                if isinstance(parent, dict):
                    unit = parent.get("unit")
                    unit_path = path.rsplit(".", 1)[0] + ".unit"
                    if not unit:
                        label = str(parent.get("label", ""))
                        match = re.search(r"(?:" + UNIT + r")", label, re.I)
                        if match:
                            unit = match[0]
                            unit_path = path.rsplit(".", 1)[0] + ".label"
                    if not unit and root == "chart":
                        chart = spec.get("content", {}).get("chart", {})
                        unit = chart.get("unit")
                        unit_path = "chart.unit"
                    if unit:
                        atom["unit_context"] = dict(unit=unit, atom=unit_path)
            except (KeyError, ValueError, IndexError, TypeError):
                pass
        # An outline states order and contrast through its structure.
        declared = sorted(
            {
                kind
                for prefix, kind in (spec.get("relations") or {}).items()
                if path == prefix or path.startswith(prefix + ".")
            }
        )
        if declared:
            atom["relations"] = declared
        atoms.append(atom)
    return atoms


def scaffold(spec, target, copy_mode, *, purpose):
    atoms = inventory(spec)
    modules = []
    # Migration stays editorial and lossless. It must not guess a shorter thesis,
    # invent assertions or claim to have deduplicated semantic facts.
    for i, a in enumerate(atoms):
        level = 1 if a["id"] == "title" else 4 if a["info_type"] in ("logistics", "source") else 3
        modules.append(
            dict(
                id="m" + str(i),
                level=level,
                role=a["info_type"],
                info_type=a["info_type"],
                visual="text",
                headline="",
                body=a["text"],
                weight=0.25 if level == 4 else 1,
                group=a["group"],
                order=i,
                atoms=[a["id"]],
            )
        )
    return dict(
        schema_version="1.0",
        target=target,
        copy_mode=copy_mode,
        mode="editorial",
        purpose=purpose,
        audience="source audience",
        thesis=spec.get("content", {}).get("title", spec.get("meta", {}).get("title", "Source outline")),
        cta=spec.get("content", {}).get("cta", ""),
        source=copy.deepcopy(spec),
        source_sha256=digest(spec),
        atoms=atoms,
        modules=modules,
        ledger=[
            dict(atom=a["id"], status="kept", into=[m["id"]], reason="Lossless migration")
            for a, m in zip(atoms, modules)
        ],
    )


def module_basis(m, prof):
    return [
        dict(
            atom=r["atom"],
            kinds=sorted({e["kind"] for e in r["evidence"]}),
            quantities=[q["provenance"] for q in r["quantities"]],
        )
        for r in prof["atoms"]
        if r["atom"] in m.get("atoms", [])
    ]


def evidence_level(plan, prof):
    raw = plan.get("evidence", {})
    level = raw.get("level", prof["data_density"])
    # Keep lint aggregated for malformed levels; policy is computed safely.
    try:
        scale(level)
    except (ValueError, TypeError):
        level = prof["data_density"]
    return dict(profile=prof, level=level, override_reason=raw.get("override_reason", ""))


def _needs_layers(plan, evidence):
    return (
        plan.get("copy_mode") == "adapt"
        and evidence["level"] < 0.5
        and sum(words(a["text"]) for a in plan["atoms"]) >= 140
    )


def annotate(plan, *, text, evidence_for, storyboard=False):
    """Opt into v3.8 validation, preserving source atoms and source hash."""
    plan = copy.deepcopy(plan)
    plan["evidence"] = evidence_for(plan)
    for m in plan["modules"]:
        m["evidence_basis"] = module_basis(m, plan["evidence"]["profile"])
    if not storyboard and _needs_layers(plan, plan["evidence"]):
        atoms = {a["id"]: a for a in plan["atoms"]}
        modules = {m["id"]: m for m in plan["modules"]}
        for row in plan["ledger"]:
            if row["status"] == "cut" or row["atom"] == "title":
                continue
            targets = [modules[t] for t in row.get("into", []) if t in modules]
            sentences = [s for s in re.split(r"(?<=[.!?。！？])\s*", atoms[row["atom"]]["text"]) if s.strip()]
            retained = next((s for s in sentences if any(s in text(m) for m in targets)), None)
            row.setdefault(
                "summary_layers",
                dict(
                    l1=plan["thesis"],
                    l2=[m.get("headline") or m.get("body", "") for m in targets],
                    l3=[retained] if retained else [],
                ),
            )
    return plan


def lint(plan, *, text, evidence_for, validate_evidence, storyboard=False):
    errors = []
    warnings = []
    if not isinstance(plan, dict):
        return dict(ok=False, errors=["plan must be an object"], warnings=[])
    for key in (
        "thesis",
        "purpose",
        "audience",
        "copy_mode",
        "source",
        "source_sha256",
        "atoms",
        "modules",
        "ledger",
    ):
        if key not in plan:
            errors.append("missing " + key)
    if errors:
        return dict(ok=False, errors=errors, warnings=warnings)
    evidence = evidence_for(plan)
    policy = scale(evidence["level"])
    modern = "evidence" in plan
    if not modern:
        warnings.append(
            "deprecated_v37: missing evidence computed automatically; legacy provenance is not certified"
        )
    else:
        supplied = plan["evidence"]
        if supplied.get("profile") != evidence["profile"]:
            errors.append("evidence profile is stale or modified")
        try:
            scale(supplied.get("level", evidence["profile"]["data_density"]))
        except (ValueError, TypeError):
            errors.append("evidence.level must be finite in [0,1]")
        if (
            supplied.get("level", evidence["profile"]["data_density"]) != evidence["profile"]["data_density"]
            and not str(supplied.get("override_reason", "")).strip()
        ):
            errors.append("evidence override requires override_reason")
    if plan["copy_mode"] not in ("adapt", "verbatim"):
        errors.append("copy_mode must be adapt or verbatim")
    if digest(plan["source"]) != plan["source_sha256"]:
        errors.append("source hash mismatch: restore original source")
    source_numbers = set(
        NUMBERS.findall(
            "\n".join(
                v
                for _, v in leafs(plan["source"].get("content", plan["source"].get("pages", plan["source"])))
            )
        )
    )
    for number in NUMBERS.findall(str(plan["thesis"]) + " " + str(plan.get("cta", ""))):
        if number not in source_numbers:
            errors.append("thesis/CTA contains unsourced number " + number)
    expected = {a["id"]: a for a in inventory(plan["source"])}
    atoms = {a.get("id"): a for a in plan["atoms"]}
    if len(atoms) != len(plan["atoms"]) or set(atoms) != set(expected):
        errors.append("atom inventory must cover every original source field exactly once")
    for aid, a in atoms.items():
        if aid in expected and a.get("text") != expected[aid]["text"]:
            errors.append("source atom changed: " + aid)
        if a.get("info_type") not in TYPES:
            errors.append("unknown atom information type: " + str(aid))
    modules = {m.get("id"): m for m in plan["modules"]}
    if len(modules) != len(plan["modules"]):
        errors.append("duplicate module id")
    ledger = {r.get("atom"): r for r in plan["ledger"]}
    if len(ledger) != len(plan["ledger"]) or set(ledger) != set(atoms):
        errors.append("ledger must cover every atom exactly once")
    layers_required = not storyboard and modern and _needs_layers(plan, evidence)
    _check_ledger(plan, atoms, modules, ledger, layers_required, text, errors)
    _check_modules(plan, atoms, ledger, evidence, text, validate_evidence, errors, warnings)
    l2 = [m for m in plan["modules"] if m.get("level") == 2]
    if plan.get("target") == "deck" and plan.get("mode") != "editorial":
        for m in plan["modules"]:
            if m.get("level") == 4:
                continue
            if not m.get("headline") and (not modern or m.get("level") != 3):
                errors.append(m["id"] + ": deck slide needs an assertion headline")
            if m.get("slide_kind", "content") not in ("section", "content"):
                errors.append(m["id"] + ": slide_kind must be section or content")
            if not isinstance(m.get("notes", ""), str):
                errors.append(m["id"] + ": notes must be separate text")
    return dict(
        ok=not errors,
        errors=errors,
        warnings=warnings,
        source_sha256=plan["source_sha256"],
        plan_sha256=digest(plan),
        metrics=dict(atoms=len(atoms), modules=len(modules), l2=len(l2), evidence_level=evidence["level"]),
        evidence=evidence,
        policy=policy,
    )


def _check_ledger(plan, atoms, modules, ledger, layers_required, text, errors):
    for aid, row in ledger.items():
        status = row.get("status")
        targets = row.get("into", [])
        if isinstance(targets, str):
            targets = [targets]
        if status not in ("kept", "merged", "condensed", "cut"):
            errors.append("invalid ledger status: " + str(aid))
        if status != "kept" and not row.get("reason"):
            errors.append("ledger reason required: " + str(aid))
        if status == "cut" and targets:
            errors.append("cut atom cannot have targets: " + str(aid))
        if status != "cut" and not targets:
            errors.append("retained atom has no destination: " + str(aid))
        if layers_required and status != "cut" and aid != "title":
            layers = row.get("summary_layers", {})
            if not layers.get("l1") or not layers.get("l2") or not layers.get("l3"):
                errors.append(str(aid) + ": text-rich adaptation needs ledger L1/L2/L3 summary_layers")
            for quote in layers.get("l3", []):
                if quote not in atoms.get(aid, {}).get("text", "") or not any(
                    quote in text(modules[t]) for t in targets if t in modules
                ):
                    errors.append(str(aid) + ": retained L3 sentence must occur in source and output")
        for mid in targets:
            if mid not in modules:
                errors.append("unknown destination: " + str(mid))
                continue
            if aid not in modules[mid].get("atoms", []):
                errors.append("ledger/module binding differs: " + str(aid))
        if plan["copy_mode"] == "verbatim":
            if status != "kept":
                errors.append("verbatim does not permit " + str(status))
            if aid in atoms and not any(
                atoms[aid]["text"] in text(modules[t]) for t in targets if t in modules
            ):
                errors.append("verbatim atom missing or rewritten: " + str(aid))


def _check_modules(plan, atoms, ledger, evidence, text, validate_evidence, errors, warnings):
    modern = "evidence" in plan
    seen = {}
    group_positions = {}
    for i, m in enumerate(plan["modules"]):
        mid = m.get("id", "?")
        kind = m.get("info_type")
        level = m.get("level")
        if modern:
            effective = dict(m, _source_atoms=plan["atoms"])
            es, ws = validate_evidence(effective, plan, evidence["profile"])
            errors.extend(es)
            warnings.extend(ws)
            if m.get("evidence_basis") != module_basis(m, evidence["profile"]):
                errors.append(mid + ": evidence_basis differs from source profile")
        if kind not in TYPES:
            errors.append(mid + ": unknown info_type")
        if level not in (1, 2, 3, 4):
            errors.append(mid + ": level must be 1..4")
        if not m.get("atoms"):
            errors.append(mid + ": no source atoms")
        for aid in m.get("atoms", []):
            if aid not in atoms:
                errors.append(mid + ": unknown atom " + str(aid))
            elif mid not in ledger.get(aid, {}).get("into", []):
                errors.append(mid + ": reverse ledger binding missing " + aid)
        rendered = text(m)
        source = "\n".join(atoms[a]["text"] for a in m.get("atoms", []) if a in atoms)
        numeric_copy = rendered + "\n" + str(m.get("notes", ""))
        allowed = set(NUMBERS.findall(source))
        allowed.update(
            format(q["value"], "g")
            for r in evidence["profile"]["atoms"]
            if r["atom"] in m.get("atoms", [])
            for q in r["quantities"]
        )
        derived = {
            str(d.get("value")) for d in m.get("derived", []) if d.get("reason") and d.get("expression")
        }
        for number in NUMBERS.findall(numeric_copy):
            if number not in allowed | derived:
                errors.append(mid + ": unsourced number " + number)
        if kind == "statistic" and m.get("visual_data", {}).get("value") is not None:
            if str(m["visual_data"]["value"]) in NUMBERS.findall(str(m.get("body", ""))):
                errors.append(mid + ": statistic repeats its visual value in body copy")
        for aid in m.get("atoms", []):
            for protected in atoms.get(aid, {}).get("protected", []):
                if protected not in rendered:
                    errors.append(mid + ": protected quote/name changed: " + protected)
        fact = m.get("fact_key") or re.sub(r"\W+", "", rendered.lower())
        if plan.get("target") == "deck" and plan.get("mode") == "editorial":
            fact = str(m.get("atoms", [""])[0]).split(".")[0] + ":" + fact
        if fact and fact in seen:
            (warnings if plan["copy_mode"] == "verbatim" else errors).append(
                mid + ": duplicate fact with " + seen[fact]
            )
        seen[fact] = mid
        if (
            plan.get("mode") != "editorial"
            and kind == "statistic"
            and NUMBERS.search(rendered)
            and not (m.get("visual_data", {}).get("label") or re.search("[A-Za-z\u3400-\u9fff]", rendered))
        ):
            errors.append(mid + ": number requires a short label")
        if level == 4 and (m.get("weight", 0.25) > 0.35 or m.get("visual") not in ("ticket", "text")):
            errors.append(mid + ": metadata must use footer weight <=.35")
        if m.get("group"):
            group_positions.setdefault(m["group"], []).append(i)
        if m.get("parallel") and not m.get("group"):
            errors.append(mid + ": parallel module requires group")
        if kind == "process_step" and m.get("order") is None:
            errors.append(mid + ": process needs order")
    for group, pos in group_positions.items():
        if pos != list(range(min(pos), max(pos) + 1)):
            errors.append("group must be contiguous: " + group)


def save(plan, path, *, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, plan)
    lines = [
        "# Content plan",
        plan["thesis"],
        "",
        f"Purpose: {plan['purpose']} · Audience: {plan['audience']}",
        f"Copy: {plan['copy_mode']} · CTA: {plan.get('cta', '')}",
        "",
    ]
    lines += [
        f"- L{m['level']} {m['id']} · {m['info_type']} → {m['visual']}: {text(m)}" for m in plan["modules"]
    ]
    lines += ["", "## Coverage ledger"] + [
        f"- {r['atom']}: {r['status']} → {r.get('into', [])} ({r.get('reason', '')})" for r in plan["ledger"]
    ]
    path.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")


SKIP_REASON = "explicit --skip-plan compatibility escape"


def _command(script, *args):
    parts = [sys.executable, str(Path(script).resolve()), *map(str, args)]
    if os.name == "nt":
        return "& " + " ".join("'" + s.replace("'", "''") + "'" for s in parts)
    return shlex.join(parts)


def load_required(plan_path, source_path, target, script):
    if not plan_path:
        repair = _command(
            script,
            "--from-spec",
            source_path or "INPUT.json",
            "--target",
            target,
            "--out",
            "content-plan.json",
            "--to-spec",
            "planned-spec.json",
        )
        raise ValueError(
            "Stage 0 required. Run "
            + repair
            + "; then use --spec planned-spec.json --content-plan content-plan.json. Legacy escape: --skip-plan"
        )
    return json.loads(Path(plan_path).read_text(encoding="utf-8-sig"))


def verify_binding(spec, plan, report, plan_path, script):
    """Verify the legacy plan and compiled copy after route-specific lint."""
    if not report["ok"]:
        raise ValueError(
            "Stage 0 lint failed:\n"
            + "\n".join(report["errors"])
            + "\nRecheck: "
            + _command(script, "--plan", plan_path, "--lint")
        )
    binding = spec.get("content_plan", {})
    if binding.get("plan_sha256") != digest(plan) or binding.get("output_sha256") != digest(
        spec.get("content", spec.get("pages"))
    ):
        raise ValueError(
            "Stale/unbound content plan. Reconvert: "
            + _command(script, "--plan", plan_path, "--to-spec", "planned-spec.json")
        )
    if spec.get("evidence") and spec["evidence"] != {**report["evidence"], "legacy": "evidence" not in plan}:
        raise ValueError("Stale/unbound evidence profile")
    return report

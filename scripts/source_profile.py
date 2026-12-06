"""Poster source rules for typed scalars and prose-only evidence."""

import re
import source_evidence as evidence
from source_evidence import (
    CN,
    UNIT,
    TOKEN,
    DATA_FORMS,
    TEXT_FORMS,
    choose_form,
    cn_number,
    quantity,
    validate_module,
)


def quantities(s, atom, context=None):
    if context and re.fullmatch(r"[+-]?\d[\d,]*(?:\.\d+)?", s):
        # A scalar in a typed field has an explicit unit. Identifier heuristics
        # are for prose, where a long run of digits may be a phone number.
        number, unit = quantity(s + str(context["unit"]))
        return [
            dict(
                raw=s,
                value=number,
                unit=unit,
                unit_provenance=context,
                provenance=dict(atom=atom, start=0, end=len(s), quote=s),
            )
        ], []
    return evidence.scan_quantities(s, atom, context, enumeration=rf"(^|\n)\s*(?:\d+|[{CN}]+)[.)、．]\s*")


def profile(atoms):
    return evidence.profile(atoms, quantities=quantities)


def main():
    return evidence.profile_cli(profile)


if __name__ == "__main__":
    raise SystemExit(main())

"""Deck source rules for leading decimals, structural relations and quoted units."""

import re
import source_evidence as evidence
from source_evidence import CN, UNIT, TOKEN, DATA_FORMS, TEXT_FORMS, choose_form, cn_number, quantity


def quantities(s, atom, context=None):
    return evidence.scan_quantities(
        s, atom, context, enumeration=rf"(^|\n)\s*(?:\d+|[{CN}]+)[.)、．](?!\d)\s*"
    )


def profile(atoms):
    return evidence.profile(atoms, quantities=quantities, declared_relations=("sequence", "contrast"))


def quoted_figure(value, unit, source):
    """True when the source states "<value> <unit>" in those words.

    A hero figure may use the source's own unit even when it is outside the
    measured-unit list, such as "4.4 billion years" or "35 seconds".
    """
    value = str(value).strip()
    unit = str(unit).strip()
    if not value or not unit:
        return False
    figure = " ".join((value + " " + unit).split())
    return re.search(r"(?<![\w.])" + re.escape(figure) + r"(?!\w)", " ".join(str(source).split())) is not None


def validate_module(m, prof):
    return evidence.validate_module(m, prof, quoted_figure=quoted_figure)


def main():
    return evidence.profile_cli(profile)


if __name__ == "__main__":
    raise SystemExit(main())

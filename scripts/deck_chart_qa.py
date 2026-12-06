"""Audit saved native chart values and zero-origin geometry against source atoms."""

from chart_checks import check_measurements
from deck_source_profile import quoted_figure, validate_module


def check(slide, plan):
    profile = plan.get("evidence", {}).get("profile", {})
    if not profile or plan.get("evidence", {}).get("legacy"):
        return dict(ok=True, checks=0, errors=[], status="LEGACY_UNVERIFIED")
    by = {s.name: s for s in slide.shapes}
    return check_measurements(slide, plan, profile, by, validate_module, quoted_figure=quoted_figure)

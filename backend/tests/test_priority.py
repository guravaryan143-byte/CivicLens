from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.services import priority
from app.services.geo import bounding_box, haversine_m

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def calc(**kw):
    base = dict(severity=3, location_tags=[], extra_supporters=0, created_at=NOW, status="submitted", now=NOW)
    base.update(kw)
    return priority.compute_priority(**base)


def comp(res, key):
    return next(c["points"] for c in res.components if c["key"] == key)


def test_weights_sum_to_100():
    assert sum(priority.MAX_POINTS.values()) == 100


def test_severity_points_scale_linearly():
    assert [comp(calc(severity=s), "severity") for s in range(1, 6)] == [0.0, 10.0, 20.0, 30.0, 40.0]


def test_location_uses_most_sensitive_tag():
    r = calc(location_tags=["residential", "hospital", "main_road"])
    assert comp(r, "location") == 20 and "hospital" in r.components[1]["detail"]
    assert comp(calc(), "location") == 0


def test_community_support_is_logarithmic_and_capped():
    pts = [comp(calc(extra_supporters=n), "community") for n in (0, 1, 3, 10, 50)]
    assert pts[0] == 0 and pts == sorted(pts) and pts[3] == 20 and pts[4] == 20
    assert pts[1] > 5 and (pts[2] - pts[1]) < (pts[1] - pts[0]) + 3


def test_age_adds_points_until_two_weeks():
    assert comp(calc(created_at=NOW - timedelta(days=7)), "age") == 10
    assert comp(calc(created_at=NOW - timedelta(days=30)), "age") == 20


def test_resolved_reports_stop_ageing():
    r = calc(created_at=NOW - timedelta(days=30), status="resolved", resolved_at=NOW - timedelta(days=29))
    assert comp(r, "age") == round(1 / 14 * 20, 1)


def test_levels_and_safety_floor():
    assert calc(severity=1).level == "low"
    r5 = calc(severity=5)  # 40 points -> "medium" by score, floored to high
    assert r5.level == "high" and any("Safety floor" in n for n in r5.notes)
    assert calc(severity=4).level == "medium"
    assert calc(severity=5, location_tags=["hospital"], extra_supporters=10).level == "critical"


def test_override_is_explicit_and_keeps_rule_score():
    base = calc(severity=2)
    ov = calc(severity=2, override="critical")
    assert ov.level == "critical" and ov.score == base.score and any("override" in n.lower() for n in ov.notes)
    assert ov.as_dict()["rule_based"] is True


def test_refresh_caches_score_on_report():
    rep = SimpleNamespace(severity=5, location_tags=["school"], supporters=[1, 2], created_at=NOW - timedelta(days=2),
                          status="submitted", resolved_at=None, priority_override=None, priority_score=0, priority_level="")
    res = priority.refresh(rep, now=NOW)
    assert rep.priority_score == round(res.score, 2) and rep.priority_level == res.level


def test_haversine_and_bounding_box():
    assert abs(haversine_m(19.0, 72.0, 20.0, 72.0) - 111_195) < 300
    assert haversine_m(19.0, 72.0, 19.0, 72.0) == 0
    lo_lat, hi_lat, lo_lng, hi_lng = bounding_box(19.0, 72.0, 100)
    assert lo_lat < 19.0 < hi_lat and lo_lng < 72.0 < hi_lng
    assert 0.0008 < hi_lat - 19.0 < 0.001

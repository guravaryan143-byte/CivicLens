import pytest

from tests.conftest import CENTER, make_officer, register, submit_report


@pytest.fixture
def world(app, client):
    cit = register(client, "cit@example.com", "Citizen One")
    cit2 = register(client, "cit2@example.com", "Citizen Two")
    off = make_officer(app, client, "off1@example.com", "roads", "Officer One")
    off2 = make_officer(app, client, "off2@example.com", "waste", "Officer Two")
    rep = submit_report(client, cit)
    return {"client": client, "cit": cit, "cit2": cit2, "off": off, "off2": off2, "pid": rep["public_id"]}


def act(w, action, body, who="off", pid=None):
    return w["client"].post(f"/api/officer/reports/{pid or w['pid']}/{action}", json=body, headers=w[who])


def test_queue_is_sorted_by_priority_and_filterable(world):
    c, cit, off = world["client"], world["cit"], world["off"]
    low = submit_report(c, cit, note="small garbage near the bin", lat=CENTER[0] + 0.01, tags="")
    high = submit_report(c, cit, note="Open manhole, accident danger for children near school", lat=CENTER[0] + 0.02, tags="school")
    q = c.get("/api/officer/queue", headers=off).json()
    ids = [i["public_id"] for i in q["items"]]
    assert ids[0] == high["public_id"] and q["total"] == 3
    assert q["items"][0]["priority_score"] >= q["items"][1]["priority_score"] >= q["items"][2]["priority_score"]
    only = c.get("/api/officer/queue?category=garbage_overflow", headers=off).json()
    assert [i["public_id"] for i in only["items"]] == [low["public_id"]]
    assert c.get("/api/officer/queue?q=manhole", headers=off).json()["total"] == 1
    assert c.get("/api/officer/queue?department=waste", headers=off).json()["total"] == 1
    assert c.get("/api/officer/queue?min_severity=5", headers=off).json()["total"] >= 1
    p = c.get("/api/officer/queue?page=1&page_size=2", headers=off).json()
    assert len(p["items"]) == 2 and p["total"] == 3
    assert c.get("/api/officer/queue?sort=bogus", headers=off).status_code == 422
    assert "reporter_name" in q["items"][0]  # officers see who to follow up with


def test_status_workflow_rules(world):
    pid = world["pid"]
    bad = act(world, "status", {"status": "resolved", "note": "done"})
    assert bad.status_code == 409 and "allowed" in bad.json()["error"]["details"]
    assert act(world, "status", {"status": "assigned"}).json()["error"]["code"] == "assignee_required"
    assert act(world, "status", {"status": "duplicate"}).status_code == 409
    assert act(world, "status", {"status": "acknowledged"}).json()["status"] == "acknowledged"
    assert act(world, "status", {"status": "in_progress"}).json()["status"] == "in_progress"
    no_note = act(world, "status", {"status": "resolved"})
    assert no_note.status_code == 422 and no_note.json()["error"]["code"] == "note_required"
    done = act(world, "status", {"status": "resolved", "note": "Filled and compacted."}).json()
    assert done["status"] == "resolved" and done["resolved_at"]
    reopened = act(world, "status", {"status": "in_progress", "note": "Surface sank again."}).json()
    assert reopened["resolved_at"] is None
    assert [e["type"] for e in reopened["timeline"]].count("status_changed") == 4


def test_assignment_drives_status_and_hides_names_from_citizens(world):
    c = world["client"]
    off_id = c.get("/api/officer/officers", headers=world["off"]).json()["items"][0]["id"]
    r = act(world, "assign", {"officer_id": off_id, "note": "Please inspect today."}).json()
    assert r["status"] == "assigned" and r["assigned_to"]["id"] == off_id
    cit_view = c.get(f"/api/reports/{world['pid']}", headers=world["cit"]).json()
    assigned = [e for e in cit_view["timeline"] if e["type"] == "assigned"][0]
    assert assigned["to_value"] == "Roads & Infrastructure" and "actor_name" not in assigned
    assert "assigned_to" not in cit_view
    off_view = c.get(f"/api/reports/{world['pid']}", headers=world["off"]).json()
    assert [e for e in off_view["timeline"] if e["type"] == "assigned"][0]["actor_name"]
    un = act(world, "assign", {"officer_id": None}).json()
    assert un["status"] == "acknowledged" and un["assigned_to"] is None
    assert act(world, "assign", {"officer_id": 9999}).status_code == 422
    citizen_id = c.get("/api/auth/me", headers=world["cit"]).json()["id"]
    assert act(world, "assign", {"officer_id": citizen_id}).status_code == 422  # citizens cannot be assignees


def test_internal_notes_stay_internal(world):
    c = world["client"]
    act(world, "notes", {"note": "Contractor delayed, escalate Friday.", "visibility": "internal"})
    act(world, "notes", {"note": "A crew will visit tomorrow.", "visibility": "public"})
    cit = c.get(f"/api/reports/{world['pid']}", headers=world["cit"]).json()["timeline"]
    anon = c.get(f"/api/reports/{world['pid']}").json()["timeline"]
    off = c.get(f"/api/reports/{world['pid']}", headers=world["off"]).json()["timeline"]
    notes = lambda t: [e["note"] for e in t if e["type"] == "note"]
    assert notes(cit) == notes(anon) == ["A crew will visit tomorrow."]
    assert len(notes(off)) == 2


def test_category_change_reroutes_department(world):
    r = act(world, "category", {"category": "garbage_overflow", "note": "Photo shows waste."}).json()
    assert r["category"] == "garbage_overflow" and r["department"] == "waste" and r["category_source"] == "officer"
    assert r["analysis"]["category_overridden"] is True and r["analysis"]["ai_category"] == "pothole"
    assert act(world, "category", {"category": "garbage_overflow"}).status_code == 409


def test_severity_change_recalculates_priority_and_sla(world):
    before = world["client"].get(f"/api/reports/{world['pid']}", headers=world["off"]).json()
    assert before["severity"] == 5 and before["analysis"]["ai_severity"] == 5   # mock rates "deep ... dangerous" as 5
    r = act(world, "severity", {"severity": 2, "note": "Shallow after inspection."}).json()
    assert r["severity"] == 2 and r["severity_source"] == "officer"
    assert r["analysis"]["ai_severity"] == 5 and r["analysis"]["severity_overridden"] is True  # AI value is preserved
    assert r["priority"]["score"] < before["priority"]["score"] and r["sla_due_at"] > before["sla_due_at"]
    assert any(e["type"] == "severity_changed" and e["to_value"] == "2" for e in r["timeline"])
    assert act(world, "severity", {"severity": 2, "note": "again"}).status_code == 409
    assert act(world, "severity", {"severity": 7, "note": "invalid"}).status_code == 422
    assert act(world, "severity", {"severity": 3}).status_code == 422  # note required


def test_priority_override_is_explicit_and_reversible(world):
    base = world["client"].get(f"/api/reports/{world['pid']}", headers=world["off"]).json()["priority"]
    assert act(world, "priority", {"override_level": "critical"}).json()["error"]["code"] == "note_required"
    r = act(world, "priority", {"override_level": "critical", "note": "Ministerial visit tomorrow."}).json()
    assert r["priority_level"] == "critical" and r["priority"]["score"] == base["score"] and r["priority"]["override"] == "critical"
    cleared = act(world, "priority", {"override_level": None}).json()
    assert cleared["priority"]["override"] is None and cleared["priority_level"] == base["level"]
    cit_events = world["client"].get(f"/api/reports/{world['pid']}", headers=world["cit"]).json()["timeline"]
    assert all(e["type"] != "priority_override" for e in cit_events)  # internal-only


def test_merge_moves_supporters_and_closes_duplicate(world):
    c = world["client"]
    other = submit_report(c, world["cit2"], note="pothole by the market", lat=CENTER[0] + 0.002)["public_id"]
    r = act(world, "merge", {"into_public_id": other, "note": "Same pothole."}).json()
    assert r["status"] == "duplicate" and r["duplicate_of"]
    target = c.get(f"/api/reports/{other}", headers=world["off"]).json()
    assert target["supporters"] == 2  # the merged reporter now supports the surviving report
    assert act(world, "merge", {"into_public_id": other}, pid=other).status_code == 409
    assert act(world, "merge", {"into_public_id": world["pid"]}).status_code == 409  # already closed
    assert act(world, "status", {"status": "acknowledged"}).status_code == 409
    assert c.get("/api/officer/queue", headers=world["off"]).json()["total"] == 1


def test_officer_endpoints_reject_citizens_and_unknown_reports(world):
    assert act(world, "status", {"status": "acknowledged"}, who="cit").status_code == 403
    assert act(world, "status", {"status": "acknowledged"}, pid="CL-2026-88888").status_code == 404


def test_analytics_and_hotspots(app, client):
    cit = register(client)
    off = make_officer(app, client)
    for i in range(3):
        submit_report(client, cit, note=f"Pothole number {i} at the junction", lat=CENTER[0] + 0.0002 * i, address="Market Road")
    submit_report(client, cit, note="Streetlight not working", lat=CENTER[0] + 0.05, address="Far Lane")
    a = client.get("/api/officer/analytics?days=30", headers=off).json()
    assert a["totals"]["open"] == 4 and a["totals"]["total"] == 4 and a["totals"]["unassigned_open"] == 4
    assert a["by_category"][0] == {"category": "pothole", "count": 3}
    assert len(a["trend"]) == 30 and sum(d["created"] for d in a["trend"]) == 4
    spot = a["hotspots"][0]
    assert spot["count"] == 3 and spot["dominant_category"] == "pothole" and spot["label"] == "Market Road"
    assert len(a["hotspots"]) == 1  # the lone far report is not a hotspot
    assert client.get("/api/officer/analytics?days=3", headers=off).status_code == 422


def test_brief_in_mock_mode_is_labelled_template_and_throttled(app, client):
    cit = register(client)
    off = make_officer(app, client)
    submit_report(client, cit)
    assert client.get("/api/officer/brief/latest", headers=off).json()["brief"] is None
    r = client.post("/api/officer/brief", json={"days": 30, "language": "en"}, headers=off)
    assert r.status_code == 200
    b = r.json()
    assert b["provenance"] == "template" and "not AI-generated" in b["content"] and b["stats"]["totals"]["open"] == 1
    assert client.get("/api/officer/brief/latest", headers=off).json()["brief"]["id"] == b["id"]
    codes = [client.post("/api/officer/brief", json={"days": 7, "language": "hi"}, headers=off).status_code for _ in range(7)]
    assert 429 in codes
    assert client.post("/api/officer/brief", json={"days": 500, "language": "en"}, headers=off).status_code == 422


def test_hotspot_labels_stay_unique_when_a_landmark_spans_two_grid_cells(app, client):
    from app.services.analytics import hotspots
    from app.models import Report
    cit, off = register(client), make_officer(app, client)
    for dlat in (0.0, 0.0002, 0.012, 0.0122):        # two pairs ~1.3 km apart, same address label
        submit_report(client, cit, note="pothole near the depot", lat=CENTER[0] + dlat, address="Depot Road")
    spots = client.get("/api/officer/analytics", headers=off).json()["hotspots"]
    assert len(spots) == 2 and len({s["label"] for s in spots}) == 2
    assert {s["label"] for s in spots} == {"Depot Road", "Depot Road (2)"}

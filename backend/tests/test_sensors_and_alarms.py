from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def test_empty_telemetry_reports_no_data_without_fabrication(client) -> None:
    sensors_meta = client.get("/api/v1/sensors")
    assert sensors_meta.status_code == 200
    assert len(sensors_meta.json()["items"]) == 10

    current = client.get("/api/v1/sensors/current")
    assert current.status_code == 200
    body = current.json()
    assert body["source"] == "none"
    assert all(item["status"] == "no_data" and item["value"] is None for item in body["items"])

    machine = client.get("/api/v1/machine/status")
    assert machine.status_code == 200
    m = machine.json()
    assert m["data_source"] == "none"
    assert m["overall"] == "no_data"


def test_4_to_20ma_scaling_and_open_loop_bad_quality(client) -> None:
    now = datetime.now(timezone.utc)
    # 12 mA on 0..10 bar -> 5.0 bar (below warning 5.2, above alarm 4.5)
    resp = client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "raw_value": 12.0,
                    "timestamp": _iso(now),
                },
                {
                    "sensor_id": "lubrication_level",
                    "value": 1,
                    "timestamp": _iso(now),
                },
            ]
        },
    )
    assert resp.status_code == 200
    assert resp.json()["ingested_count"] == 2

    current = client.get("/api/v1/sensors/current").json()
    assert current["source"] == "ingested"
    air = next(i for i in current["items"] if i["sensor_id"] == "air_pressure")
    assert air["value"] == 5.0
    assert air["raw_value"] == 12.0
    assert air["quality"] == "good"
    assert air["status"] == "warning"

    lube = next(i for i in current["items"] if i["sensor_id"] == "lubrication_level")
    assert lube["kind"] == "switch"
    assert lube["display_state"] == "OK"
    assert "%" not in lube["display_state"]
    assert lube["unit"] is None

    # Open-loop / broken wire < 3.5 mA must be flagged bad
    bad_resp = client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "raw_value": 2.0,
                    "timestamp": _iso(now + timedelta(seconds=1)),
                }
            ]
        },
    )
    assert bad_resp.status_code == 200
    current2 = client.get("/api/v1/sensors/current").json()
    air2 = next(i for i in current2["items"] if i["sensor_id"] == "air_pressure")
    assert air2["quality"] == "bad"
    assert air2["status"] == "no_data"
    assert air2["value"] is None


def test_threshold_validation_and_update(client) -> None:
    # Invalid: below sensor requires warning > alarm
    bad = client.put(
        "/api/v1/thresholds/air_pressure",
        json={
            "warning_value": 4.0,
            "alarm_value": 4.5,
            "hysteresis": 0.2,
            "on_delay_s": 2.0,
            "updated_by": "test-eng",
        },
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "INVALID_THRESHOLD_ORDER"

    # Invalid: above sensor (spindle_temp) requires warning < alarm
    bad_above = client.put(
        "/api/v1/thresholds/spindle_temp",
        json={
            "warning_value": 75.0,
            "alarm_value": 70.0,
            "hysteresis": 2.0,
            "on_delay_s": 5.0,
            "updated_by": "test-eng",
        },
    )
    assert bad_above.status_code == 422

    # Valid update
    ok = client.put(
        "/api/v1/thresholds/air_pressure",
        json={
            "warning_value": 5.5,
            "alarm_value": 4.6,
            "hysteresis": 0.2,
            "on_delay_s": 2.0,
            "updated_by": "test-eng",
        },
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["warning_value"] == 5.5
    assert body["alarm_value"] == 4.6
    assert body["is_example"] is False


def test_alarm_on_delay_hysteresis_and_ack_reset_lifecycle(client) -> None:
    t0 = datetime.now(timezone.utc) - timedelta(seconds=10)

    # First fault sample starts 2s on_delay_s timer; should not alarm immediately
    client.post(
        "/api/v1/ingest/readings",
        json={"readings": [{"sensor_id": "air_pressure", "value": 4.0, "timestamp": _iso(t0)}]},
    )
    assert client.get("/api/v1/alarms/active").json()["total"] == 0

    # Sustained fault after 3s (>= on_delay_s=2s) triggers LOW AIR PRESSURE
    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 3.9,
                    "timestamp": _iso(t0 + timedelta(seconds=3)),
                }
            ]
        },
    )
    active = client.get("/api/v1/alarms/active").json()
    assert active["total"] == 1
    alm = active["items"][0]
    assert alm["code"] == "LOW_AIR_PRESSURE"
    assert alm["description"] == "LOW AIR PRESSURE"
    assert alm["condition_present"] is True
    assert alm["can_acknowledge"] is True
    assert alm["can_reset"] is False

    # Reset while condition is active -> 409 ALARM_CONDITION_ACTIVE
    r1 = client.post(
        f"/api/v1/alarms/{alm['alarm_id']}/reset",
        json={"actor": "operator-1"},
    )
    assert r1.status_code == 409
    assert r1.json()["error"]["code"] == "ALARM_CONDITION_ACTIVE"

    # Hysteresis check: alarm_value=4.5, hysteresis=0.2 -> 4.6 is still below 4.7 clear deadband
    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 4.6,
                    "timestamp": _iso(t0 + timedelta(seconds=4)),
                }
            ]
        },
    )
    still_active = client.get("/api/v1/alarms/active").json()["items"][0]
    assert still_active["condition_present"] is True

    # Recover fully to 6.3 bar -> clears condition_present
    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 6.3,
                    "timestamp": _iso(t0 + timedelta(seconds=5)),
                }
            ]
        },
    )
    assert client.get("/api/v1/alarms/active").json()["total"] == 0
    cleared_history = client.get(
        "/api/v1/alarms/history?reset=false&code=LOW_AIR_PRESSURE"
    ).json()
    assert cleared_history["total"] == 1
    cleared = cleared_history["items"][0]
    assert cleared["condition_present"] is False
    assert cleared["can_reset"] is False
    assert client.get("/api/v1/machine/status").json()["overall"] == "normal"

    # Reset before acknowledge -> 409 ALARM_NOT_ACKNOWLEDGED
    r2 = client.post(
        f"/api/v1/alarms/{alm['alarm_id']}/reset",
        json={"actor": "operator-1"},
    )
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "ALARM_NOT_ACKNOWLEDGED"

    # Acknowledge -> can_reset becomes True
    ack_resp = client.post(
        f"/api/v1/alarms/{alm['alarm_id']}/acknowledge",
        json={"actor": "operator-1", "note": "Verified pressure restored."},
    )
    assert ack_resp.status_code == 200
    assert ack_resp.json()["acknowledged"] is True
    assert ack_resp.json()["can_reset"] is True

    # Reset -> succeeds and moves out of active list
    reset_resp = client.post(
        f"/api/v1/alarms/{alm['alarm_id']}/reset",
        json={"actor": "operator-1", "note": "Reset after fix."},
    )
    assert reset_resp.status_code == 200
    assert reset_resp.json()["reset"] is True
    assert client.get("/api/v1/alarms/active").json()["total"] == 0

    # Appears in history & events
    hist = client.get("/api/v1/alarms/history?reset=true&code=LOW_AIR_PRESSURE").json()
    assert hist["total"] == 1
    assert hist["items"][0]["reset_by"] == "operator-1"

    events = client.get("/api/v1/events?limit=10").json()["items"]
    assert any(e["type"] == "reset" for e in events)
    assert any(e["type"] == "ack" for e in events)


def test_recurrence_reapplies_on_delay_and_preserves_audit(client) -> None:
    t0 = datetime.now(timezone.utc) - timedelta(seconds=10)

    for offset in (0, 3):
        client.post(
            "/api/v1/ingest/readings",
            json={
                "readings": [
                    {
                        "sensor_id": "air_pressure",
                        "value": 4.0,
                        "timestamp": _iso(t0 + timedelta(seconds=offset)),
                    }
                ]
            },
        )

    first_alarm = client.get("/api/v1/alarms/active").json()["items"][0]
    first_alarm_id = first_alarm["alarm_id"]
    first_triggered_at = first_alarm["triggered_at"]

    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 6.3,
                    "timestamp": _iso(t0 + timedelta(seconds=4)),
                }
            ]
        },
    )
    assert client.get("/api/v1/alarms/active").json()["total"] == 0
    assert client.get("/api/v1/machine/status").json()["overall"] == "normal"

    acknowledged = client.post(
        f"/api/v1/alarms/{first_alarm_id}/acknowledge",
        json={"actor": "operator-2", "note": "First occurrence cleared."},
    )
    assert acknowledged.status_code == 200

    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 4.0,
                    "timestamp": _iso(t0 + timedelta(seconds=12)),
                }
            ]
        },
    )
    assert client.get("/api/v1/alarms/active").json()["total"] == 0

    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 3.9,
                    "timestamp": _iso(t0 + timedelta(seconds=15)),
                }
            ]
        },
    )
    active = client.get("/api/v1/alarms/active").json()["items"]
    assert len(active) == 1
    second_alarm = active[0]
    assert second_alarm["alarm_id"] != first_alarm_id
    assert second_alarm["triggered_at"] > first_triggered_at
    assert second_alarm["acknowledged"] is False
    assert second_alarm["acknowledged_at"] is None

    client.post(
        "/api/v1/ingest/readings",
        json={
            "readings": [
                {
                    "sensor_id": "air_pressure",
                    "value": 3.8,
                    "timestamp": _iso(t0 + timedelta(seconds=18)),
                }
            ]
        },
    )
    history = client.get(
        "/api/v1/alarms/history?reset=false&code=LOW_AIR_PRESSURE&page_size=100"
    ).json()
    assert history["total"] == 2
    prior = next(
        item for item in history["items"] if item["alarm_id"] == first_alarm_id
    )
    assert prior["condition_present"] is False
    assert prior["acknowledged"] is True
    assert prior["acknowledged_by"] == "operator-2"


def test_all_nine_alarms_and_history_downsampling(client) -> None:
    t0 = datetime.now(timezone.utc) - timedelta(seconds=30)
    t1 = t0 + timedelta(seconds=10)

    fault_batch = [
        {"sensor_id": "air_pressure", "value": 3.5},
        {"sensor_id": "hydraulic_oil_level", "value": 15.0},
        {"sensor_id": "hydraulic_pressure", "value": 30.0},
        {"sensor_id": "lubrication_level", "value": 0},
        {"sensor_id": "coolant_flow", "value": 3.0},
        {"sensor_id": "spindle_temp", "value": 78.0},
        {"sensor_id": "atc_proximity", "value": 0},
        {"sensor_id": "tool_clamp", "value": 0},
        {"sensor_id": "safety_door", "value": 0},
    ]

    # Send at t0 and t1 (10s apart > max on_delay_s=5s)
    client.post(
        "/api/v1/ingest/readings",
        json={"readings": [{**r, "timestamp": _iso(t0)} for r in fault_batch]},
    )
    client.post(
        "/api/v1/ingest/readings",
        json={"readings": [{**r, "timestamp": _iso(t1)} for r in fault_batch]},
    )

    active = client.get("/api/v1/alarms/active").json()
    descriptions = {a["description"] for a in active["items"]}
    expected_exact = {
        "LOW AIR PRESSURE",
        "HYDRAULIC OIL LEVEL LOW",
        "HYDRAULIC PRESSURE LOW",
        "LUBRICATION LEVEL LOW",
        "COOLANT FLOW LOW",
        "SPINDLE TEMPERATURE HIGH",
        "ATC POSITION NOT REACHED",
        "TOOL CLAMP NOT CONFIRMED",
        "SAFETY DOOR OPEN",
    }
    assert descriptions == expected_exact

    # Verify machine/status discrete_signals & overall alarm
    machine = client.get("/api/v1/machine/status").json()
    assert machine["overall"] == "alarm"
    door = next(d for d in machine["discrete_signals"] if d["sensor_id"] == "safety_door")
    assert door["raw_bit"] == 0
    assert door["interpreted_state"] == "OPEN"

    # Verify history downsampling respects max_points
    many = [
        {
            "sensor_id": "spindle_temp",
            "value": 40.0 + i * 0.1,
            "timestamp": _iso(t1 + timedelta(seconds=i)),
        }
        for i in range(25)
    ]
    client.post("/api/v1/ingest/readings", json={"readings": many})
    hist = client.get("/api/v1/sensors/spindle_temp/history?max_points=10").json()
    assert hist["source"] == "ingested"
    assert len(hist["points"]) <= 10


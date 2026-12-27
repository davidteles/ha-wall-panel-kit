"""Entry: someone rings → pop-up + phones; Open → the door opens, everything closes."""
from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import CoreState, HomeAssistant
from homeassistant.setup import async_setup_component

from .conftest import settle

BELL, RINGING, LAST = "event.street_panel_doorbell", "input_boolean.entry_ringing", "input_datetime.entry_last_ring"
RELAY, GATE, CAMERA = "switch.intercom_door_release", "cover.gate", "camera.street_panel"


@pytest.fixture
async def entry(hass: HomeAssistant, blueprints):
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"entry_ringing": {}}})
    assert await async_setup_component(hass, "input_datetime", {"input_datetime": {
        "entry_last_ring": {"has_date": True, "has_time": True}}})
    hass.states.async_set(BELL, "unknown", {"event_types": ["ring"], "device_class": "doorbell"})
    hass.states.async_set(RELAY, "off")
    hass.states.async_set(GATE, "closed")
    hass.states.async_set(CAMERA, "idle")
    calls = {
        "popup": async_mock_service(hass, "browser_mod", "popup"),
        "close": async_mock_service(hass, "browser_mod", "close_popup"),
        "phone": async_mock_service(hass, "notify", "phone"),
        "relay_on": async_mock_service(hass, "switch", "turn_on"),
        "relay_off": async_mock_service(hass, "switch", "turn_off"),
        "gate": async_mock_service(hass, "cover", "open_cover"),
    }
    await blueprints(
        scripts={
            "open_building_door": {"alias": "Building door", "use_blueprint": {"path": "entry/entry_open.yaml", "input": {
                "door_name": "Building door", "opener": RELAY, "pulse": 1}}},
            "open_gate": {"alias": "Gate", "use_blueprint": {"path": "entry/entry_open.yaml", "input": {
                "door_name": "Gate", "opener": GATE}}},
        },
        automations=[{"alias": "entry ring", "use_blueprint": {"path": "entry/entry_ring.yaml", "input": {
            "name": "Building door", "ring": [BELL, "binary_sensor.flat_doorbell"], "ringing": RINGING, "last_ring": LAST,
            "doors": ["script.open_building_door", "script.open_gate"], "camera": CAMERA,
            "ring_time": {"seconds": 90}, "popup_browsers": "wall-tablet, kitchen-tablet",
            "notify_action": "notify.phone", "phone_page": "/phone-home/entry"}}}],
    )
    return calls


async def ring(hass, event_type="ring", at="2026-11-19T10:00:00.000+00:00"):
    hass.states.async_set(BELL, at, {"event_types": ["ring"], "event_type": event_type, "device_class": "doorbell"})
    await settle(hass)


async def tap(hass, message, title):
    """Press a button of a phone notification."""
    action = next(a["action"] for a in message.data["data"]["actions"] if a["title"] == title)
    hass.bus.async_fire("mobile_app_notification_action", {"action": action})
    await settle(hass)


async def test_ring_opens_the_popup_and_notifies(hass, entry):
    await ring(hass)
    assert hass.states.get(RINGING).state == "on"
    assert hass.states.get(LAST).state not in ("unknown", "")
    popup = entry["popup"][0].data
    assert popup["browser_id"] == ["wall-tablet", "kitchen-tablet"]
    assert popup["title"] == "🔔 Building door" and popup["timeout"] == 90000
    stack = popup["content"]["cards"]
    assert stack[0] == {"type": "picture-entity", "entity": CAMERA, "camera_view": "live", "show_name": False, "show_state": False}
    names = [b["name"] for b in stack[1]["cards"]]
    assert names == ["Open building door", "Open gate", "Dismiss"]
    assert stack[1]["cards"][0]["tap_action"]["confirmation"]["text"] == "Open the building door?"
    msg = entry["phone"][0].data
    assert msg["title"] == "🔔 Someone at the building door"
    assert msg["data"]["image"] == f"/api/camera_proxy/{CAMERA}"
    assert msg["data"]["push"] == {"interruption-level": "time-sensitive"}
    assert [a["title"] for a in msg["data"]["actions"]] == ["Open building door", "Open gate"]
    assert all(a["authenticationRequired"] for a in msg["data"]["actions"]), "Face ID before opening"


async def test_phone_open_pulses_the_relay_and_closes_everything(hass, entry, later):
    await ring(hass)
    await tap(hass, entry["phone"][0], "Open building door")
    assert len(entry["relay_on"]) == 1 and entry["relay_on"][0].data["entity_id"] in ([RELAY], RELAY)
    assert not entry["relay_off"], "the relay stays on for the pulse"
    await later(seconds=1.5)
    await settle(hass)
    assert len(entry["relay_off"]) == 1
    assert hass.states.get(RINGING).state == "on", "the pop-up stays a moment after opening"
    assert entry["phone"][-1].data["title"] == "➡️ Open sent to Building door", "no sensor confirms it: say sent, not opened"
    assert entry["phone"][-1].data["data"]["push"] == {"interruption-level": "passive"}
    assert "actions" not in entry["phone"][-1].data["data"], "no more Open buttons"
    await later(seconds=10)
    await settle(hass)
    assert hass.states.get(RINGING).state == "off"
    assert entry["close"] and entry["close"][-1].data["browser_id"] == ["wall-tablet", "kitchen-tablet"]


async def test_popup_button_opens_the_gate(hass, entry, later):
    await ring(hass)
    await hass.services.async_call("script", "turn_on", {"entity_id": "script.open_gate"}, blocking=True)
    await settle(hass)
    assert len(entry["gate"]) == 1
    await later(seconds=11)
    await settle(hass)
    assert hass.states.get(RINGING).state == "off"


async def test_nobody_answers_the_popup_closes_after_the_ring_time(hass, entry, later):
    await ring(hass)
    await later(seconds=91)
    await settle(hass)
    assert hass.states.get(RINGING).state == "off"
    assert entry["close"], "pop-up closed"
    assert entry["phone"][-1].data.get("message") != "clear_notification", "a missed ring stays on the phone"


async def test_dismiss_on_the_dashboard_closes_the_popup(hass, entry):
    await ring(hass)
    await hass.services.async_call("input_boolean", "turn_off", {"entity_id": RINGING}, blocking=True)
    await settle(hass)
    assert entry["close"]


async def test_other_doorbell_events_and_blips_do_not_ring(hass, entry):
    hass.states.async_set(BELL, "unavailable")
    await settle(hass)
    hass.states.async_set(BELL, "2026-11-19T09:00:00.000+00:00", {"event_types": ["ring"], "event_type": "ring"})
    await settle(hass)
    assert not entry["popup"], "coming back from unavailable is not a ring"
    hass.states.async_set(BELL, "2026-11-19T09:05:00.000+00:00", {"event_types": ["ring", "motion"], "event_type": "motion"})
    await settle(hass)
    assert not entry["popup"]


async def test_binary_sensor_doorbell_rings(hass, entry):
    hass.states.async_set("binary_sensor.flat_doorbell", "off")
    await settle(hass)
    hass.states.async_set("binary_sensor.flat_doorbell", "on")
    await settle(hass)
    assert hass.states.get(RINGING).state == "on" and len(entry["popup"]) == 1


async def test_other_phone_buttons_are_ignored(hass, entry):
    await ring(hass)
    hass.bus.async_fire("mobile_app_notification_action", {"action": "LAUNDRY_DONE"})
    await settle(hass)
    assert hass.states.get(RINGING).state == "on" and not entry["relay_on"]


async def test_lock_with_open_support_uses_open(hass, blueprints):
    opened = async_mock_service(hass, "lock", "open")
    unlocked = async_mock_service(hass, "lock", "unlock")
    hass.states.async_set("lock.strike", "locked", {"supported_features": 1})
    hass.states.async_set("lock.flat", "locked", {"supported_features": 0})
    await blueprints(scripts={
        "strike": {"use_blueprint": {"path": "entry/entry_open.yaml", "input": {"opener": "lock.strike"}}},
        "flat": {"use_blueprint": {"path": "entry/entry_open.yaml", "input": {"opener": "lock.flat"}}}})
    await hass.services.async_call("script", "strike", {}, blocking=True)
    await hass.services.async_call("script", "flat", {}, blocking=True)
    assert len(opened) == 1 and len(unlocked) == 1


@pytest.mark.parametrize("confirm,before,after,title", [
    ("binary_sensor.front_contact", "off", "on", "✅ Front door opened"),
    ("binary_sensor.front_contact", "off", "off", "⚠️ Front door: open was sent, but it didn't confirm"),
    # Already open before the tap: nothing can be confirmed (review P1: a level check said "opened" at once).
    ("binary_sensor.front_contact", "on", "on", "➡️ Open sent to Front door (it already showed open)"),
    # A lock only proves the latch is free, not that the door opened.
    ("lock.front", "locked", "unlocked", "🔓 Front door unlocked"),
    ("cover.gate", "closed", "opening", "↗️ Front door opening"),
])
async def test_confirmation_sensor_decides_what_the_phones_say(hass, blueprints, later, confirm, before, after, title):
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"entry_ringing": {}}})
    phone = async_mock_service(hass, "notify", "phone")
    async_mock_service(hass, "lock", "unlock")
    hass.states.async_set("lock.front", "locked", {"supported_features": 0})
    hass.states.async_set(confirm, before)
    hass.states.async_set(BELL, "unknown", {"event_types": ["ring"], "device_class": "doorbell"})
    await blueprints(
        scripts={"open_front": {"use_blueprint": {"path": "entry/entry_open.yaml", "input": {
            "door_name": "Front door", "opener": "lock.front", "confirm": confirm, "confirm_seconds": 5}}}},
        automations=[{"alias": "entry ring", "use_blueprint": {"path": "entry/entry_ring.yaml", "input": {
            "name": "Front door", "ring": [BELL], "ringing": RINGING, "doors": ["script.open_front"],
            "notify_action": "notify.phone"}}}])
    await hass.services.async_call("script", "turn_on", {"entity_id": "script.open_front"}, blocking=True)
    await settle(hass)
    hass.states.async_set(confirm, after)
    await later(seconds=6)
    await settle(hass)
    assert phone and phone[-1].data["title"] == title


@pytest.mark.parametrize("confirm,before,after,expected", [
    (None, None, None, "Open sent to Front door"),
    ("binary_sensor.front_contact", "off", "on", "✓ Front door opened"),
    ("binary_sensor.front_contact", "on", "on", "Open sent to Front door"),   # already open before the tap
    ("lock.front", "locked", "unlocked", "🔓 Front door unlocked"),
])
async def test_tablet_header_says_only_what_is_confirmed(hass, freezer, confirm, before, after, expected):
    """The built-in pop-up's header (render.py) follows the same rule as the phones."""
    import importlib.util
    from datetime import timedelta
    from pathlib import Path

    from homeassistant.helpers.template import Template
    from homeassistant.util import dt as dt_util

    spec = importlib.util.spec_from_file_location("render", Path(__file__).resolve().parents[2] / "tools" / "render.py")
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)
    door = {"name": "Front door", "open": "script.open_front"}
    if confirm:
        door["confirm"] = confirm
        hass.states.async_set(confirm, before)
    e = {"ringing": RINGING, "doors": [door]}
    header = render.entry_overlay({"entry": e})[0]["card"]["cards"][0]
    freezer.tick(5)
    hass.states.async_set("script.open_front", "off", {"last_triggered": dt_util.utcnow()})
    freezer.tick(2)
    if confirm and after != before:
        hass.states.async_set(confirm, after)
    assert Template(header["primary"], hass).async_render() == expected
    freezer.tick(timedelta(seconds=40))
    assert Template(header["primary"], hass).async_render() == "Someone's at the door"


async def test_a_phone_button_opens_only_its_own_door(hass, blueprints):
    """Two doorbells, two automations: Open on one of them must never open the other door."""
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"street": {}, "flat": {}}})
    opened = async_mock_service(hass, "button", "press")
    phone = async_mock_service(hass, "notify", "phone")
    for door in ("street", "flat"):
        hass.states.async_set(f"binary_sensor.{door}_bell", "off")
        hass.states.async_set(f"button.{door}_door", "unknown")
    await blueprints(
        scripts={f"open_{door}": {"alias": f"{door} door", "use_blueprint": {"path": "entry/entry_open.yaml", "input": {
            "door_name": door, "opener": f"button.{door}_door"}}} for door in ("street", "flat")},
        automations=[{"alias": f"{door} bell", "use_blueprint": {"path": "entry/entry_ring.yaml", "input": {
            "name": door, "ring": [f"binary_sensor.{door}_bell"], "ringing": f"input_boolean.{door}",
            "doors": [f"script.open_{door}"], "notify_action": "notify.phone"}}} for door in ("street", "flat")])
    hass.states.async_set("binary_sensor.flat_bell", "on")
    await settle(hass)
    await tap(hass, phone[0], "Open flat door")
    assert [call.data["entity_id"] for call in opened] == [["button.flat_door"]]


async def test_a_restart_during_a_ring_clears_the_red_card(hass, blueprints):
    hass.set_state(CoreState.not_running)
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"entry_ringing": {}}})
    await blueprints(automations=[{"alias": "entry ring", "use_blueprint": {"path": "entry/entry_ring.yaml", "input": {
        "ring": [BELL], "ringing": RINGING}}}])
    await hass.services.async_call("input_boolean", "turn_on", {"entity_id": RINGING}, blocking=True)
    await hass.async_start()
    await settle(hass)
    assert hass.states.get(RINGING).state == "off"

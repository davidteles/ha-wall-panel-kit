"""Admin mode, notes, rain and Leaving, also when Home Assistant restarts or a service is offline."""
from __future__ import annotations

import sys
from types import ModuleType
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import CoreState, HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.setup import async_setup_component

from .conftest import settle

ADMIN, NOTE, NOTE_FROM = "input_boolean.panel_admin", "input_text.panel_note", "input_text.panel_note_from"
RAIN, WEATHER = "input_text.rain_at", "weather.home"
TIMER, ALARM = "timer.leaving", "alarm_control_panel.home"
HALL, KITCHEN, OUTSIDE = "light.hall", "light.kitchen", "light.outside"


def _use(path: str, **inputs) -> dict:
    return {"alias": path, "use_blueprint": {"path": path, "input": inputs}}


async def _text(hass: HomeAssistant, entity: str, value: str) -> None:
    await hass.services.async_call("input_text", "set_value", {"entity_id": entity, "value": value}, blocking=True)


# -- admin mode ---------------------------------------------------------------------------------


async def _admin(hass: HomeAssistant, blueprints) -> None:
    assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"panel_admin": {}}})
    await blueprints(automations=[_use("admin_timeout.yaml", admin=ADMIN)])
    await hass.services.async_call("input_boolean", "turn_on", {"entity_id": ADMIN}, blocking=True)


async def test_admin_mode_switches_itself_off(hass, blueprints, later):
    await _admin(hass, blueprints)
    await later(minutes=9)
    assert hass.states.get(ADMIN).state == "on"
    await later(minutes=1, seconds=1)
    assert hass.states.get(ADMIN).state == "off"


async def test_admin_mode_ends_when_home_assistant_restarts(hass, blueprints):
    hass.set_state(CoreState.not_running)
    await _admin(hass, blueprints)
    await hass.async_start()
    await settle(hass)
    assert hass.states.get(ADMIN).state == "off"


# -- notes --------------------------------------------------------------------------------------


@pytest.fixture
async def note(hass: HomeAssistant, blueprints):
    """Set up the note. Returns say(), which stands in for Assist hearing "leave a note …"."""
    heard = {}

    async def _attach(hass, config, action, info):
        heard["note"] = action
        return lambda: None

    async def _validate(hass, config):
        return config

    package, trigger = ModuleType("conversation"), ModuleType("conversation.trigger")
    trigger.async_attach_trigger, trigger.async_validate_trigger_config = _attach, _validate
    name = "homeassistant.components.conversation"

    async def _setup():
        assert await async_setup_component(hass, "input_text", {"input_text": {
            "panel_note": {"max": 255}, "panel_note_from": {}}})
        await blueprints(automations=[_use("note_by_voice.yaml", note=NOTE, note_from=NOTE_FROM)])

        async def say(message: str) -> str:
            result = await heard["note"]({"trigger": {
                "platform": "conversation", "id": "voice", "slots": {"message": message}, "device_id": None}})
            await settle(hass)
            return result.conversation_response
        return say

    with patch.dict(sys.modules, {name: package, f"{name}.trigger": trigger}):
        yield _setup


async def test_a_spoken_note_shows_and_clears_after_a_day(hass, note, later):
    say = await note()
    assert await say("buy milk") == "Done — it's on the wall panel."
    assert hass.states.get(NOTE).state == "buy milk"
    await later(hours=23, minutes=50)
    assert hass.states.get(NOTE).state == "buy milk"
    await later(minutes=11)
    assert hass.states.get(NOTE).state == "" and hass.states.get(NOTE_FROM).state == ""


async def test_a_note_from_before_a_restart_clears_too(hass, note, later):
    hass.set_state(CoreState.not_running)
    await note()
    await _text(hass, NOTE, "buy milk")
    await _text(hass, NOTE_FROM, "Alex's phone")
    await hass.async_start()
    await settle(hass)
    await later(hours=12)
    assert hass.states.get(NOTE).state == "buy milk"
    for _ in range(50):
        await later(minutes=15)
    assert hass.states.get(NOTE).state == "" and hass.states.get(NOTE_FROM).state == ""


# -- rain ---------------------------------------------------------------------------------------


@pytest.fixture
async def rain(hass: HomeAssistant, blueprints) -> dict:
    assert await async_setup_component(hass, "input_text", {"input_text": {"rain_at": {}}})
    hass.states.async_set(WEATHER, "cloudy")
    answer: dict = {"forecast": []}

    async def _forecasts(call: ServiceCall) -> dict:
        if answer["forecast"] is None:
            raise HomeAssistantError("the weather service is down")
        return {WEATHER: {"forecast": answer["forecast"]}} if answer["forecast"] != "nothing" else {}

    hass.services.async_register("weather", "get_forecasts", _forecasts, supports_response=SupportsResponse.ONLY)
    await blueprints(automations=[_use("rain_soon.yaml", weather=WEATHER, target=RAIN)])
    return answer


def _hour(hour: int, condition: str) -> dict:
    return {"datetime": f"2026-06-01T{hour:02d}:00:00+00:00", "condition": condition, "precipitation_probability": 0}


async def test_first_rain_and_dry_again(hass, rain, later):
    rain["forecast"] = [_hour(15, "cloudy"), _hour(16, "cloudy"), _hour(17, "rainy")]
    await later(minutes=15)
    assert hass.states.get(RAIN).state == "10:00"  # 17:00 UTC in the test's time zone
    rain["forecast"] = [_hour(15, "cloudy"), _hour(16, "cloudy"), _hour(17, "cloudy")]
    await later(minutes=15)
    assert hass.states.get(RAIN).state == ""


@pytest.mark.parametrize("offline", [None, "nothing"])
async def test_an_old_rain_time_does_not_stay_when_the_weather_is_offline(hass, rain, later, offline):
    rain["forecast"] = [_hour(16, "rainy")]
    await later(minutes=15)
    assert hass.states.get(RAIN).state == "09:00"
    rain["forecast"] = offline
    await later(minutes=15)
    assert hass.states.get(RAIN).state == "09:00", "one failed look doesn't hide a rain warning"
    for _ in range(5):
        await later(minutes=15)
    assert hass.states.get(RAIN).state == ""


# -- Leaving ------------------------------------------------------------------------------------


@pytest.fixture
async def leaving(hass: HomeAssistant, blueprints) -> dict:
    for light in (HALL, KITCHEN):
        hass.states.async_set(light, "on")
    hass.states.async_set(OUTSIDE, "off")
    hass.states.async_set("sun.sun", "above_horizon")
    hass.states.async_set(ALARM, "disarmed")
    hass.states.async_set(TIMER, "idle")
    calls = {
        "arm": async_mock_service(hass, "alarm_control_panel", "alarm_arm_away"),
        "phone": async_mock_service(hass, "notify", "phone"),
        "off": async_mock_service(hass, "light", "turn_off"),
        "on": async_mock_service(hass, "light", "turn_on"),
        "snapshot": async_mock_service(hass, "scene", "create"),
        "forget": async_mock_service(hass, "scene", "delete"),
        "restore": async_mock_service(hass, "scene", "turn_on"),
        "timer": async_mock_service(hass, "timer", "start"),
    }
    await blueprints(
        scripts={"leaving": {"use_blueprint": {"path": "leaving_button.yaml", "input": {
            "lights": [KITCHEN, HALL], "way_out": [HALL], "outside": OUTSIDE, "timer": TIMER, "alarm": ALARM}}}},
        automations=[_use("leaving_countdown.yaml", timer=TIMER, way_out=[HALL], outside=OUTSIDE, alarm=ALARM,
                          notify_action="notify.phone")])
    return calls


async def _press(hass: HomeAssistant) -> None:
    await hass.services.async_call("script", "leaving", blocking=True)
    await settle(hass)


async def _countdown_over(hass: HomeAssistant) -> None:
    hass.bus.async_fire("timer.finished", {"entity_id": TIMER})
    await settle(hass)


def _lights(calls: list[ServiceCall]) -> set[str]:
    return {entity for call in calls for entity in call.data["entity_id"]}


async def test_leaving_keeps_the_way_out_lit(hass, leaving):
    """Also when the hall light is in both lists."""
    await _press(hass)
    assert _lights(leaving["off"]) == {KITCHEN}
    assert set(leaving["snapshot"][0].data["snapshot_entities"]) == {KITCHEN, HALL}
    assert len(leaving["timer"]) == 1


async def test_a_second_press_does_not_forget_what_was_on(hass, leaving):
    await _press(hass)
    hass.states.async_set(KITCHEN, "off")
    hass.states.async_set(TIMER, "active")
    await _press(hass)
    assert len(leaving["snapshot"]) == 1, "Cancel must still bring the kitchen light back"
    assert not leaving["forget"]
    assert len(leaving["timer"]) == 2, "the countdown starts again"


async def test_an_old_snapshot_is_not_brought_back(hass, leaving):
    """Nothing is on now, and a snapshot of another day is still there."""
    for light in (HALL, KITCHEN):
        hass.states.async_set(light, "off")
    hass.states.async_set("scene.before_leaving", "2026-05-31T10:00:00+00:00")
    await _press(hass)
    assert not leaving["snapshot"] and len(leaving["forget"]) == 1


async def test_leaving_with_the_alarm_offline_still_counts_down(hass, leaving):
    hass.states.async_set(ALARM, "unavailable")
    await _press(hass)
    assert len(leaving["timer"]) == 1 and HALL not in _lights(leaving["off"]), "not left in the dark"


async def test_countdown_arms_and_switches_the_way_out_off(hass, leaving, later):
    hass.states.async_set(OUTSIDE, "on")
    await _countdown_over(hass)
    assert len(leaving["arm"]) == 1 and _lights(leaving["off"]) == {HALL}
    hass.states.async_set(ALARM, "arming")
    await later(minutes=3, seconds=1)
    assert OUTSIDE in _lights(leaving["off"]), "an exit delay doesn't keep the outside light on"
    hass.states.async_set(ALARM, "armed_away")
    await later(minutes=6)
    assert not leaving["phone"]


@pytest.mark.parametrize(("state", "text"), [("disarmed", "not on"), ("unavailable", "Couldn't confirm")])
async def test_you_are_told_when_the_alarm_is_not_on(hass, leaving, later, state, text):
    hass.states.async_set(ALARM, state)
    await _countdown_over(hass)
    await later(seconds=16)
    assert len(leaving["phone"]) == 1 and text in leaving["phone"][0].data["title"]


async def test_you_are_told_when_the_alarm_gives_up_after_its_exit_delay(hass, leaving, later):
    await _countdown_over(hass)
    hass.states.async_set(ALARM, "arming")
    await later(seconds=40)
    assert not leaving["phone"]
    hass.states.async_set("binary_sensor.back_door", "on", {"friendly_name": "Back door"})
    hass.states.async_set(ALARM, "disarmed", {"open_sensors": {"binary_sensor.back_door": "on"}})
    await settle(hass)
    assert len(leaving["phone"]) == 1 and "Back door" in leaving["phone"][0].data["message"]


async def test_no_message_without_an_alarm(hass, blueprints, later):
    phone = async_mock_service(hass, "notify", "phone")
    await blueprints(automations=[_use("leaving_countdown.yaml", timer=TIMER, notify_action="notify.phone")])
    await _countdown_over(hass)
    await later(minutes=6)
    assert not phone

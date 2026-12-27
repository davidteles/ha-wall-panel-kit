"""Kiosk Satellite rules, with a tablet that drops off the Wi-Fi and a Home Assistant that restarts."""
from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import CoreState, HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component

from .conftest import settle

HOLD, HELD, SCREEN = "switch.tablet_hold_mode", "input_boolean.tablet_held", "light.tablet_screen"
KIOSK, POLICY = "switch.tablet_kiosk_mode", "input_select.kiosk_mode_policy"
SCHEDULE, MODE, STYLE = "switch.tablet_screensaver_schedule", "select.tablet_screensaver_mode", "input_select.screensaver_style"
PAGE, CAMERA = "sensor.tablet_current_page", "camera.tablet"
ALARM, LEAVING, VOICE, ZONE = "alarm_control_panel.home", "timer.leaving", "assist_satellite.tablet", "zone.home"
PHOTOS = "Home Assistant Media"


def _use(path: str, **inputs) -> dict:
    return {"alias": path, "use_blueprint": {"path": f"kiosk_satellite/{path}", "input": inputs}}


@pytest.fixture
def tablet(hass: HomeAssistant):
    """Does what it is told and shows it, but only while it is online. Returns what reached it."""
    done: list[tuple[str, str]] = []

    def _service(domain: str, service: str, state: str | None) -> None:
        async def _act(call: ServiceCall) -> None:
            entities = call.data["entity_id"]
            for entity in [entities] if isinstance(entities, str) else entities:
                old = hass.states.get(entity)
                if old is None or old.state == "unavailable":
                    continue  # as Home Assistant does
                new = state or call.data["option"]
                done.append((entity, new))
                hass.states.async_set(entity, new, old.attributes)
        hass.services.async_register(domain, service, _act)

    for domain in ("switch", "light"):
        _service(domain, "turn_on", "on")
        _service(domain, "turn_off", "off")
    _service("select", "select_option", None)
    return done


def _offline(hass: HomeAssistant, *entities: str) -> dict[str, str]:
    before = {entity: hass.states.get(entity).state for entity in entities}
    for entity in entities:
        hass.states.async_set(entity, "unavailable")
    return before


def _online(hass: HomeAssistant, before: dict[str, str]) -> None:
    for entity, state in before.items():
        hass.states.async_set(entity, state)


# -- keep awake ---------------------------------------------------------------------------------


@pytest.fixture
async def awake(hass: HomeAssistant, blueprints, tablet):
    async def _setup() -> None:
        assert await async_setup_component(hass, "input_boolean", {"input_boolean": {"tablet_held": {}}})
        for entity, state in ((HOLD, "off"), (SCREEN, "off"), (ALARM, "armed_away"), (LEAVING, "idle"), (VOICE, "idle")):
            hass.states.async_set(entity, state)
        await blueprints(automations=[_use("keep_awake.yaml", hold_switch=HOLD, screen_light=[SCREEN], held_flag=HELD,
                                           alarm=[ALARM], timers=[LEAVING], satellites=[VOICE])])
    return _setup


def _state(hass: HomeAssistant, entity: str) -> str:
    return hass.states.get(entity).state


async def test_held_while_the_alarm_counts_down(hass, awake, later):
    await awake()
    hass.states.async_set(ALARM, "pending")
    await settle(hass)
    assert _state(hass, HOLD) == "on" and _state(hass, SCREEN) == "on"
    hass.states.async_set(ALARM, "disarmed")
    await later(seconds=19)
    assert _state(hass, HOLD) == "on"
    await later(seconds=2)
    assert _state(hass, HOLD) == "off" and _state(hass, HELD) == "off"


async def test_a_hold_by_hand_is_left_alone(hass, awake, later):
    await awake()
    hass.states.async_set(HOLD, "on")
    hass.states.async_set(LEAVING, "active")
    await settle(hass)
    assert _state(hass, HELD) == "off"
    hass.states.async_set(LEAVING, "idle")
    await later(seconds=30)
    assert _state(hass, HOLD) == "on"


async def test_a_restart_does_not_leave_the_screen_on(hass, awake, later):
    hass.set_state(CoreState.not_running)
    await awake()
    await hass.services.async_call("input_boolean", "turn_on", {"entity_id": HELD}, blocking=True)
    hass.states.async_set(HOLD, "on")
    await hass.async_start()
    await settle(hass)
    await later(seconds=21)
    assert _state(hass, HOLD) == "off" and _state(hass, HELD) == "off"


async def test_released_later_when_the_tablet_was_offline(hass, awake, later):
    await awake()
    hass.states.async_set(ALARM, "pending")
    await settle(hass)
    before = _offline(hass, HOLD, SCREEN)
    hass.states.async_set(ALARM, "disarmed")
    await later(seconds=30)
    _online(hass, before)
    await later(seconds=21)
    assert _state(hass, HOLD) == "off" and _state(hass, HELD) == "off"


async def test_held_when_the_tablet_comes_back_during_the_countdown(hass, awake, later):
    await awake()
    before = _offline(hass, HOLD, SCREEN)
    hass.states.async_set(LEAVING, "active")
    await settle(hass)
    _online(hass, before)
    await settle(hass)
    assert _state(hass, HOLD) == "on" and _state(hass, HELD) == "on"


# -- kiosk mode ---------------------------------------------------------------------------------


@pytest.fixture
async def policy(hass: HomeAssistant, blueprints, tablet):
    hass.states.async_set(KIOSK, "on")
    hass.states.async_set(POLICY, "Auto")
    await blueprints(automations=[_use("kiosk_mode_policy.yaml", kiosk_switch=KIOSK, policy=POLICY)])


async def test_auto_comes_back_after_ten_minutes(hass, policy, later):
    hass.states.async_set(KIOSK, "off")
    await later(minutes=9)
    assert _state(hass, KIOSK) == "off"
    await later(minutes=1, seconds=1)
    assert _state(hass, KIOSK) == "on"


async def test_always_off_chosen_while_the_tablet_was_offline(hass, policy):
    before = _offline(hass, KIOSK)
    hass.states.async_set(POLICY, "Always off")
    await settle(hass)
    _online(hass, before)
    await settle(hass)
    assert _state(hass, KIOSK) == "off"


async def test_a_dropout_does_not_shorten_the_ten_minutes(hass, policy, later):
    hass.states.async_set(KIOSK, "off")
    await settle(hass)
    before = _offline(hass, KIOSK)
    await later(minutes=1)
    _online(hass, before)
    await later(minutes=9)
    assert _state(hass, KIOSK) == "off"
    await later(minutes=2)
    assert _state(hass, KIOSK) == "on"


# -- screensaver --------------------------------------------------------------------------------


@pytest.fixture
async def saver(hass: HomeAssistant, blueprints, tablet):
    for entity, state in ((SCHEDULE, "on"), (MODE, PHOTOS), (SCREEN, "on"), (STYLE, "Auto"), (ZONE, "1"), (PAGE, "/home"),
                          ("input_boolean.guest", "off")):
        hass.states.async_set(entity, state)
    await blueprints(automations=[_use(
        "screensaver_style.yaml", style=STYLE, schedule_switch=SCHEDULE, mode_select=MODE, screen_light=SCREEN,
        guest_switch="input_boolean.guest", current_page=PAGE)])
    return tablet


@pytest.mark.parametrize(("style", "mode", "schedule"), [
    ("No photos", "Clock", "off"), ("Photos day and night", PHOTOS, "off"), ("Screen off", "Black", "off")])
async def test_each_style_and_back_to_auto(hass, saver, style, mode, schedule):
    hass.states.async_set(STYLE, style)
    await settle(hass)
    assert (_state(hass, MODE), _state(hass, SCHEDULE), _state(hass, SCREEN)) == (mode, schedule, "on")
    hass.states.async_set(STYLE, "Auto")
    await settle(hass)
    assert (_state(hass, MODE), _state(hass, SCHEDULE)) == (PHOTOS, "on")


async def test_black_and_off_while_nobody_is_home(hass, saver, later):
    hass.states.async_set(ZONE, "0")
    await later(minutes=3, seconds=1)
    assert (_state(hass, MODE), _state(hass, SCHEDULE), _state(hass, SCREEN)) == ("Black", "off", "off")
    hass.states.async_set(ZONE, "1")
    await settle(hass)
    assert (_state(hass, MODE), _state(hass, SCHEDULE)) == (PHOTOS, "on")


async def test_a_guest_keeps_the_normal_style_and_the_guest_page_shows_a_clock(hass, saver, later):
    hass.states.async_set("input_boolean.guest", "on")
    hass.states.async_set(ZONE, "0")
    await later(minutes=4)
    assert (_state(hass, MODE), _state(hass, SCREEN)) == (PHOTOS, "on")
    hass.states.async_set(PAGE, "/guest")
    await settle(hass)
    assert (_state(hass, MODE), _state(hass, SCHEDULE)) == ("Clock", "off")


async def test_coming_home_while_the_tablet_was_offline(hass, saver, later):
    hass.states.async_set(ZONE, "0")
    await later(minutes=4)
    before = _offline(hass, MODE, SCHEDULE, SCREEN)
    hass.states.async_set(ZONE, "1")
    await later(minutes=5)
    _online(hass, before)
    await later(seconds=10)
    assert (_state(hass, MODE), _state(hass, SCHEDULE)) == (PHOTOS, "on"), "not black for the rest of the evening"


async def test_a_dropout_alone_changes_nothing(hass, saver, later):
    """At night the tablet's own schedule shows another screensaver: leave that one."""
    hass.states.async_set(MODE, "Clock")
    saver.clear()
    before = _offline(hass, MODE, SCHEDULE, SCREEN)
    await later(minutes=5)
    _online(hass, before)
    await later(seconds=10)
    assert saver == []


# -- photo --------------------------------------------------------------------------------------


@pytest.mark.parametrize(("camera", "title", "photo"), [
    ("idle", "📷 Alarm: tablet camera", True), ("unavailable", "📷 Alarm, but no photo", False)])
async def test_the_alarm_photo_or_why_there_is_none(hass, blueprints, later, camera, title, photo):
    snapshot = async_mock_service(hass, "camera", "snapshot")
    phone = async_mock_service(hass, "notify", "phone")
    hass.states.async_set(ALARM, "armed_away")
    hass.states.async_set(CAMERA, camera)
    await blueprints(automations=[_use("alarm_camera_photo.yaml", alarm=ALARM, camera=CAMERA, notify_actions=["notify.phone"])])
    hass.states.async_set(ALARM, "triggered")
    await later(seconds=5)
    assert [call.data["title"] for call in phone] == [title]
    assert ("image" in phone[0].data["data"]) is photo and bool(snapshot) is photo

"""Tests for tools/render.py: both outputs, navigation, bad input, regeneration."""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("render", ROOT / "tools" / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)

ONE_ROOM = yaml.safe_load((ROOT / "examples" / "one_room.yaml").read_text())
FULL = yaml.safe_load((ROOT / "my_home.example.yaml").read_text())


def all_cards(dashboard: dict):
    """Every card in every view, including cards nested in stacks and conditionals."""
    def walk(obj):
        if isinstance(obj, dict):
            if "type" in obj:
                yield obj
            for value in obj.values():
                yield from walk(value)
        elif isinstance(obj, list):
            for item in obj:
                yield from walk(item)
    for view in dashboard["views"]:
        yield from walk(view.get("sections", []))


def links(dashboard: dict) -> set[str]:
    found = set()
    for card in all_cards(dashboard):
        tap = card.get("tap_action") or {}
        if tap.get("action") == "navigate":
            found.add(tap["navigation_path"])
        for route in card.get("routes", []):
            found.add(route["url"])
    return found


@pytest.mark.parametrize("home", [ONE_ROOM, FULL], ids=["one_room", "full"])
@pytest.mark.parametrize("build,base", [(render.tablet, "/wall-panel"), (render.phone, "/phone-home")])
def test_every_link_points_at_a_page(home, build, base):
    dashboard = build(home)
    pages = {f"{base}/{view['path']}" for view in dashboard["views"]}
    assert links(dashboard), "expected some navigation"
    assert links(dashboard) <= pages, f"links to missing pages: {links(dashboard) - pages}"


@pytest.mark.parametrize("home", [ONE_ROOM, FULL], ids=["one_room", "full"])
def test_phone_never_gets_kiosk_or_screensaver(home):
    phone = render.phone(home)
    assert "kiosk_mode" not in phone and "wallpanel" not in phone


def test_tablet_kiosk_and_screensaver_only_when_asked():
    assert "kiosk_mode" not in render.tablet(ONE_ROOM)
    assert "wallpanel" not in render.tablet(ONE_ROOM)
    full = render.tablet(FULL)
    assert "kiosk_mode" in full and "wallpanel" in full
    # The admin toggle brings the header back.
    assert FULL["tablet"]["admin_toggle"] in full["kiosk_mode"]["hide_header"]


def test_optional_pages_appear_only_when_configured():
    paths = {v["path"] for v in render.tablet(ONE_ROOM)["views"]}
    assert {"home", "rooms", "living-room"} <= paths
    assert not {"security", "energy"} & paths
    full_paths = {v["path"] for v in render.tablet(FULL)["views"]}
    assert {"security", "energy", "entry"} <= full_paths


def test_the_examples_are_valid():
    assert render.check(ONE_ROOM) == []
    assert render.check(FULL) == []


def broken(**changes) -> dict:
    home = copy.deepcopy(ONE_ROOM)
    home.update(changes)
    return home


@pytest.mark.parametrize("home,expected", [
    (broken(weather=None), "'weather' is missing"),
    (broken(rooms=None), "'rooms' is missing"),
    (broken(rooms={"name": "Kitchen"}), "'rooms' must be a list"),
    (broken(rooms=[{"icon": "mdi:sofa"}]), "rooms[0]: every room needs a 'name'"),
    (broken(rooms=[{"name": "Rooms"}]), "rooms[0] (Rooms): the name clashes with the 'rooms' page"),
    (broken(rooms=[{"name": "Kitchen"}, {"name": "kitchen"}]), "rooms[1] (kitchen): same page address as rooms[0] (Kitchen)"),
    (broken(rooms=[{"name": "Kitchen", "lights": "light.kitchen"}]), "rooms[0] (Kitchen) lights: must be a list"),
    (broken(rooms=[{"name": "Kitchen", "lights": ["kitchen lamp"]}]), "rooms[0] (Kitchen) lights[0]: 'kitchen lamp' is not an entity id"),
    (broken(alarm="alarm panel"), "alarm: 'alarm panel' is not an entity id"),
    (broken(people=["person.alex", "Sam"]), "people[1]: 'Sam' is not an entity id"),
    (broken(entry={"doors": [{"name": "Door", "open": "script.open"}]}), "entry: 'ringing' is missing"),
    (broken(laundry={"place": "input_select.p", "script": "script.s"}), "laundry: 'waiting' is missing"),
    (broken(laundry={"waiting": "input_boolean.w", "place": "input_select.p"}), "laundry: with 'place', also set 'script'"),
    (broken(laundry={"waiting": "input_boolean.w", "place": "input_select.p", "script": "automation.x"}), "laundry script: 'automation.x' must be a script"),
    (broken(entry={"ringing": "input_boolean.r"}), "entry doors: list at least one door"),
    (broken(entry={"ringing": "input_boolean.r", "popup": "modal", "doors": [{"name": "D", "open": "script.o"}]}), "entry popup: 'modal'"),
    (broken(entry={"ringing": "input_boolean.r", "doors": [{"name": "Door"}]}), "entry doors[0]: needs a 'name' and an 'open' entity"),
    (broken(entry={"ringing": "input_boolean.r", "doors": [{"name": "Door", "open": "switch.relay"}]}),
     "entry doors[0] (Door): 'open' must be a script, lock, button or cover"),
])
def test_bad_input_names_the_key(home, expected):
    errors = render.check(home)
    assert any(expected in e for e in errors), errors


def test_all_problems_are_reported_at_once():
    home = broken(weather=None, alarm="nope", rooms=[{"name": "Home"}, {"name": "Den", "covers": ["blind"]}])
    assert len(render.check(home)) == 4


def test_regenerating_keeps_the_previous_version(tmp_path):
    render.write(ONE_ROOM, tmp_path)
    first = (tmp_path / "tablet.yaml").read_text()
    bigger = copy.deepcopy(ONE_ROOM)
    bigger["rooms"].append({"name": "Kitchen", "lights": ["light.kitchen"]})
    render.write(bigger, tmp_path)
    assert (tmp_path / "previous" / "tablet.yaml").read_text() == first
    assert (tmp_path / "previous" / "phone.yaml").exists()
    assert "Kitchen" in (tmp_path / "tablet.yaml").read_text()


def test_output_is_valid_yaml(tmp_path):
    for path in render.write(FULL, tmp_path):
        assert yaml.safe_load(path.read_text())["views"]


def test_one_light_is_singular():
    """'1 light on', not '1 lights on', in the summary tile and the attention strip."""
    cards = list(all_cards(render.tablet(FULL)))
    summary = next(c for c in cards if c.get("secondary") == "Tap to turn all off")
    assert "'light' if n == 1 else 'lights'" in summary["primary"]
    strip = next(c for c in cards if c.get("type") == "markdown" and "nobody home" in c.get("content", ""))
    assert "' light' if on == 1 else ' lights'" in strip["content"]


ENTRY = FULL["entry"]


@pytest.mark.parametrize("build,base", [(render.tablet, "/wall-panel"), (render.phone, "/phone-home")])
def test_entry_page_and_strip(build, base):
    dash = build(FULL)
    page = next(v for v in dash["views"] if v["path"] == "entry")
    cards = list(all_cards({"views": [page]}))
    assert any(c.get("type") == "picture-entity" and c.get("camera_view") == "live" for c in cards)
    buttons = [c for c in cards if (c.get("tap_action") or {}).get("confirmation")]
    assert [b["primary"] for b in buttons][-2:] == ["Building door", "Gate"]
    assert all(b["tap_action"]["perform_action"] == "script.turn_on" for b in buttons)
    home = next(v for v in dash["views"] if v["path"] == "home")
    strip = next(c for c in all_cards({"views": [home]}) if c.get("type") == "markdown" and "nobody home" in c.get("content", ""))
    assert "🔔 Someone at the building door" in strip["content"]


def is_entry_popup(c):
    return c.get("type") == "custom:mod-card" and any(v.get("state") == "on" for v in c.get("visibility", []))


@pytest.mark.parametrize("build", [render.tablet, render.phone])
def test_built_in_popup_covers_every_page_while_ringing(build):
    dash = build(FULL)
    for view in dash["views"]:
        overlays = [c for c in view["sections"][0]["cards"] if is_entry_popup(c)]
        assert len(overlays) == 1, f"{view['path']}: expected the entry pop-up"
        o = overlays[0]
        assert o["visibility"] == [{"condition": "state", "entity": FULL["entry"]["ringing"], "state": "on"}]
        assert "position: fixed" in o["card_mod"]["style"]["."]
        names = [c["primary"] for c in o["card"]["cards"][-1]["cards"]]
        assert names == ["Building door", "Gate", "Dismiss"]
    assert not any(c.get("primary") == "Someone at the building door" and c.get("type") == "custom:mushroom-template-card"
                   and "navigation_path" in str(c.get("tap_action")) for c in all_cards(dash)), "no extra red card"


def test_browser_mod_popup_gets_the_red_home_card_instead():
    home = copy.deepcopy(FULL)
    home["entry"]["popup"] = "browser_mod"
    dash = render.tablet(home)
    assert not any(is_entry_popup(c) for c in all_cards(dash))
    ring = next(c for c in all_cards(dash) if c.get("primary") == "Someone at the building door")
    assert ring["tap_action"]["navigation_path"] == "/wall-panel/entry"


def test_entry_talk_stream_uses_webrtc_with_the_microphone():
    home = copy.deepcopy(FULL)
    home["entry"]["talk_stream"] = "street_panel"
    page = next(v for v in render.tablet(home)["views"] if v["path"] == "entry")
    cam = next(c for c in all_cards({"views": [page]}) if c["type"] == "custom:webrtc-camera")
    assert cam["url"] == "street_panel" and "microphone" in cam["media"]


def test_lock_opener_uses_lock_open():
    home = copy.deepcopy(FULL)
    home["entry"]["doors"] = [{"name": "Front door", "open": "lock.front_door"}]
    page = next(v for v in render.tablet(home)["views"] if v["path"] == "entry")
    button = next(c for c in page["sections"][0]["cards"] if c.get("primary") == "Front door")
    assert button["tap_action"]["perform_action"] == "lock.open" and button["grid_options"]["columns"] == 12


def test_one_door_gives_two_wide_buttons_two_doors_three():
    home = copy.deepcopy(FULL)
    home["entry"]["doors"] = home["entry"]["doors"][:1]
    o = next(c for c in all_cards(render.tablet(home)) if is_entry_popup(c))
    row = o["card"]["cards"][-1]
    assert row["columns"] == 2 and [c["primary"] for c in row["cards"]] == ["Building door", "Dismiss"]
    o = next(c for c in all_cards(render.tablet(FULL)) if is_entry_popup(c))
    assert o["card"]["cards"][-1]["columns"] == 3


def test_quick_replies_speak_through_the_doorbell():
    home = copy.deepcopy(FULL)
    home["entry"].update(speaker="media_player.doorbell_speaker", tts="tts.home", replies=["Coming!", "Leave it at the door"])
    dash = render.tablet(home)
    o = next(c for c in all_cards(dash) if is_entry_popup(c))
    chips = o["card"]["cards"][2]["chips"]
    assert [c["content"] for c in chips] == ["Coming!", "Leave it at the door"]
    assert chips[0]["tap_action"] == {"action": "perform-action", "perform_action": "tts.speak", "target": {"entity_id": "tts.home"},
                                      "data": {"media_player_entity_id": "media_player.doorbell_speaker", "message": "Coming!"}}
    page = next(v for v in dash["views"] if v["path"] == "entry")
    assert any(c.get("type") == "custom:mushroom-chips-card" for c in page["sections"][0]["cards"])
    assert not any(c.get("type") == "custom:mushroom-chips-card" and "tts.speak" in str(c)
                   for c in all_cards(render.tablet(FULL))), "only when configured"


LAUNDRY = FULL["laundry"]


def laundry_cards_of(dash):
    home = next(v for v in dash["views"] if v["path"] == "home")
    return [c for c in all_cards({"views": [home]}) if "laundry" in str(c.get("visibility", "")) or "laundry" in str(c.get("tap_action", ""))]


@pytest.mark.parametrize("build", [render.tablet, render.phone])
def test_laundry_cards_on_home(build):
    cards = laundry_cards_of(build(FULL))
    names = [c.get("primary", "") for c in cards]
    assert any("Laundry ready to hang" in n for n in names)
    for name, place in (("Hung indoors", "Indoors"), ("Hung outside", "Outside")):
        b = next(c for c in cards if c.get("primary") == name)
        assert b["tap_action"]["perform_action"] == LAUNDRY["script"] and b["tap_action"]["data"] == {"place": place, "step": "hung"}
        assert b["visibility"] == [{"condition": "state", "entity": LAUNDRY["waiting"], "state": "on"}]
        assert b["grid_options"]["columns"] == 6, "both choices the same size"
    chips = next(c for c in cards if c.get("type") == "custom:mushroom-chips-card")
    nothing = chips["chips"][0]
    assert nothing["content"] == "Nothing to hang" and nothing["tap_action"]["data"] == {"place": "Not hung", "step": "hung"}
    assert nothing["tap_action"]["confirmation"], "Nothing to hang keeps its confirmation"
    assert "Laundry on the rack — where is it drying?" in names
    assert any(n.startswith("Drying {{") for n in names)
    assert "Laundry is outside — rain is coming" in names


def test_laundry_buttons_have_no_entity_and_the_icon_does_the_same():
    """A Mushroom template card with an entity toggles it when the icon is tapped: never on these."""
    for c in laundry_cards_of(render.tablet(FULL)):
        assert "entity" not in c, c.get("primary")
        if c.get("type") == "custom:mushroom-template-card":
            assert c.get("icon_tap_action") == c.get("tap_action"), c.get("primary")


def test_laundry_strip_lines():
    home = next(v for v in render.tablet(FULL)["views"] if v["path"] == "home")
    strip = next(c for c in all_cards({"views": [home]}) if c.get("type") == "markdown" and "nobody home" in c.get("content", ""))
    assert "🧺 Laundry ready to hang" in strip["content"] and "☔ Laundry is outside and rain is coming" in strip["content"]


def test_extra_alerts_join_the_strip():
    home = copy.deepcopy(ONE_ROOM)
    home["extra_alerts"] = [{"entity": "binary_sensor.tank", "text": "🪣 Tank full — it's time"},
                            {"entity": "sensor.filter", "state": "replace", "text": "Filter"}]
    view = next(v for v in render.tablet(home)["views"] if v["path"] == "home")
    strip = next(c for c in all_cards({"views": [view]}) if c.get("type") == "markdown" and "nobody home" in c.get("content", ""))
    assert "is_state('binary_sensor.tank', 'on')" in strip["content"]
    assert "Tank full — it\\'s time" in strip["content"], "quotes are escaped for Jinja"
    assert "is_state('sensor.filter', 'replace')" in strip["content"]


def test_extra_alerts_need_an_entity_and_text():
    home = copy.deepcopy(ONE_ROOM)
    home["extra_alerts"] = [{"text": "no entity"}, {"entity": "not an id", "text": "x"}]
    errors = render.check(home)
    assert any("extra_alerts[0]" in e for e in errors) and any("extra_alerts[1]" in e for e in errors)


def test_laundry_without_the_dropdown_is_one_tap_when_its_out():
    home = copy.deepcopy(FULL)
    home["laundry"] = {"waiting": "input_boolean.laundry_waiting"}
    cards = laundry_cards_of(render.tablet(home))
    assert len(cards) == 1
    assert cards[0]["tap_action"] == {"action": "perform-action", "perform_action": "input_boolean.turn_off",
                                      "target": {"entity_id": "input_boolean.laundry_waiting"}}


def test_no_laundry_section_no_laundry_cards():
    assert not laundry_cards_of(render.tablet(ONE_ROOM))


def test_recommended_choice_is_labelled_not_preselected():
    cards = laundry_cards_of(render.tablet(FULL))
    inside = next(c for c in cards if c.get("primary") == "Hung indoors")
    outside = next(c for c in cards if c.get("primary") == "Hung outside")
    # The label and the accent depend on the advice text only; nothing is selected or called until a tap.
    assert "'Recommended' if a[0] == 'indoors'" in inside["secondary"]
    assert "'Recommended' if a[0] == 'outdoors'" in outside["secondary"]
    assert "a[0] == 'outdoors'" in outside["card_mod"]["style"] and "border" in outside["card_mod"]["style"]
    for b in (inside, outside):
        assert b["tap_action"]["action"] == "perform-action" and "confirmation" not in b["tap_action"]


def test_rack_buttons_are_moves_not_answers():
    """A late tap on a 'Hung …' button can't overwrite an answer; buttons on the rack are moves."""
    cards = laundry_cards_of(render.tablet(FULL))
    for name in ("Indoors", "Outside", "Laundry is outside — rain is coming"):
        b = next(c for c in cards if c.get("primary") == name)
        assert b["tap_action"]["data"]["step"] == "move", name
    change = next(c for c in cards if str(c.get("primary", "")).startswith("Drying {{"))
    assert change["tap_action"]["data"] == {"place": "Change", "step": "move"}


def test_needs_lists_only_cards_for_enabled_features():
    small = render.needs(ONE_ROOM)
    assert "Mushroom" in small and "kiosk-mode" not in small and "Wall Panel (" not in small
    full = render.needs(FULL)
    if (FULL.get("tablet") or {}).get("kiosk"):
        assert "kiosk-mode" in full


def test_needs_lists_entities_and_a_template_check():
    out = render.needs(ONE_ROOM)
    for e in render.entities_in(ONE_ROOM):
        assert f"  - {e}" in out
    assert "Developer tools → Template" in out and "reject('in', states" in out


def test_needs_writes_nothing(tmp_path, capsys):
    src = tmp_path / "home.yaml"
    src.write_text(yaml.safe_dump(ONE_ROOM))
    render.main([str(src), "--needs", "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()
    assert "Cards to install" in capsys.readouterr().out
def takeover_cards(dash):
    return [c for c in all_cards(dash) if c.get("type") == "custom:mod-card"
            and any(v.get("state") == ["pending", "triggered"] for v in c.get("visibility", []))]


def test_alarm_takeover_on_every_page_only_when_asked():
    home = copy.deepcopy(FULL)
    home["alarm_takeover"] = {"countdown": "timer.alarm_countdown"}
    for dash in (render.tablet(home), render.phone(home)):
        for view in dash["views"]:
            assert len(takeover_cards({"views": [view]})) == 1, view["path"]
    home.pop("alarm_takeover")
    assert not takeover_cards(render.tablet(home))


def test_alarm_takeover_shows_the_pin_pad_and_the_countdown():
    home = copy.deepcopy(FULL)
    home["alarm_takeover"] = {"countdown": "timer.alarm_countdown"}
    card = takeover_cards(render.tablet(home))[0]
    stack = card["card"]["cards"]
    assert stack[1]["conditions"][0]["entity"] == "timer.alarm_countdown"
    assert stack[2]["type"] == "alarm-panel" and stack[2]["entity"] == home["alarm"]
    assert "open_sensors" in stack[0]["secondary"], "says what was opened"


def test_alarm_takeover_needs_an_alarm_and_a_timer():
    home = copy.deepcopy(ONE_ROOM)
    home["alarm_takeover"] = {"countdown": "input_number.x"}
    errors = render.check(home)
    assert any("also set 'alarm'" in e for e in errors) and any("must be a timer" in e for e in errors)


# ---------------------------------------------------------------- match (Team Tracker)

MATCH = FULL["match"]


def match_cards_of(dash):
    home = next(v for v in dash["views"] if v["path"] == "home")
    return [c for c in all_cards({"views": [home]}) if c.get("type") == "markdown" and c.get("entity_id") == [MATCH["sensor"]]]


@pytest.mark.parametrize("build", [render.tablet, render.phone])
def test_match_strip_on_home_only_in_the_window(build):
    [card] = match_cards_of(build(FULL))
    assert card["visibility"] == [{"condition": "state", "entity": MATCH["window"], "state": "on"}]
    assert card["grid_options"] == {"columns": 12}
    for word in ("_logo", "team_homeaway", "Kick-off", "Half time", "Full time", "league_name"):
        assert word in card["content"]


def test_match_strip_sits_under_the_weather():
    home = next(v for v in render.tablet(FULL)["views"] if v["path"] == "home")
    first = home["sections"][0]["cards"]
    i = next(i for i, c in enumerate(first) if c.get("type") == "custom:clock-weather-card")
    assert first[i + 1].get("entity_id") == [MATCH["sensor"]]


def test_no_match_block_no_strip_and_no_goal_line():
    dash = render.tablet(ONE_ROOM)
    assert "team_homeaway" not in str(dash) and "GOAL" not in str(dash)


def test_goal_line_is_first_in_the_attention_strip():
    strip = render.alert_strip(FULL)["content"]
    assert f"is_state('{MATCH['goal_alert']}', 'on')" in strip
    assert "+ ns.items" in strip, "the goal goes before every other line"


def test_goal_alert_is_optional():
    home = copy.deepcopy(FULL)
    home["match"] = {"sensor": MATCH["sensor"], "window": MATCH["window"]}
    assert "GOAL" not in render.alert_strip(home)["content"]
    [card] = match_cards_of(render.tablet(home))
    assert "set goal = false" in card["content"]


@pytest.mark.parametrize("match,expected", [
    ({"window": "binary_sensor.w"}, "match: 'sensor' is missing"),
    ({"sensor": "binary_sensor.x", "window": "binary_sensor.w"}, "must be a sensor"),
    ({"sensor": "sensor.t"}, "match: 'window' is missing"),
    ({"sensor": "sensor.t", "window": "input_boolean.w"}, "must be a binary_sensor"),
    ({"sensor": "sensor.t", "window": "binary_sensor.w", "goal_alert": "binary_sensor.g"}, "set 'goal_alert' and 'goal_by' together"),
    ({"sensor": "sensor.t", "window": "binary_sensor.w", "goal_alert": "binary_sensor.g", "goal_by": "input_datetime.x"}, "goal_by"),
])
def test_bad_match_block_names_the_key(match, expected):
    home = copy.deepcopy(ONE_ROOM)
    home["match"] = match
    assert any(expected in e for e in render.check(home)), render.check(home)


def test_match_source_reads_the_sensor_it_names():
    home = copy.deepcopy(FULL)
    home["match"] = {"source": "sensor.match_source", "window": MATCH["window"],
                     "goal_alert": MATCH["goal_alert"], "goal_by": MATCH["goal_by"]}
    assert not render.check(home)
    home_view = next(v for v in render.tablet(home)["views"] if v["path"] == "home")
    [card] = [c for c in all_cards({"views": [home_view]}) if c.get("entity_id") == ["sensor.match_source"]]
    assert card["content"].startswith("{%- set e = states('sensor.match_source') -%}")
    strip = render.alert_strip(home)["content"]
    assert "set me = states('sensor.match_source')" in strip and "state_attr(me, 'team_name')" in strip


def test_match_source_must_be_a_sensor():
    home = copy.deepcopy(ONE_ROOM)
    home["match"] = {"source": "input_text.x", "window": "binary_sensor.w"}
    assert any("match source" in e for e in render.check(home))


def test_strip_skips_thermostat_and_car_openings_by_default():
    """A thermostat's guessed open window and a car's doors sit on a device with a climate entity."""
    strip = render.alert_strip(copy.deepcopy(ONE_ROOM))["content"]
    assert "device_entities(dev) | select('match', 'climate\\\\.')" in strip


def test_strip_lists_them_when_skip_climate_devices_is_off():
    home = copy.deepcopy(ONE_ROOM)
    home["skip_climate_devices"] = False
    strip = render.alert_strip(home)["content"]
    assert "device_entities(dev)" not in strip
    assert "is open'] -%}{%- endif -%}{%- endfor -%}" in strip, "the open-door loop still closes its if"


def test_always_list_is_validated():
    home = copy.deepcopy(ONE_ROOM)
    home["always_list"] = ["light.kitchen", "not an id", "binary_sensor.hub_window"]
    errors = render.check(home)
    assert any("always_list[0]" in e and "binary_sensor" in e for e in errors)
    assert any("always_list[1]" in e for e in errors)
    assert not any("always_list[2]" in e for e in errors)
    home["always_list"] = "binary_sensor.hub_window"
    assert any("always_list: must be a list" in e for e in render.check(home))


def test_always_list_goes_into_the_strip():
    home = copy.deepcopy(ONE_ROOM)
    home["always_list"] = ["binary_sensor.hub_window"]
    assert "s.entity_id in ['binary_sensor.hub_window'] or not (dev" in render.alert_strip(home)["content"]


# --- What people really write in my_home.yaml -------------------------------------------------

def _strip(dashboard: dict) -> str:
    view = next(v for v in dashboard["views"] if v["path"] == "home")
    return next(c["content"] for c in all_cards({"views": [view]})
                if c.get("type") == "markdown" and "nobody home" in c.get("content", ""))


@pytest.mark.parametrize("build", [render.tablet, render.phone])
def test_a_key_left_empty_is_the_same_as_no_key(build):
    home = yaml.safe_load("""
        title: Home
        weather: weather.home
        people:
        rooms:
          - name: Hall
            lights:
            covers:
            other:
    """)
    assert render.check(home) == []
    assert [v["path"] for v in build(home)["views"]] == ["home", "rooms", "hall"]


@pytest.mark.parametrize("written,state", [("off", "off"), ("on", "on"), ("no", "no"), ("replace", "replace"), ("5", "5")])
def test_a_state_without_quotes_in_extra_alerts(written, state):
    """YAML reads off as false and on as true."""
    home = copy.deepcopy(ONE_ROOM)
    home["extra_alerts"] = yaml.safe_load(f"[{{entity: switch.freezer, text: Freezer, state: {written}}}]")
    if written == "no":
        state = "off"  # the same as off for YAML; Home Assistant only knows on and off
    assert f"is_state('switch.freezer', '{state}')" in _strip(render.tablet(home))


@pytest.mark.parametrize("build", [render.tablet, render.phone])
def test_every_room_name_gets_a_page_of_its_own(build):
    home = {**copy.deepcopy(ONE_ROOM), "rooms": yaml.safe_load("[{name: Кухня}, {name: 客厅}, {name: 101}, {name: Hall}]")}
    assert render.check(home) == []
    dash = build(home)
    paths = [v["path"] for v in dash["views"]]
    assert all(paths) and len(set(paths)) == len(paths), paths
    assert paths[-2:] == ["101", "hall"]
    assert {v["title"] for v in dash["views"]} >= {"Кухня", "客厅", "101", "Hall"}
    base = "/wall-panel" if build is render.tablet else "/phone-home"
    assert {link for link in links(dash) if link.startswith(base)} <= {f"{base}/{path}" for path in paths}


def _entities(value, path=()):
    """(path, entity id) for everything in the example that looks like an entity id."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _entities(item, (*path, key))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from _entities(item, (*path, i))
    elif isinstance(value, str) and render.ENTITY.match(value):
        yield path, value


@pytest.mark.parametrize("path", [p for p, _ in _entities(FULL)], ids=lambda p: ".".join(map(str, p)))
def test_every_mistyped_entity_is_named(path):
    home = copy.deepcopy(FULL)
    place = home
    for key in path[:-1]:
        place = place[key]
    place[path[-1]] = "kitchen lamp"
    assert any("kitchen lamp" in e for e in render.check(home)), render.check(home)


@pytest.mark.parametrize("line,key", [("energy: true", "energy"), ("panel: input_text.note", "panel"),
                                       ("tablet: true", "tablet"), ("people: person.alex", "people")])
def test_a_block_written_as_one_value_is_named(line, key):
    errors = render.check({**copy.deepcopy(ONE_ROOM), **yaml.safe_load(line)})
    assert len(errors) == 1 and errors[0].startswith(f"{key}: must be"), errors


def test_screensaver_true_is_just_the_clock():
    home = {**copy.deepcopy(ONE_ROOM), "tablet": {"screensaver": True}}
    assert render.check(home) == []
    assert render.tablet(home)["wallpanel"]["cards"][0]["type"] == "clock"


def test_the_leaving_button_needs_its_timer():
    home = {**copy.deepcopy(ONE_ROOM), "panel": {"leaving_script": "script.leaving"}}
    assert any("leaving_timer" in e for e in render.check(home))

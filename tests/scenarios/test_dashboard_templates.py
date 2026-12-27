"""Every template of both dashboards, rendered in a test Home Assistant."""
from __future__ import annotations

import copy
import importlib.util

import pytest
import yaml

from homeassistant.helpers.template import Template

from .conftest import REPO

spec = importlib.util.spec_from_file_location("render", REPO / "tools" / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)
FULL = yaml.safe_load((REPO / "my_home.example.yaml").read_text())


def _named(home: dict) -> dict:
    """The example home with names that hold an apostrophe or a quotation mark."""
    home = copy.deepcopy(home)
    home["entry"]["name"] = "Porte d'entrée"
    home["entry"]["doors"] = [{"name": "Grandma's gate", "open": "script.open_gate", "confirm": "binary_sensor.gate"},
                              {"name": 'The "blue" door', "open": "script.open_blue_door"}]
    home["rooms"][0]["name"] = "Alex's room"
    home["extra_alerts"] = [{"entity": "binary_sensor.tank", "text": "It's full"}]
    return home


def _templates(value):
    """Every template in the dashboard. Buttons' [[[ ]]] and the like are not Jinja."""
    if isinstance(value, dict):
        for item in value.values():
            yield from _templates(item)
    elif isinstance(value, list):
        for item in value:
            yield from _templates(item)
    elif isinstance(value, str) and ("{{" in value or "{%" in value):
        yield value


def _rendered(hass, dashboard: dict) -> list[str]:
    return [Template(text, hass).async_render(parse_result=False) for text in dict.fromkeys(_templates(dashboard))]


@pytest.mark.parametrize("build", [render.tablet, render.phone])
@pytest.mark.parametrize("home", [FULL, _named(FULL)], ids=["example", "apostrophes"])
async def test_every_template_renders_while_someone_rings(hass, build, home):
    hass.states.async_set("zone.home", "1")
    hass.states.async_set(home["entry"]["ringing"], "on")
    out = _rendered(hass, build(home))
    name = home["entry"]["name"].lower()
    assert any(f"🔔 Someone at the {name}" in text for text in out)
    assert f"Someone is at the {name}" in out


@pytest.mark.parametrize("build", [render.tablet, render.phone])
async def test_every_template_renders_right_after_a_restart(hass, build):
    """Nothing has a state yet. Cards with a visibility of their own are hidden then."""
    def visible(value):
        if isinstance(value, dict):
            return {k: visible(v) for k, v in value.items()} if "visibility" not in value else {}
        return [visible(v) for v in value] if isinstance(value, list) else value

    out = _rendered(hass, visible(build(FULL)))
    assert out and not [text for text in out if "None" in text or "unknown" in text or "unavailable" in text]


@pytest.mark.parametrize("state", ["unavailable", "unknown", None])
async def test_no_made_up_score_while_the_match_sensor_is_offline(hass, state):
    if state:
        hass.states.async_set("sensor.my_team", state)
    home = {**FULL, "match": {"sensor": "sensor.my_team", "window": "binary_sensor.match_window"}}
    card = render.match_card(home)[0]
    assert Template(card["content"], hass).async_render(parse_result=False).strip() == ""
    assert card["show_empty"] is False


async def test_the_score_during_the_match(hass):
    hass.states.async_set("sensor.my_team", "IN", {
        "team_homeaway": "home", "team_name": "Reds", "opponent_name": "Blues", "team_score": 2, "opponent_score": None,
        "clock": "67'", "team_logo": "red.png", "opponent_logo": "blue.png", "league_name": "Cup"})
    home = {**FULL, "match": {"sensor": "sensor.my_team", "window": "binary_sensor.match_window"}}
    text = Template(render.match_card(home)[0]["content"], hass).async_render(parse_result=False)
    assert '2<font color="#8a8f98">-</font>0' in text and "● Live" in text and "67'" in text


async def _room_line(hass, state: str, attributes: dict | None = None) -> str:
    room = next(r for r in FULL["rooms"] if r.get("temperature"))
    hass.states.async_set(room["temperature"], state, attributes or {})
    home = {**FULL, "rooms": [room]}
    card = next(c for view in render.tablet(home)["views"] if view["path"] == "home"
                for section in view["sections"] for c in section["cards"] if c.get("primary") == room["name"])
    return Template(card["secondary"], hass).async_render(parse_result=False)


@pytest.mark.parametrize("unit", ["°C", "°F"])
async def test_a_room_shows_its_temperature_in_your_unit(hass, unit):
    assert await _room_line(hass, "21.3", {"unit_of_measurement": unit}) == f"21.3 {unit}"


@pytest.mark.parametrize("state", ["unavailable", "unknown"])
async def test_a_room_shows_nothing_while_its_sensor_is_offline(hass, state):
    assert await _room_line(hass, state) == ""

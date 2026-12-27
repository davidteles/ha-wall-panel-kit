# Wall Panel Kit for Home Assistant

A **wall-tablet dashboard** and a matching **phone dashboard**, generated from one short file that lists your rooms and entities. Frosted-glass look, an "attention" strip that only shows what needs doing, one tap to every room — and on phones, a floating bottom tab bar with **no kiosk mode, ever**.

```
my_home.yaml  ──►  python tools/render.py  ──►  out/tablet.yaml   (wall tablet)
                                             └─►  out/phone.yaml    (iPhone / Android)
```

![The tablet dashboard and the phone dashboard, generated from the same file](docs/images/tablet-and-phone.png)

<sub>Screenshots from a sample home (Home Assistant's demo devices, made-up people), not a real house.</sub>

## Start here: choose your setup

Start small and add one feature at a time. Pick the row that matches what you want today:

| If you want… | Start with… | Leave off for now |
|---|---|---|
| **A first dashboard, or a phone only** | [`examples/one_room.yaml`](examples/one_room.yaml): a title, your weather and one room with one light. The script always writes both dashboards; import only `out/phone.yaml` if a phone is all you want. | Kiosk, screensaver, Alarm, Entry, Leaving, Laundry |
| **A wall tablet, or tablet + phone** | The same example. Import `out/tablet.yaml`, or both outputs, built from the same file. | Kiosk mode. Check the tablet dashboard in a normal browser first; then add `tablet:` → `kiosk: true` (the tablet only — phones never get kiosk) |
| **A Kiosk Satellite tablet** | Get the plain tablet dashboard working first. Then point Kiosk Satellite at it and add only the extras you want from [docs/kiosk-satellite.md](docs/kiosk-satellite.md). | Camera and motion wake: the dashboard doesn't need them |
| **More features** | Add Alarm, Leaving, Laundry or Entry **one at a time**: copy its block from [`my_home.example.yaml`](my_home.example.yaml) and follow its section below ([Panel features](#panel-features-blueprints), [Alarm takeover](#alarm-takeover), [Entry](docs/entry.md), [Laundry](docs/laundry.md), [Match](docs/match.md)). | Blueprints and helpers for features you haven't turned on |

> **Optional preview, lights only:** [Wall Panel Kit dashboard](https://github.com/davidteles/ha-wall-panel-dashboard) (Home Assistant 2026.11+) is in the Marketplace catalog: search the Marketplace for *Wall Panel Kit* and install it. It shows one area's lights as built-in tiles, with no Python and no YAML to paste. It has none of this kit's features, automations, blueprints or theme, and it doesn't replace or convert a dashboard made here. For anything beyond one area's lights, use the generator below.

**The first run**, from the kit's folder, after installing the Python dependencies ([Quick start](#quick-start), step 3):

```bash
cp examples/one_room.yaml my_home.yaml
```

Open `my_home.yaml` and change its three inputs to yours: `title`, `weather` and the room (its name and light). Then:

```bash
python tools/render.py --needs
```

```bash
python tools/render.py
```

- **`--needs` only reads your file.** It lists the HACS cards for the features you turned on, and gives a template to paste in *Developer tools → Template* that names any entity id your Home Assistant doesn't have. It doesn't install the cards, and it can't tell whether they are installed. It always lists navbar-card, because the phone dashboard is always written: skip it if you only import the tablet one.
- **Then import** the output you chose ([Quick start](#quick-start), steps 4–6).
- **To undo:** each run keeps the previous output in `out/previous/` ([Changing it later, and undoing a change](#changing-it-later-and-undoing-a-change)), and [Remove it](#remove-it) takes the dashboards away again.

`--needs` and the one-room example need kit **v1.9.0 or newer** (or a checkout of `main`).

## What you get

| Page | Tablet | Phone |
|---|---|---|
| **Home** | Clock + weather, "21–23° inside" (lowest–highest of your rooms' temperature sensors), attention strip, "N lights on — tap to turn all off", alarm, people, rooms, calendar | Same cards, no big clock, 3-day forecast |
| **Rooms** | One tile per room, with its temperature | Same |
| **Each room** | Temperature, humidity, lights (with brightness), climate, blinds, media, extras | Same, one column |
| **Security** | Alarm with arm/disarm modes (if you have an alarm) | Same |
| **Energy** | Live power gauge, today's energy, energy distribution (if configured) | Same |
| **Frame** | Optional kiosk mode on touch tablets only, optional photo screensaver | Bottom tab bar, ← back on every page, never kiosk |

The attention strip lists open doors/windows, batteries under 15 % and lights left on with nobody home — and stays empty the rest of the time.

![Left: nothing needs doing, no strip. Right: lights left on with nobody home.](docs/images/attention-strip.png)

With the Leaving feature, one tap turns the house off and starts a countdown. **I'm staying** puts it all back:

![Left: 5 lights on, music playing. Middle: after Leaving, only the way-out light is on and the countdown shows I'm staying and Arm now. Right: after I'm staying, all 5 lights and the music are back.](docs/images/leaving-sequence.png)

<sub>Before → Leaving (only the way-out light stays on, music paused) → I'm staying (all five lights and both speakers back as they were). Taken with the kit's own Leaving blueprints.</sub>

**Entry — doorbell, intercom, door and gate.** When someone rings, a pop-up covers whatever page is open: the live camera, quick replies and one button per door. After you tap Open it says what is really known for a few seconds ("✓ opened" only when a door sensor confirms it, otherwise "Open sent"), then closes it. Phones get a snapshot, with Face ID before anything opens. It works with any doorbell or intercom Home Assistant can see. See [docs/entry.md](docs/entry.md).

![Tablet and phone while someone is ringing](docs/images/entry-popup.png)

**Laundry.** When the wash is done, Home shows "ready to hang · outside recommended" with **Hung indoors / Hung outside / Nothing to hang**. Then it shows where the laundry is drying, and turns red if rain is coming while it's outside. See [docs/laundry.md](docs/laundry.md).

**Your team's match.** From 30 minutes before kick-off until an hour after the final whistle, a slim strip under the clock shows both crests, the kick-off time or the score with the minute under it, and Live / Half time / Full time. For five minutes after a goal, "⚽ GOAL" is the first line of the attention strip. It reads the [Team Tracker](https://github.com/vasqued2/ha-teamtracker) integration and takes no room outside the match. See [docs/match.md](docs/match.md).

Every room gets its own page, on the tablet and on the phone:

![A room page on the tablet and on the phone](docs/images/room-page.png)

## Requirements

Home Assistant 2025.1 or newer, plus these frontend cards from HACS. Tested with Home Assistant **2026.11.2** (a real wall tablet and phones) and **2026.2.3** (the sample home in the screenshots), with the current release of each card.

| Card | Used for | Needed by |
|---|---|---|
| [Mushroom](https://github.com/piitaya/lovelace-mushroom) | Lights summary, room tiles | Both |
| [card-mod](https://github.com/thomasloven/lovelace-card-mod) | Attention strip accent | Both (optional) |
| [Clock Weather Card](https://github.com/pkissling/clock-weather-card) **v3 or newer** | Clock and forecast | Both |
| [navbar-card](https://github.com/joseluis9595/lovelace-navbar-card) | Bottom tab bar | Phone |
| [kiosk-mode](https://github.com/NemesisRE/kiosk-mode) | Hide header/sidebar on the tablet | Tablet, if `kiosk: true` |
| [Wall Panel](https://github.com/j-a-n/lovelace-wallpanel) | Photo screensaver | Tablet, if `screensaver` is set |
| [browser_mod](https://github.com/thomasloven/hass-browser_mod) | Entry pop-up on other screens | Optional, see [Entry](docs/entry.md) |
| [WebRTC Camera](https://github.com/AlexxIT/WebRTC) | Two-way talk at the door | Optional, with `talk_stream` |

The Entry pop-up and the attention-strip accent use card-mod.

## Quick start

1. **Get the kit** — download this repository (Code → Download ZIP) or `git clone` it.
2. **Describe your home** — copy `my_home.example.yaml` to `my_home.yaml` and fill in your entity ids. **Starting out?** Copy [`examples/one_room.yaml`](examples/one_room.yaml) instead: a title, a weather entity and one room with one light is all it needs, and you can grow it later. Find them in Settings → Devices & services → Entities. Remove any optional line you don't need.
3. **Build** (Python 3.10+):
   ```bash
   pip install -r tools/requirements.txt
   python tools/render.py
   ```
   **Not sure what you still need?** `python tools/render.py --needs` lists the cards to install for the features you turned on, every entity your file uses, and a template to paste in Developer tools → Template that names any entity your Home Assistant doesn't have. It writes nothing.
4. **Create the dashboards** in Home Assistant: Settings → Dashboards → **Add dashboard** → *New dashboard from scratch*.
   - Name the tablet one **Wall Panel** with the URL `wall-panel`, and the phone one **Phone** with `phone-home` (the tab bar and back arrows use these URLs).
   - Open each one → ✏️ → ⋮ → **Raw configuration editor**, replace everything with the contents of `out/tablet.yaml` or `out/phone.yaml`, and save.
5. **Add the theme** — copy `themes/wall-panel.yaml` into your `themes` folder ([how](https://www.home-assistant.io/integrations/frontend/#defining-themes)), reload themes and pick **Wall Panel** in your profile, or on the tablet only.
6. **On each phone**, choose the Phone dashboard in the companion app: Profile → Dashboard.

### Changing it later, and undoing a change

- **`my_home.yaml` is the source of truth.** Change it and run the script again whenever you add a room or device, then paste the new output over the old dashboard.
- **Edits made in the dashboard editor are not kept** when you paste new output. Either keep your changes in `my_home.yaml`, or stop regenerating that dashboard and edit it by hand from then on.
- **Each run keeps the previous output** in `out/previous/`. To undo, paste `out/previous/tablet.yaml` (or `phone.yaml`) back into the Raw configuration editor. To try something without touching `out/`, use `python tools/render.py my_home.yaml --out out-test`.
- **Mistakes are named.** If something in `my_home.yaml` is wrong, the script lists every problem with where it is, e.g. `rooms[1] (Kitchen) lights[0]: 'kitchen lamp' is not an entity id`, and writes nothing.

## Panel features (blueprints)

Small automations that make a wall panel feel alive. Import them, create the helpers, then list the helpers under `panel:` in `my_home.yaml`, and the generator adds the matching cards to Home.

| Blueprint | What it does | Helpers | Import |
|---|---|---|---|
| **"Leaving" button** *(script)* | One tap at the door: remembers what's on, turns the house off except the way-out lights, pauses music, lights the outside light if it's dark, starts a countdown | Timer "Leaving" | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fleaving_button.yaml) |
| **Leaving countdown** | Countdown ends → way-out lights off, alarm armed (you're told if it isn't on afterward and what's open, or that Home Assistant can't read it), outside light off a few minutes later. **"I'm staying" puts every light and speaker back exactly as it was** | — | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fleaving_countdown.yaml) |
| **Leave a note by voice** | "Leave a note: buy milk" to Assist → shows on the panel, with who left it; clears itself after a day, also after a restart | Text "Panel note" (255), Text "Panel note from" | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fnote_by_voice.yaml) |
| **Rain soon** | "☔ Rain from 17:40 — take an umbrella" in the attention strip, from your weather's hourly forecast; cleared when the forecast has been missing for an hour | Text "Rain at" | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Frain_soon.yaml) |
| **Welcome home** | "Welcome home, Alex 👋" for 10 minutes after someone arrives; "Alex & Sam" when you arrive together | Text "Last arrival" | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fwelcome_home.yaml) |
| **Admin mode switches itself off** | The kiosk "admin" toggle never stays on by mistake, also after a restart | the admin toggle | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fadmin_timeout.yaml) |

On Home, the Leaving button turns into a live countdown with **I'm staying** and **Arm now** while it runs.

### Alarm takeover

When a door opens while the alarm is on, every page of the tablet and the phone is covered by a red pop-up: what was opened, **"The alarm goes off in 0:27"**, and the PIN pad. If nobody enters the PIN in time it says the alarm is going off; once the PIN is entered, the page is back to normal.

![Four tablet screenshots from the sample home: 1, a room page with the alarm on; 2, a door opened, so a red pop-up covers the page with "Enter your PIN", a countdown at 17 seconds and a PIN pad; 3, "The alarm is going off" with the PIN pad; 4, the same room page again after the PIN was entered.](docs/images/alarm-takeover-sequence.png)

<img src="docs/images/alarm-takeover-phone.png" width="260" alt="The same pop-up on a phone: Enter your PIN, the countdown at 9 seconds, then the PIN pad below.">

*Sample home, kit v1.9.0, Home Assistant 2026.2.3 with a manual alarm (30 s entry delay); real screenshots of the generated dashboards, not mock-ups. The "what was opened" line names the sensor with Alarmo; other alarms say "a door or sensor".*

**Set it up**

1. `alarm:` must be your alarm panel. Any alarm with an entry delay (its *pending* state) works: Alarmo, the manual alarm, most alarm integrations.
2. For the countdown, create a **Timer helper** ("Alarm countdown") and import the **Alarm countdown** blueprint below. Without it, the pop-up still shows, without the number.
3. Add `alarm_takeover:` to `my_home.yaml` and run the script again.

Needs Mushroom and card-mod (both already in the list above). It only shows the panel's own PIN pad: nothing arms, disarms or triggers anything by itself, and the PIN is checked by your alarm, not the dashboard.

| Blueprint | What it does | Helpers | Import |
|---|---|---|---|
| **Alarm countdown** | Runs the timer for the alarm's entry delay (Alarmo reports it; otherwise the default you set) and stops it as soon as the alarm is turned off or goes off | Timer "Alarm countdown" | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Falarm_countdown.yaml) |

### Entry (doorbell / intercom)

| Blueprint | What it does | Helpers | Import |
|---|---|---|---|
| **Entry — someone rang** | Ring → pop-up on every page, attention strip, phones with snapshot and Face-ID **Open** buttons; after Open → "✓ opened" (sensor confirmed) or "Open sent" for a few seconds, then closes; no answer → closes after the ring time. Event, binary-sensor or button doorbells. Several entrances: one automation each, and every **Open** button only opens its own door | Toggle "Entry ringing", Date and time "Entry last ring" | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fentry%2Fentry_ring.yaml) |
| **Entry — open a door** *(script)* | One per door or gate: opens a lock (strike), presses a button, pulses a relay or opens a cover, then tells the ring automation | — | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fentry%2Fentry_open.yaml) |

Hardware, setup, talking back, security and troubleshooting: [docs/entry.md](docs/entry.md).

## `my_home.yaml` reference

```yaml
title: Home
weather: weather.home
calendar: calendar.family            # optional
alarm: alarm_control_panel.home      # optional → adds Security
alarm_takeover:                      # optional → red PIN pop-up on every page (see Alarm takeover)
  countdown: timer.alarm_countdown   # optional → "The alarm goes off in 0:27"
people: [person.alex, person.sam]    # optional

tablet:
  kiosk: true                        # hide header + sidebar on touch tablets
  admin_toggle: input_boolean.wall_panel_admin_mode   # optional, header returns while on
  screensaver:                       # optional
    idle_seconds: 180
    photos: media-source://media_source/local/wallpanel

panel:                               # optional → Leaving, note, rain, welcome cards
  leaving_script: script.leaving
  leaving_timer: timer.leaving
  note: input_text.panel_note
  note_from: input_text.panel_note_from
  rain_at: input_text.rain_at
  last_arrival: input_text.last_arrival

energy:                              # optional → adds Energy
  power_now: sensor.home_power
  energy_today: sensor.home_energy_today

laundry:                             # optional → laundry cards on Home (docs/laundry.md)
  waiting: input_boolean.laundry_waiting
  advice: input_text.laundry_drying_advice
  place: input_select.laundry_drying_place
  script: script.laundry_hung

entry:                               # optional → Entry page + pop-up (docs/entry.md)
  name: Building door
  ringing: input_boolean.entry_ringing
  camera: camera.street_panel
  doors:
    - { name: Building door, open: script.open_building_door }
    - { name: Gate, icon: mdi:gate, open: script.open_gate }

rooms:
  - name: Living room
    icon: mdi:sofa
    temperature: sensor.living_room_temperature
    humidity: sensor.living_room_humidity
    lights: [light.ceiling, light.sofa_lamp]
    climate: climate.living_room
    media: media_player.living_room
    covers: [cover.living_room_blinds]
    other: [switch.coffee_machine]
```

**Your own alerts:** anything else that should nag from the attention strip goes in `extra_alerts` — an entity, the text, and optionally the `state` that triggers it (default `on`; `off` works too, with or without quotes), e.g. a dehumidifier's tank-full sensor: `- {entity: binary_sensor.dehumidifier_water_tank, text: "🪣 Dehumidifier tank full — empty it"}`.

**Ignoring things:** create a label (Settings → Areas, labels & zones → Labels), e.g. *Ignore*, put it on any device or entity the attention strip should never mention — a car's window sensors, a fridge door, a tablet's battery — and set `ignore_label: ignore` (the label's id) in `my_home.yaml`.

**Sensors on climate devices:** with `skip_climate_devices` on (the default), a door or window sensor is left out of the strip when its device also has a `climate.*` entity. That hides a thermostat's guessed "open window" (tado, Netatmo valves) and a car's doors when the car has a climate entity. It does not hide a car without one (give it the ignore label), and it would hide a real contact wired into a thermostat or hub with a climate entity: list those under `always_list:`. The ignore label always wins. Set `skip_climate_devices: false` to list every sensor. The strip counts door, window and garage door sensors; the ha-blueprints leaving check also counts the `opening` class (gates, hatches).

Room names must be unique and can't be *Home*, *Rooms*, *Security*, *Energy* or *Entry*.

> **Admin toggle:** create it under Settings → Devices & services → Helpers → *Toggle*. Turn it on from another device when you need the header on the tablet to edit.

## Design

The rules behind the layout — what goes on Home, why phones never get kiosk mode, how color is used, which actions ask for confirmation — are in [docs/design.md](docs/design.md).

## Kiosk Satellite tablets

For a tablet running [Kiosk Satellite](https://kiosksatellite.com). Helpers to create and an example *Panel settings* page: [docs/kiosk-satellite.md](docs/kiosk-satellite.md).

**Three layers, each optional:** this kit is the dashboard you touch. [Glass Info](https://github.com/davidteles/ks-glass-info) is what the tablet shows while idle (a Kiosk Satellite plugin). [Festive Panel](https://github.com/davidteles/ha-festive-panel) adds snow and lights over either dashboard in December. None of them needs the others.

| Blueprint | What it does | Import |
|---|---|---|
| **Keep the tablet awake while it matters** | Screen held on while the alarm counts down, a Leaving timer runs or the voice assistant talks; released 20 s later, only if it held it (never a hold you set by hand), also when the tablet was offline for a moment | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiosk_satellite%2Fkeep_awake.yaml) |
| **Keep a countdown visible over Now Playing** | Closes the full-screen player while a countdown runs, so *Cancel* stays reachable | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiosk_satellite%2Fcountdown_over_now_playing.yaml) |
| **Kiosk mode policy** | A dropdown: Always on, Always off, or Auto (back on by itself after a few minutes) | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiosk_satellite%2Fkiosk_mode_policy.yaml) |
| **Screensaver style, away and guest mode** | One dropdown (Auto / No photos / Photos day and night / Screen off); black and off when nobody is home; clock only on the guest page; catches up when the tablet was offline | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiosk_satellite%2Fscreensaver_style.yaml) |
| **Tablet announcement (script)** | A banner with a chime on the tablet, read out loud if you ask; quiet when nobody is home or at night unless forced | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fkiosk_satellite%2Ftablet_announcement.yaml) |
| **Camera photo when the alarm goes off** | The tablet's front camera takes a photo and your phones get it, or a message that the tablet is offline; optional saved copy | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkiosk_satellite%2Falarm_camera_photo.yaml) |
| **Clean the screen (script)** | Touch off for a minute so you can wipe the screen, then back on | [![Import](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fdavidteles%2Fha-wall-panel-kit%2Fblob%2Fmain%2Fblueprints%2Fscript%2Fkiosk_satellite%2Fclean_screen.yaml) |

## Roadmap

- **Phase 1 (now):** generator for tablet + phone from `my_home.yaml`.
- **Phase 2:** a dashboard *strategy* that builds the same layout straight from your Home Assistant areas — no file, no script.
- More pages: car, media, shopping list, a guest view, seasonal extras (see [ha-festive-panel](https://github.com/davidteles/ha-festive-panel)).

## Remove it

Nothing is installed by the generator itself: it only writes YAML.

1. Delete the two dashboards (*Settings → Dashboards*), or paste your old configuration back in their Raw configuration editor.
2. Delete any automations and scripts you made from the kit's blueprints, then the blueprints (*Settings → Automations & scenes → Blueprints*).
3. Optionally uninstall the cards you added only for the kit (navbar-card, kiosk-mode, Wall Panel) in HACS.

## Contributing

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

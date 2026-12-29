# Switcher home (trial)

Trials for a Home Assistant integration that sets up a home with Switcher lights and Breeze ACs. Not usable yet, not published.

In `custom_components/switcher_home_trial/`:

- `ac_commands.py`: AC on (one code with the whole preset) and off.
- `switch.py`: one switch per Breeze AC found by Home Assistant's own Switcher integration, and one per AC group.
- `config_flow.py`: adding it asks nothing; its options add, replace or remove an AC group.
- `__init__.py`: also serves the cards in `www/` to every page.
- `www/discover.js`: a home's rooms, lights, groups and ACs, read from Home Assistant's areas, devices and entities.
- `www/schedules.js`: creates a Scheduler schedule that is off and has never run, and reads it back.
- `www/home-cards.js`: the devices page, and a form that creates one schedule.

Tests: `python -m unittest discover -s tests`. No Home Assistant, no devices; every home in them is made up (`homes.py`).
The page tests need Playwright, and on Windows Edge (`browser.py`); they are skipped without it.

`fake_switcher.py` and `fake_ha.js` stand in for the Switcher library, Home Assistant and the Scheduler component. They copy rules read in
those projects' source, so a pass here still has to be repeated in a running Home Assistant.

`test_ha/` is for that, and only for a test Home Assistant that can't reach any real Switcher: a stand-in for the Switcher integration with
made-up devices, which hides the built-in one. `python test_ha/pack.py` writes it and the integration as one tar, to unpack in the
configuration folder. The unit tests don't touch it.

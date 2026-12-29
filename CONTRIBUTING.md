# Working on this repo

Only the owner can push, and for now only the owner can open issues and pull requests.

## Branches

- `main` is what the Marketplace installs, so it must always work.
- Work on a short-lived branch named after what it does: `fix/...`, `feature/...` or `docs/...`, with the issue's number if there is one
  (`fix/12-group-off`).
- Push the branch and wait for its checks. Then fast-forward `main` to it, or merge its pull request by squash or rebase:

  ```
  git push -u origin fix/12-group-off
  gh run watch
  git push origin fix/12-group-off:main
  ```

- GitHub enforces this, for the owner too: a commit reaches `main` only after `tests`, `gitleaks`, `hassfest` and `marketplace` passed.
  `main` can't be force-pushed or deleted, and has no merge commits.
- Release tags are `v` and the version in `manifest.json` (`v0.1.0`). A pushed tag can't be moved or deleted: fix a bad release with a new one.

## Issues

- Every bug and every planned change gets an issue. Close it from the commit message (`Fixes #12`).
- Labels: `bug`, `enhancement` and `documentation` for the kind; `ac`, `schedules`, `pages` and `setup` for the part.
- **Everything here is public.** Leave out tokens, passwords, device IDs and keys, MAC and IP addresses, family names and addresses.

## Tests

`python -m unittest discover -s tests`. No Home Assistant, no devices; every home in them is made up (`homes.py`).
The page tests need Playwright, and on Windows Edge (`browser.py`); they are skipped without it.

`fake_switcher.py` and `fake_ha.js` stand in for the Switcher library, Home Assistant and the Scheduler component. They copy rules read in
those projects' source, so a pass here still has to be repeated in a running Home Assistant.

`test_ha/` is for that, and only for a test Home Assistant that can't reach any real Switcher: a stand-in for the Switcher integration with
made-up devices, which hides the built-in one. `python test_ha/pack.py` writes it and the integration as one tar, to unpack in the
configuration folder. The `tests` check does that in Home Assistant's own container, without a network, and runs `test_ha/try_home.py` there:
it adds the integration, uses its options, restarts, and reads every command the made-up ACs and boiler received.

To try the setup page as an owner, copy `test_ha/owner_home.json` to the configuration folder as `made_up_home.json`, and `test_ha/house.html`
to `www/`: the devices then come nameless and without rooms, and `/local/house.html` shows what really goes on and off in the house.

## Files

In `custom_components/switcher_home_trial/`:

- `ac_commands.py`: AC on (one code with the whole preset) and off, and what a remote has codes for.
- `ac_settings.py`: what "on" means for an AC: its saved setting, the season, and what was asked for once. Refuses what has no code.
- `switch.py`: one switch per Breeze AC and per boiler found by Home Assistant's own Switcher integration, and one per AC group.
- `select.py`: the season, cooling or heating, and what today is.
- `day_kinds.py`: which days are Shabbat, a holiday or an eve, and the holidays' dates. `days.py`: what is saved about them. `sensor.py`,
  `binary_sensor.py` and `calendar.py`: how Home Assistant shows them.
- `config_flow.py`: adding it asks nothing; its options set an AC's "on" and a boiler's time, add, replace or remove an AC group, and hide
  linked wall switches.
- `setup_page.py`: the setup page's place in the sidebar, what it remembers, and finding a lamp by switching it.
- `__init__.py`: also serves the cards in `www/` to every page, and adds the action `turn_on_with` (`services.yaml`).
- `www/discover.js`: a home's rooms, lights, groups and ACs, read from Home Assistant's areas, devices and entities.
- `www/schedules.js`: creates a Scheduler schedule that is off and has never run, and reads it back.
- `www/page.js`: what the cards and the setup page share: their look, and drawing them again when Home Assistant changes.
- `www/home-cards.js`: the devices page, and a form that creates one schedule.
- `www/setup.js`: the setup page's six steps. `www/setup-actions.js`: what it changes in Home Assistant. `www/rooms.js`: suggests a room
  from a device's name.

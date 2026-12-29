# Switcher home (trial)

A Home Assistant integration that sets up a home with [Switcher](https://www.home-assistant.io/integrations/switcher_kis/) lights and
Breeze ACs: switches for the ACs and the boiler, a page with the home's devices by room, and schedules, in Hebrew and English.

> **This is a trial, not a product.** It has only been tried on a test Home Assistant with made-up devices. Don't install it on a
> Home Assistant that runs your home. Anything here can change or disappear without notice, including the name.

## What it does today

- **One on/off switch per Breeze AC** that Home Assistant's Switcher integration has found. Nothing is typed in again.
- **What "on" means** is set for each AC in the integration's options: mode, temperatures, fan and swing. Only what the AC's remote can
  do is offered.
- **One choice of cooling or heating** for the whole home, on the devices card. ACs follow it unless they are set to a mode of their own.
- **Each remote is checked against the Switcher library's codes,** without sending anything. An AC that can't be turned on and off gets no
  switch, and Settings → Repairs says why.
- **AC groups**, made on the setup page. Each AC turns on with its own settings. If one can't be reached, the others still
  switch and the error names that one.
- **An action, `switcher_home_trial.turn_on_with`,** turns an AC or a group on with other settings, once.
- **A boiler that turns itself off:** its switch here always sends the Switcher a time to turn off, 150 minutes unless you set less in the
  options. It works even if Home Assistant has stopped. Home Assistant's own switch for the boiler doesn't do that.
- **A lamp with two wall switches is shown once:** choose the second switch in the options, and it is hidden.
- **A setup page**, "Home setup" in the sidebar, for administrators. It has six steps, in any order and as often as needed:
  - what is still missing (version, Switcher, Scheduler, location, backup), and where to fix it;
  - the devices that were found;
  - names and rooms: it suggests a room from each device's name. "Which lamp is this?" switches a lamp for 10 seconds and
    finds its second wall switch;
  - a check of each AC, with someone standing next to it: on, another temperature, off;
  - groups: it suggests one for each room's lights and one for all ACs that work. You can also make groups of your own, choose what is in
    each, and rename or remove them. When a light moves to another room, it offers to update both rooms' groups;
  - Shabbat and holidays: what today and tomorrow are, and the coming year's holidays.

  It suggests, and changes only what you confirm. Nothing changes in the Switcher app.
- **It knows Shabbat, holidays and their eves,** as they are kept in Israel. The holidays are computed, so they don't run out and nothing is
  downloaded. They are in a calendar where you can add, change and remove days. There is a sensor for each kind of day, for automations,
  and one choice of what today is, for a day the calendar doesn't know.
- **Devices card:** lights, ACs, groups and other Switcher devices, sorted by Home Assistant's areas.
- **Schedule card:** creates a schedule in the [Scheduler component](https://github.com/nielsfaber/scheduler-component). It is always
  created turned off.

## Known limits

- 13 of the 286 AC remotes that the Switcher library knows can't be used: 5 have no codes, 5 can't be turned on, and 3 have no code that
  is sure to turn the AC off. Others lack heating, a fan speed or a single temperature, which are then not offered or refused.
- For one remote (ELEC7022) the library sends the swing separately, so it can't be chosen.
- The schedule card can't choose the mode or temperature yet: an AC turns on with its own settings.
- An AC receives infrared codes and doesn't answer, so Home Assistant shows what was sent, not what the AC did.
- Turning a boiler on again while it is on starts its time anew. Turned on at the wall or in the app, only the Switcher app's own limit applies.
- A group holds only lights, or only ACs. Boilers, plugs and shutters can't be in one.
- A day runs from midnight to midnight. Candle-lighting times aren't used.
- The setup page doesn't set up schedules yet, schedules can't depend on the kind of day yet, and there is no holiday guard.

## Try it on a test Home Assistant

You need Home Assistant 2026.12 or newer with the Switcher integration, and the Scheduler component for the schedule card.

1. In the Marketplace, connect a GitHub account (a free one is enough). It is needed because this repository isn't in the Marketplace's
   catalog: both to add it and to get its updates.
2. Add `https://github.com/menaheme/switcher-home-trial` as a custom repository of type *Integration*, and install it.
3. Restart Home Assistant.
4. Settings → Devices & services → Add integration → *Switcher home (trial)*.
5. Open *Home setup* in the sidebar and go through its steps.
6. Add the cards to a dashboard: `custom:switcher-home-trial-devices` and `custom:switcher-home-trial-schedule`.

## Development

[CONTRIBUTING.md](CONTRIBUTING.md) has the branch rules, the tests, and what each file does. Problems and plans are tracked in
[Issues](https://github.com/menaheme/switcher-home-trial/issues).

## Licence

None yet: you can read the code here, but no permission is given to reuse it.

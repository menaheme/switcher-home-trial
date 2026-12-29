# Switcher home (trial)

A Home Assistant integration that sets up a home with [Switcher](https://www.home-assistant.io/integrations/switcher_kis/) lights and
Breeze ACs: switches for the ACs, a page with the home's devices by room, and schedules, in Hebrew and English.

> **This is a trial, not a product.** It has only been tried on a test Home Assistant with made-up devices. Don't install it on a
> Home Assistant that runs your home. Anything here can change or disappear without notice, including the name.

## What it does today

- **One on/off switch per Breeze AC** that Home Assistant's Switcher integration has found. Nothing is typed in again.
- **AC groups**, added in the integration's options. If one AC can't be reached, the others still switch and the error names that one.
- **Devices card:** lights, ACs, groups and other Switcher devices, sorted by Home Assistant's areas.
- **Schedule card:** creates a schedule in the [Scheduler component](https://github.com/nielsfaber/scheduler-component). It is always
  created turned off.

## Known limits

- "On" always means cool, 24°, automatic fan. It can't be changed yet.
- The Switcher library's code database has gaps: some AC remotes have no code for that "on", and a few can't always be turned off.
- An AC receives infrared codes and doesn't answer, so Home Assistant shows what was sent, not what the AC did.
- There is no setup page, holiday calendar or holiday guard yet.

## Try it on a test Home Assistant

You need Home Assistant 2026.12 or newer with the Switcher integration, and the Scheduler component for the schedule card.

1. In the Marketplace, connect a GitHub account (a free one is enough). It is needed because this repository isn't in the Marketplace's
   catalog: both to add it and to get its updates.
2. Add `https://github.com/menaheme/switcher-home-trial` as a custom repository of type *Integration*, and install it.
3. Restart Home Assistant.
4. Settings → Devices & services → Add integration → *Switcher home (trial)*.
5. Add the cards to a dashboard: `custom:switcher-home-trial-devices` and `custom:switcher-home-trial-schedule`.

## Development

[CONTRIBUTING.md](CONTRIBUTING.md) has the branch rules, the tests, and what each file does. Problems and plans are tracked in
[Issues](https://github.com/menaheme/switcher-home-trial/issues).

## Licence

None yet: you can read the code here, but no permission is given to reuse it.

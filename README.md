# Switcher home (trial)

A Home Assistant integration that sets up a home with [Switcher](https://www.home-assistant.io/integrations/switcher_kis/) lights and
Breeze ACs: switches for the ACs and the boiler, a page with the home's devices by room, and a page with their timings, in Hebrew and English.

> **This is a trial, not a product.** It has only been tried on a test Home Assistant with made-up devices. Don't install it on a
> Home Assistant that runs your home. Anything here can change or disappear without notice, including the name.

## What it does today

- **One on/off switch per Breeze AC** that Home Assistant's Switcher integration has found. Nothing is typed in again.
- **What "on" means** is set for each AC in the integration's options: mode, temperatures, fan and swing. Only what the AC's remote can
  do is offered.
- **One choice of cooling or heating** for the whole home, on the home page. ACs follow it unless they are set to a mode of their own.
- **Each remote is checked against the Switcher library's codes,** without sending anything. An AC that can't be turned on and off gets no
  switch, and Settings → Repairs says why.
- **AC groups**, made on the setup page. Each AC turns on with its own settings. If one can't be reached, the others still
  switch and the error names that one.
- **An action, `switcher_home_trial.turn_on_with`,** turns an AC or a group on with other settings, once.
- **A boiler that turns itself off:** its switch here always sends the Switcher a time to turn off, 150 minutes unless you set less in the
  options. It works even if Home Assistant has stopped. Home Assistant's own switch for the boiler doesn't do that.
- **A lamp with two wall switches is shown once:** choose the second switch in the options, and it is hidden.
- **A setup page**, "Home setup" in the sidebar, for administrators. It has ten steps, in any order and as often as needed:
  - what is still missing (version, Switcher, Scheduler, location, backup), and where to fix it;
  - the devices that were found;
  - names and rooms: it suggests a room from each device's name. "Which lamp is this?" switches a lamp for 10 seconds and
    finds its second wall switch. If there are thermometers of other makers, it also asks what each one measures: a room, a fridge, a
    freezer, or something that isn't shown;
  - a check of each AC, with someone standing next to it: on, another temperature, off;
  - groups: it suggests one for each room's lights and one for all ACs that work. You can also make groups of your own, choose what is in
    each, and rename or remove them. When a light moves to another room, it offers to update both rooms' groups;
  - Shabbat and holidays: what today and tomorrow are, and the coming year's holidays;
  - timings: the list from the timings page, to add those that the Switcher app has now;
  - moving over from the Switcher app: you turn off each device's timings there, and tick it here;
  - looking after the home: which phones get alerts, what the guard does, and what is done with updates;
  - reaching the home from outside, for whoever wants it (below).

  It suggests, and changes only what you confirm. Nothing changes in the Switcher app.
- **It knows Shabbat, holidays and their eves,** as they are kept in Israel. The holidays are computed, so they don't run out and nothing is
  downloaded. They are in a calendar where you can add, change and remove days. There is a sensor for each kind of day, for automations,
  and one choice of what today is, for a day the calendar doesn't know.
- **A home page**, "Home" in the sidebar, for everyone who can log in. Groups come first, each with the names of what is on in it, then the
  rest by type; or everything by room, as Home Assistant's areas are. Each AC is a tile with its room's temperature. A device opens its
  settings, its timings and its last changes, and an AC opens with what will be sent to it already chosen. A switch says when a command is
  on its way, done or failed, and offers to try again. A room's thermometer is used as its AC's room temperature; fridges and freezers are
  listed too. One that is too warm, or has a low battery, is marked, and a tap opens its history.
- **A timings page**, "Timings" in the sidebar, also for everyone: adds, changes, deletes and switches schedules of the
  [Scheduler component](https://github.com/nielsfaber/scheduler-component). Each one is a card: what it switches, what it does next, its
  hours on a bar from midnight to midnight, and which devices of a group are on now. A tap opens it. They can run on days of the week, or
  on Shabbat, holidays and their eves, at a time or by the sun, and turn an AC on with settings of their own. Under Shabbat and
  holidays it also shows what runs then every week. The page says what kind of day today and tomorrow are, lets you choose another for
  today, and lists the coming year's holidays. Before anything that would switch a device at once, it asks.
- **One language on each phone.** The pages follow the language that Home Assistant is set to for that person, Hebrew or English: also the
  names of devices, rooms, groups and timings, and our pages' names in the sidebar. Common words are translated ("Kitchen lights",
  "Study AC"); for the rest, and to correct one, the setup page takes a second name for each device and room. It is kept as an alias in
  Home Assistant, so speaking knows it too.
- **Speaking to the home,** in Hebrew or English: tap "Speak" on the home page and say what to do. It is sent when you stop
  speaking. The browser turns the speech into text, so this needs a secure (https) address and a browser that can listen. Elsewhere, and
  in the Home Assistant app, the button is "Ask": you type, or use the microphone of the phone's own keyboard. It listens only after a tap,
  in Hebrew or English, which you choose next to the microphone. It switches lights, ACs ("the study AC on 23, heating"), the boiler ("for an hour") and shutters, says what
  is on and when a timing switches something next, and asks back when a sentence isn't clear. It also adds timings, for once or regular, at
  a time or by the sun: "turn on the cellar light every day from sunset to sunrise". It reads the timing back, and saves it only after
  you say yes. It uses fixed sentences: no AI model and no
  subscription. Home Assistant sends nothing out for it, but the browser may send the recording to the company that makes it. A boiler still turns itself off. The Assist button of the Home Assistant app
  does the same once you choose this integration as your assistant's conversation agent. The setup page can hide the Switcher's own
  switches from Home Assistant's assistant, which knows nothing of the boiler's time.
- **The first page:** once it is added, Home Assistant opens with "Home", for everyone who didn't choose another page. If a first page was
  already chosen for everyone, it stays. The setup page changes this, and removing the integration takes it back.
- **A Shabbat and holiday guard:** from sunset on the eve until 20 minutes after sunset at the end, it notices a device that isn't as its
  last timing left it. It starts by only watching. You can have it put the device back, or turn it off. It keeps only devices that have a
  timing for those days, never moves a shutter, and stops correcting a device after 3 times in an hour.
- **Reaching the home from outside,** through the owner's own [Tailscale](https://tailscale.com) account: a private network of the home
  and your phones, with nothing open to the internet. The setup page installs the Tailscale app, shows the link to sign in, sets Home
  Assistant up to answer, and shows a code to scan with each phone. Two settings are changed by hand at Tailscale, and the page
  links to them. Home Assistant restarts once; if its new web settings don't work, it returns to the old ones by itself. You are told if the
  home can't be reached any more, or if it was opened to the whole internet.
- **Alerts to the phones you choose:** a device that isn't connected for 3 hours, a timing that wasn't carried out, timings that stopped
  working, no recent backup, a fridge above 8° or a freezer above -12° for 5 minutes, what the guard found, and updates. They wait at night, on Shabbat and on holidays.
- **Updates:** it tells you about them, or installs them at night if you choose that: Home Assistant, its operating system,
  the Scheduler and this integration (once it has releases; the trial has none). It waits some days after a version comes out, makes a backup first, checks the devices and timings
  after, and never does it on Shabbat, a holiday or the two days before. Large version changes are left to you.
- **A diagnostics file** for asking for help, with no names, rooms, addresses, device IDs or location.
- **A short guide for the home's owner,** in Hebrew: [docs/guide.he.md](docs/guide.he.md).

## Known limits

- 13 of the 286 AC remotes that the Switcher library knows can't be used: 5 have no codes, 5 can't be turned on, and 3 have no code that
  is sure to turn the AC off. Others lack heating, a fan speed or a single temperature, which are then not offered or refused.
- For one remote (ELEC7022) the library sends the swing separately, so it can't be chosen.
- The timings page adds schedules of one device or group. A spoken one can have several devices: the page changes its days, times and
  name, not its devices. Others, such as those with an end date, conditions that aren't about the day, or devices that aren't all
  switched the same, are listed there and can be turned on and off, and are changed in the Scheduler's own card.
- An AC receives infrared codes and doesn't answer, so Home Assistant shows what was sent, not what the AC did.
- Turning a boiler on again while it is on starts its time anew. Turned on at the wall or in the app, only the Switcher app's own limit applies.
- A group holds only lights, or only ACs. Boilers, plugs and shutters can't be in one.
- A day runs from midnight to midnight. Candle-lighting times aren't used.
- Timings aren't read from the Switcher app: they have to be entered.
- The guard can't know that someone switched a device on purpose. To do that on Shabbat or a holiday, turn the guard off first.
- Speaking changes no timing yet, and says nothing about a shutter's. How well speech becomes text depends on the browser, or on the
  phone's keyboard. Either may use its maker's service for that.
- Home Assistant has one name for each device, so its own pages show that one in every language. Alerts are in the language of Home
  Assistant itself, not of each phone. A word that isn't known and has no second name stays as it was typed. Speaking knows the names and
  second names that were typed, not the page's own translations.
- Access from outside can be set up here only on Home Assistant's own operating system, and needs a Google, Microsoft, Apple or GitHub
  account: Tailscale has no sign-up by e-mail. Home Assistant Cloud is another way, paid, which this integration doesn't set up.
- Only thermometers that Home Assistant shows in °C are offered, and the limits for a fridge and a freezer are the same in every home.
- Alerts need the Home Assistant app on a phone. If Home Assistant itself stops, nothing can tell you.

## Try it on a test Home Assistant

You need Home Assistant 2026.12 or newer with the Switcher integration, and the Scheduler component (tried with 3.3.9) for the
timings.

1. Add the Switcher integration first, and check that Home Assistant shows your devices.
2. In the Marketplace, find *Scheduler component* and install it. It is in the catalog, so it needs no GitHub account; the Marketplace
   asks you to accept its warning once. Restart Home Assistant, then Settings → Devices & services → Add integration → *Scheduler*.
3. In the Marketplace, connect a GitHub account (a free one is enough). It is needed because this repository isn't in the Marketplace's
   catalog: both to add it and to get its updates.
4. Add `https://github.com/menaheme/switcher-home-trial` as a custom repository of type *Integration*, and install it.
5. Restart Home Assistant.
6. Settings → Devices & services → Add integration → *Switcher home (trial)*.
7. Open *Home setup* in the sidebar and go through its steps.
8. *Home* and *Timings* are in the sidebar too. To have them on a dashboard of your own, add the cards
   `custom:switcher-home-trial-devices` and `custom:switcher-home-trial-schedule`.

## Development

[CONTRIBUTING.md](CONTRIBUTING.md) has the branch rules, the tests, and what each file does. Problems and plans are tracked in
[Issues](https://github.com/menaheme/switcher-home-trial/issues).

## Licence

None yet: you can read the code here, but no permission is given to reuse it.

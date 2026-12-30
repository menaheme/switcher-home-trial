"""What "on" means for each AC. The choices are saved per AC; the season (cooling or heating) is one choice for the home.

A setting is a plain dict, as the integration's options keep it:
    {"mode": "season", "cool": 24, "heat": 23, "fan": "auto", "swing": False}
"season" follows the home's choice; "cool" and "heat" are the temperatures for each. What an AC's remote can't send is
never offered, and never sent as something else without a word (ac_commands.py, 5).

Imports no Home Assistant, so it can be tested without it.
"""

from dataclasses import replace

from aioswitcher.device import ThermostatFanLevel, ThermostatMode

from .ac_commands import Preset, can_send, choices

SEASON, COOL, HEAT = "season", "cool", "heat"
SEASONS = (COOL, HEAT)
MODES = {mode.name.lower(): mode for mode in ThermostatMode}
FANS = {fan.name.lower(): fan for fan in ThermostatFanLevel}
USUAL = {COOL: 24, HEAT: 23}
FAN_ORDER = ("auto", "medium", "low", "high")


class NotPossible(ValueError):
    """The AC's remote has no code for what is asked."""


def defaults(remote) -> dict:
    """What "on" means until someone chooses. Only for a remote that can turn its AC on."""
    has = choices_of(remote)
    main = next((mode for mode in (*SEASONS, *MODES) if mode in has))
    fans = [name for name in FAN_ORDER if FANS[name] in has[main].fans]
    return {
        "mode": SEASON if main in SEASONS else main,
        **{s: min(has[s].temperatures, key=lambda t: abs(t - USUAL[s])) if s in has else USUAL[s] for s in SEASONS},
        "fan": fans[0],
        "swing": False,
    }


def setting_of(remote, saved) -> dict:
    """The AC's whole setting: what was saved, over the defaults."""
    usual = defaults(remote)
    return {key: (saved or {}).get(key, value) for key, value in usual.items()}


def preset(remote, setting, season, mode=None, temperature=None, fan=None, swing=None) -> Preset:
    """What to send. The last four are asked for this once, and are sent as asked or not at all. The rest is the AC's
    own setting; there, a fan speed or swing that the mode doesn't have gives way to one that it has."""
    name = mode or (season if setting["mode"] == SEASON else setting["mode"])
    has = choices_of(remote).get(name)
    if has is None:
        raise NotPossible(f"its remote has no codes for {name}")
    if temperature is not None and not has.temperatures:
        raise NotPossible(f"{name} has no temperature")
    degrees = temperature if temperature is not None else setting[HEAT if name == HEAT else COOL]
    fans = [fan] if fan else [setting["fan"], *FAN_ORDER]
    swings = [swing] if swing is not None else [setting["swing"], False]
    for one_swing in swings:
        for one_fan in fans:
            sent = Preset(MODES[name], degrees, FANS[one_fan], one_swing)
            if can_send(remote, sent):
                return sent
    asked = [name, f"{degrees}°" if has.temperatures else "", f"{fan} fan" if fan else "", "swing" if swing else ""]
    raise NotPossible(f"its remote has no code for {', '.join(a for a in asked if a)}")


def other_temperature(remote, setting, season) -> int | None:
    """Another temperature to check an AC with, about 2 degrees from its own. None if it has no other."""
    try:
        own = preset(remote, setting, season)
    except NotPossible:
        return None
    others = [t for t in choices_of(remote)[own.mode.name.lower()].temperatures
              if t != own.temperature and can_send(remote, replace(own, temperature=t))]
    return min(others, key=lambda t: (abs(abs(t - own.temperature) - 2), t), default=None)


def offered(remote) -> dict:
    """{field: what can be chosen for it}. A field without a choice is left out."""
    has = choices_of(remote)
    modes = [SEASON] * any(s in has for s in SEASONS) + list(has)
    fans = [name for name in FANS if any(FANS[name] in c.fans for c in has.values())]
    found = {"mode": modes, **{s: has[s].temperatures for s in SEASONS if s in has}, "fan": fans,
             "swing": [False] + [True] * any(c.swing for c in has.values())}
    return {field: values for field, values in found.items() if len(values) > 1}


def wrong_field(remote, setting) -> str | None:
    """The field with a choice this AC could never get when it is turned on, or None."""
    has = choices_of(remote)
    modes = [s for s in SEASONS if s in has] if setting["mode"] == SEASON else [setting["mode"]]
    sent = []
    for mode in modes:
        try:
            sent.append(preset(remote, setting, None, mode=mode))
        except NotPossible:
            return mode if mode in SEASONS and mode in has else "mode"
    if not sent:
        return "mode"
    if all(p.fan is not FANS[setting["fan"]] for p in sent):
        return "fan"
    return "swing" if setting["swing"] and not any(p.swing for p in sent) else None


def choices_of(remote) -> dict:
    """{mode: what its remote has codes for with it (ac_commands.choices)}"""
    return {mode.name.lower(): has for mode, has in choices(remote).items()}

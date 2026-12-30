"""The home as voice_rules.py knows it: the same devices and groups as on the home page, with every name they have.

The same rules as in www/discover.js. An AC and a boiler are switched only with this integration's switch, and one that has none
yet is listed too: whoever asks for it hears that it isn't set up, and nothing else gets to switch it. No Home Assistant here.
"""

from dataclasses import dataclass

from .const import DOMAIN, SWITCHER
from .voice_rules import FAMILIES, Home, Thing


@dataclass(frozen=True)
class Row:
    """An entity that has a state, and is neither hidden nor in a category."""

    id: str
    platform: str
    names: tuple                  # its friendly name first, then its other ones
    device: str | None = None
    area: str | None = None       # its own, or its device's
    members: tuple | None = None  # of a group
    plug: bool = False            # by its device's model

    @property
    def domain(self):
        return self.id.split(".")[0]


def home_of(rows, rooms):
    """`rooms`: {area ID: (name, other names...)}"""
    def of(platform, domain):
        return [r for r in rows if r.platform == platform and r.domain == domain]

    own = {r.device: r for r in of(DOMAIN, "switch") if r.device}

    def by_own(kind, row):
        switch = own.get(row.device)
        # A boiler's is called "... with timer", and a kitchen timer isn't the boiler
        names = dict.fromkeys(row.names + (switch.names if switch and kind != "boiler" else ()))
        return Thing(row.id, kind, tuple(names), row.area, switch and switch.id)

    def plain(kind, row):
        return Thing(row.id, kind, row.names, row.area, row.id, row.members or ())

    lights = of(SWITCHER, "light")
    things = [plain("light", r) for r in lights]
    things += [plain("light_group", r) for r in of("group", "light") if set(r.members or ()) & {light.id for light in lights}]
    things += [by_own("ac", r) for r in of(SWITCHER, "climate")]
    things += [plain("ac_group", r) for r in of(DOMAIN, "switch") if not r.device and r.members is not None]
    things += [plain("plug", r) if r.plug else by_own("boiler", r) for r in of(SWITCHER, "switch")]
    things += [plain("cover", r) for r in of(SWITCHER, "cover")]
    things.sort(key=lambda t: (FAMILIES.index(t.family), t.is_group, t.names[0], t.id))
    return Home(tuple(things), {key: tuple(names) for key, names in rooms.items()})

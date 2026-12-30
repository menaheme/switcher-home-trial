"""What the guard does about a device that isn't as its schedules left it, and what it tells afterwards.

A device has to be wrong for a minute, and two minutes after its schedule was due. At most three corrections in an hour: after
that someone or something insists, and it is left alone until the hour has passed. No Home Assistant here; guard.py asks, and acts.

The log is a list of {"at", "what", "entity_id", "want", "schedule"}, oldest first. `what` is one of:
    saw      it was wrong           fixed    the guard corrected it      failed   the correction failed
    gave_up  after three times      right    it is as it should be again
"""

from datetime import datetime, timedelta

SAW, FIXED, FAILED, GAVE_UP, RIGHT = "saw", "fixed", "failed", "gave_up", "right"
FIX = "fix"        # what steps() asks for; guard.py writes FIXED or FAILED
WRONG_FOR = timedelta(minutes=1)
AFTER_SCHEDULE = timedelta(minutes=2)
MOST_FIXES = 3
AN_HOUR = timedelta(hours=1)
KEPT = 200         # entries of the log


def steps(wanted, states, log, now, keep, only_off=()):
    """[(what, device)] for this minute. `states` is {device: ("on" or "off", since when)}, without those that aren't
    connected. `log` is of this Shabbat or holiday. Devices in `only_off` are never turned on: a boiler."""
    found = []
    for device, want in wanted.items():
        if device not in states:
            continue
        state, since = states[device]
        own = [e for e in log if e["entity_id"] == device]
        is_open = bool(own) and own[-1]["what"] != RIGHT
        to = "on" if want.on else "off"
        if state == to:
            if is_open:
                found.append((RIGHT, device))
            continue
        if now - since < WRONG_FOR or now - want.since < AFTER_SCHEDULE:
            continue
        if not is_open or own[-1]["want"] != to:
            found.append((SAW, device))
        if not keep or (want.on and device in only_off):
            continue
        lately = [e["what"] for e in own if now - datetime.fromisoformat(e["at"]) < AN_HOUR]
        if lately.count(FIXED) + lately.count(FAILED) < MOST_FIXES:
            found.append((FIX, device))
        elif GAVE_UP not in lately:
            found.append((GAVE_UP, device))
    return found


def episodes(log):
    """[{"entity_id", "want", "schedule", "from", "to", "fixed", "failed", "gave_up"}]: each time a device was wrong, oldest
    first. `to` is None when it was still wrong at the end; the others count."""
    found, last = [], {}
    for e in log:
        episode = last.get(e["entity_id"])
        if e["what"] == SAW or (episode is None and e["what"] != RIGHT):
            episode = last[e["entity_id"]] = {"entity_id": e["entity_id"], "want": e["want"], "schedule": e["schedule"], "from": e["at"], "to": None,
                                              FIXED: 0, FAILED: 0, GAVE_UP: 0}
            found.append(episode)
        if e["what"] == RIGHT:
            if episode:
                episode["to"] = e["at"]
            last.pop(e["entity_id"], None)
        elif e["what"] != SAW:
            episode[e["what"]] += 1
    return found

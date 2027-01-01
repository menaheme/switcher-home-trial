"""Names used in more than one file."""

DOMAIN = "switcher_home_trial"
SWITCHER = "switcher_kis"   # Home Assistant's own Switcher integration

# The integration's options
CONF_GROUPS = "groups"      # [{"name": ..., "entity_id": [climate entities]}]
CONF_ACS = "acs"            # {Switcher device ID: the AC's setting (ac_settings.py)}
CONF_BOILERS = "boilers"    # {Switcher device ID: minutes until it turns itself off}
CONF_SEASON = "season"      # "cool" or "heat", for every AC that follows the season
CONF_GUARD = "guard"        # what the guard does on Shabbat and holidays, one of:
GUARD_OFF, GUARD_WATCH, GUARD_KEEP = GUARD_CHOICES = "off", "watch", "keep"   # nothing, only writes it down, corrects it
CONF_UPDATES = "updates"    # what is done about a new version, one of:
UPDATES_OFF, UPDATES_TELL, UPDATES_INSTALL = UPDATES_CHOICES = "off", "tell", "install"
CONF_PHONES = "phones"      # ["mobile_app_..."]: the notify actions that alerts are sent to
CONF_NEW = "new"            # in the entry's data, not its options: it was never set up yet
CONF_SENSORS = "sensors"    # {a temperature sensor's entity ID: what it measures, one of:}
SENSOR_ROOM, SENSOR_FRIDGE, SENSOR_FREEZER, SENSOR_NONE = SENSOR_KINDS = "room", "fridge", "freezer", "none"   # none: not shown

SERVICE_TURN_ON_WITH = "turn_on_with"
HAS_SETTINGS = 1            # the feature of a switch that takes that action: an AC or a group, not a boiler
BOILER_MINUTES = 150        # unless less is chosen; Home Assistant's own action takes no more
SIGNAL_SEASON = f"{DOMAIN}_season"   # the season was changed
SIGNAL_DAYS = f"{DOMAIN}_days"       # what a day is may have changed
SIGNAL_GUARD = f"{DOMAIN}_guard"     # whether the guard is on duty, what it found, or the choice
SIGNAL_UPDATES = f"{DOMAIN}_updates"   # the choice about updates was changed

"""Names used in more than one file."""

DOMAIN = "switcher_home_trial"
SWITCHER = "switcher_kis"   # Home Assistant's own Switcher integration

# The integration's options
CONF_GROUPS = "groups"      # [{"name": ..., "entity_id": [climate entities]}]
CONF_ACS = "acs"            # {Switcher device ID: the AC's setting (ac_settings.py)}
CONF_BOILERS = "boilers"    # {Switcher device ID: minutes until it turns itself off}
CONF_SEASON = "season"      # "cool" or "heat", for every AC that follows the season

SERVICE_TURN_ON_WITH = "turn_on_with"
HAS_SETTINGS = 1            # the feature of a switch that takes that action: an AC or a group, not a boiler
BOILER_MINUTES = 150        # unless less is chosen; Home Assistant's own action takes no more
SIGNAL_SEASON = f"{DOMAIN}_season"   # the season was changed
SIGNAL_DAYS = f"{DOMAIN}_days"       # what a day is may have changed

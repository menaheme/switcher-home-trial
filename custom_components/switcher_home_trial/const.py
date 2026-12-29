"""Names used in more than one file."""

DOMAIN = "switcher_home_trial"
SWITCHER = "switcher_kis"   # Home Assistant's own Switcher integration

# The integration's options
CONF_GROUPS = "groups"      # [{"name": ..., "entity_id": [climate entities]}]
CONF_ACS = "acs"            # {Switcher device ID: the AC's setting (ac_settings.py)}
CONF_SEASON = "season"      # "cool" or "heat", for every AC that follows the season

SERVICE_TURN_ON_WITH = "turn_on_with"
SIGNAL_SEASON = f"{DOMAIN}_season"   # the season was changed

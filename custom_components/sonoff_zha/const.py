"""Constants for the SONOFF ZHA support package."""

DOMAIN = "sonoff_zha"
VERSION = "0.1.0"

# Zigbee (manufacturer, model) of the bundled SNZB-02DR2 quirk. Must equal
# MANUFACTURER/MODEL in quirks/sonoff_snzb02dr2.py (the quirk cannot import
# from here: it has to stay self-contained for custom_quirks_path loading);
# a test enforces it.
SNZB02DR2_MODEL_INFO = ("SONOFF", "SNZB-02DR2")

# Where bundled automation blueprints are installed under the HA config
# directory: <config>/blueprints/automation/sonoff_zha/.
BLUEPRINTS_SUBDIR = ("blueprints", "automation", DOMAIN)

# Name of the bundled blueprint directory inside the integration package
# (custom_components/sonoff_zha/blueprints/).
BLUEPRINTS_BUNDLED_DIR = "blueprints"

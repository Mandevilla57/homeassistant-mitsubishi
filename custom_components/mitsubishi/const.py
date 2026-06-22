"""Constants for the Mitsubishi Air Conditioner integration."""

DOMAIN = "mitsubishi"

# Update interval
DEFAULT_SCAN_INTERVAL = 30  # seconds

# Configuration
CONF_ENCRYPTION_KEY = "encryption_key"
DEFAULT_ENCRYPTION_KEY = "unregistered"
CONF_ADMIN_USERNAME = "admin_username"
DEFAULT_ADMIN_USERNAME = "admin"
CONF_ADMIN_PASSWORD = "admin_password"
DEFAULT_ADMIN_PASSWORD = "me1debug@0567"
CONF_SCAN_INTERVAL = "scan_interval"

# Experimental Features
CONF_EXPERIMENTAL_FEATURES = "experimental_features"

# Remote Temperature Configuration (experimental)
CONF_EXTERNAL_TEMP_ENTITY = "external_temperature_entity"
CONF_REMOTE_TEMP_MODE = "remote_temp_mode"

# Temperature Source Modes
TEMP_SOURCE_INTERNAL = "Internal"
TEMP_SOURCE_REMOTE = "Remote"

# Air-to-Water (Ecodan) — DHW water heater operation modes
DHW_OPERATION_NORMAL = "normal"
DHW_OPERATION_ECO = "eco"
DHW_OPERATION_BOOST = "Boost"

# Air-to-Water (Ecodan) — flow temperature range (°C) for zone climate entities
ATW_MIN_FLOW_TEMP = 10.0
ATW_MAX_FLOW_TEMP = 60.0

# Air-to-Water (Ecodan) — DHW tank setpoint range (°C)
ATW_MIN_DHW_TEMP = 30.0
ATW_MAX_DHW_TEMP = 60.0

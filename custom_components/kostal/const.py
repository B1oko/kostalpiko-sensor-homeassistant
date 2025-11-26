"""Constants for the Kostal piko integration."""
from datetime import timedelta

from homeassistant.const import (
    POWER_WATT,
    ENERGY_KILO_WATT_HOUR,
    VOLT,
    ELECTRICAL_CURRENT_AMPERE,
)

DOMAIN = "kostal"

DEFAULT_NAME = "Kostal piko"

MIN_TIME_BETWEEN_UPDATES = timedelta(seconds=30)

# Inverter model configuration
CONF_INVERTER_MODEL = "inverter_model"

# Supported inverter models
INVERTER_MODEL_PIKO_55 = "piko_5.5"
INVERTER_MODEL_PIKO_36_MP_PLUS = "piko_3.6-1_mp_plus"

INVERTER_MODELS = {
    INVERTER_MODEL_PIKO_55: "PIKO 5.5",
    INVERTER_MODEL_PIKO_36_MP_PLUS: "PIKO 3.6-1 MP plus",
}

# Default model (for backward compatibility)
DEFAULT_INVERTER_MODEL = INVERTER_MODEL_PIKO_55

# XML field mapping for PIKO 3.6-1 MP plus
# Maps XML Measurement Type attributes to sensor data indices
XML_MEASUREMENT_MAP = {
    "AC_Voltage": "ac_voltage",
    "AC_Current": "ac_current",
    "AC_Power": "ac_power",
    "AC_Power_fast": "ac_power_fast",
    "AC_Frequency": "ac_frequency",
    "DC_Voltage": "dc_voltage",
    "DC_Current": "dc_current",
    "LINK_Voltage": "link_voltage",
    "GridPower": "grid_power",
    "GridConsumedPower": "grid_consumed_power",
    "GridInjectedPower": "grid_injected_power",
    "OwnConsumedPower": "own_consumed_power",
    "Derating": "derating",
}

SENSOR_TYPES = {
    "solar_generator_power": ["Solar generator power", POWER_WATT, "mdi:solar-power"],
    "consumption_phase_1": ["Consumption phase 1", POWER_WATT, "mdi:power-socket-eu"],
    "consumption_phase_2": ["Consumption phase 2", POWER_WATT, "mdi:power-socket-eu"],
    "consumption_phase_3": ["Consumption phase 3", POWER_WATT, "mdi:power-socket-eu"],
    "current_power": ["Current power", POWER_WATT, "mdi:solar-power"],
    "total_energy": ["Total energy", ENERGY_KILO_WATT_HOUR, "mdi:solar-power"],
    "daily_energy": ["Daily energy", ENERGY_KILO_WATT_HOUR, "mdi:solar-power"],
    "string1_voltage": ["String 1 voltage", VOLT, "mdi:current-ac"],
    "string1_current": ["String 1 current", ELECTRICAL_CURRENT_AMPERE, "mdi:flash"],
    "string2_voltage": ["String 2 voltage", VOLT, "mdi:current-ac"],
    "string2_current": ["String 2 current", ELECTRICAL_CURRENT_AMPERE, "mdi:flash"],
    "string3_voltage": ["String 3 voltage", VOLT, "mdi:current-ac"],
    "string3_current": ["String 3 current", ELECTRICAL_CURRENT_AMPERE, "mdi:flash"],
    "l1_voltage": ["L1 voltage", VOLT, "mdi:current-ac"],
    "l1_power": ["L1 power", POWER_WATT, "mdi:power-plug"],
    "l2_voltage": ["L2 voltage", VOLT, "mdi:current-ac"],
    "l2_power": ["L2 power", POWER_WATT, "mdi:power-plug"],
    "l3_voltage": ["L3 voltage", VOLT, "mdi:current-ac"],
    "l3_power": ["L3 power", POWER_WATT, "mdi:power-plug"],
    "status": ["Status", None, "mdi:solar-power"],
}

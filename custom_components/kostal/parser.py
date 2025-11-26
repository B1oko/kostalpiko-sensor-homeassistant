"""Parsers for different Kostal PIKO inverter models."""
from abc import ABC, abstractmethod
import logging
import xml.etree.ElementTree as ET
from typing import Any

import requests
from requests.exceptions import RequestException

from kostalpyko.kostalpyko import Piko

from .const import INVERTER_MODEL_PIKO_55, INVERTER_MODEL_PIKO_36_MP_PLUS

_LOGGER = logging.getLogger(__name__)


class BasePikoParser(ABC):
    """Base class for PIKO inverter parsers."""

    def __init__(self, host: str, username: str | None = None, password: str | None = None):
        """Initialize the parser."""
        self.host = host
        self.username = username
        self.password = password

    @abstractmethod
    def get_info(self) -> list[Any]:
        """Get inverter information (serial, model, etc.)."""
        pass

    @abstractmethod
    def get_raw_content(self) -> list[Any] | None:
        """Get raw data content from inverter."""
        pass

    @abstractmethod
    def get_content_of_own_consumption(self) -> list[Any] | None:
        """Get BA sensor data (own consumption) if available."""
        pass


class Piko55Parser(BasePikoParser):
    """Parser for PIKO 5.5 inverter using web scraping."""

    def __init__(self, host: str, username: str, password: str):
        """Initialize the PIKO 5.5 parser."""
        super().__init__(host, username, password)
        self.piko = Piko(host, username, password)

    def get_info(self) -> list[Any]:
        """Get inverter information."""
        try:
            # pylint: disable=protected-access
            return self.piko._get_info()
        except Exception as err:
            _LOGGER.error("Error getting PIKO 5.5 info: %s", err)
            return []

    def get_raw_content(self) -> list[Any] | None:
        """Get raw content from inverter."""
        try:
            # pylint: disable=protected-access
            return self.piko._get_raw_content()
        except Exception as err:
            _LOGGER.error("Error getting PIKO 5.5 raw content: %s", err)
            return None

    def get_content_of_own_consumption(self) -> list[Any] | None:
        """Get BA sensor content from inverter."""
        try:
            # pylint: disable=protected-access
            return self.piko._get_content_of_own_consumption()
        except Exception as err:
            _LOGGER.debug("BA sensor not available or error: %s", err)
            return None


class Piko36MPPlusParser(BasePikoParser):
    """Parser for PIKO 3.6-1 MP plus inverter using XML."""

    def __init__(self, host: str):
        """Initialize the PIKO 3.6-1 MP plus parser."""
        super().__init__(host)
        # Ensure host has protocol
        if not host.startswith(("http://", "https://")):
            self.host = f"http://{host}"
        self.xml_url = f"{self.host}/measurements.xml"

    def _fetch_xml(self) -> ET.Element | None:
        """Fetch and parse XML from inverter."""
        try:
            response = requests.get(self.xml_url, timeout=10)
            response.raise_for_status()
            return ET.fromstring(response.content)
        except RequestException as err:
            _LOGGER.error("Error fetching XML from PIKO 3.6-1 MP plus: %s", err)
            return None
        except ET.ParseError as err:
            _LOGGER.error("Error parsing XML from PIKO 3.6-1 MP plus: %s", err)
            return None

    def _get_measurement_value(self, root: ET.Element, measurement_type: str) -> float | None:
        """Get measurement value by type from XML."""
        # Use XPath-like search for Measurement elements with specific Type
        for measurement in root.findall(".//Measurement"):
            if measurement.get("Type") == measurement_type:
                value = measurement.get("Value")
                if value:
                    try:
                        return float(value)
                    except (ValueError, TypeError):
                        _LOGGER.warning("Invalid value for %s: %s", measurement_type, value)
                break
        return None

    def get_info(self) -> list[Any]:
        """Get inverter information from XML."""
        root = self._fetch_xml()
        if root is None:
            return ["unknown", "PIKO 3.6-1 MP plus"]

        device = root.find("Device")
        if device is not None:
            serial = device.get("Serial", "unknown")
            name = device.get("Name", "PIKO 3.6-1 MP plus")
            return [serial, name]

        return ["unknown", "PIKO 3.6-1 MP plus"]

    def get_raw_content(self) -> list[Any] | None:
        """Get raw content from XML and convert to compatible format."""
        root = self._fetch_xml()
        if root is None:
            return None

        # Extract measurements
        ac_voltage = self._get_measurement_value(root, "AC_Voltage")
        ac_power = self._get_measurement_value(root, "AC_Power")
        ac_frequency = self._get_measurement_value(root, "AC_Frequency")
        dc_voltage = self._get_measurement_value(root, "DC_Voltage")
        dc_current = self._get_measurement_value(root, "DC_Current")
        grid_power = self._get_measurement_value(root, "GridPower")
        grid_consumed = self._get_measurement_value(root, "GridConsumedPower")
        grid_injected = self._get_measurement_value(root, "GridInjectedPower")
        own_consumed = self._get_measurement_value(root, "OwnConsumedPower")
        derating = self._get_measurement_value(root, "Derating")

        # Convert to format compatible with PIKO 5.5 structure
        # Structure: [current_power, total_energy, daily_energy, string1_voltage,
        #            l1_voltage, string1_current, l1_power, string2_voltage,
        #            l2_voltage, string2_current, l2_power, l3_voltage (2 strings) or string3_voltage (3 strings),
        #            l3_power (2 strings) or string3_current (3 strings),
        #            status (2 strings) or l3_voltage (3 strings),
        #            l3_power (3 strings), status (3 strings)]

        # For PIKO 3.6-1 MP plus, we map:
        # - AC_Power -> current_power (index 0)
        # - We don't have total/daily energy in XML, set to None
        # - DC_Voltage -> string1_voltage (index 3), assume single string
        # - AC_Voltage -> l1_voltage (index 4), assume same for all phases
        # - DC_Current -> string1_current (index 5)
        # - AC_Power/3 -> l1_power (index 6), distribute equally
        # - DC_Voltage -> string2_voltage (index 7), assume same as string1
        # - AC_Voltage -> l2_voltage (index 8)
        # - DC_Current -> string2_current (index 9), assume same as string1
        # - AC_Power/3 -> l2_power (index 10)
        # - AC_Voltage -> l3_voltage (index 11 for 2 strings)
        # - AC_Power/3 -> l3_power (index 12 for 2 strings)
        # - Derating -> status (index 13 for 2 strings)

        # Calculate power per phase (assume equal distribution)
        # Only calculate if we have AC power value
        power_per_phase = (ac_power / 3) if ac_power is not None else None

        # Build data array compatible with PIKO 5.5 format (2 strings configuration)
        # Ensure we always return a list with at least 14 elements
        data = [
            ac_power,  # 0: current_power
            None,  # 1: total_energy (not available in XML)
            None,  # 2: daily_energy (not available in XML)
            dc_voltage,  # 3: string1_voltage
            ac_voltage,  # 4: l1_voltage
            dc_current,  # 5: string1_current
            power_per_phase,  # 6: l1_power
            dc_voltage,  # 7: string2_voltage (assume same as string1)
            ac_voltage,  # 8: l2_voltage
            dc_current,  # 9: string2_current (assume same as string1)
            power_per_phase,  # 10: l2_power
            ac_voltage,  # 11: l3_voltage
            power_per_phase,  # 12: l3_power
            derating,  # 13: status (using derating as status indicator)
        ]

        # Ensure list has at least 14 elements (for 2 strings) or 16 (for 3 strings)
        # For PIKO 3.6-1 MP plus, we assume 2 strings configuration
        while len(data) < 14:
            data.append(None)

        return data

    def get_content_of_own_consumption(self) -> list[Any] | None:
        """Get own consumption data from XML."""
        root = self._fetch_xml()
        if root is None:
            return None

        own_consumed = self._get_measurement_value(root, "OwnConsumedPower")
        grid_consumed = self._get_measurement_value(root, "GridConsumedPower")
        grid_injected = self._get_measurement_value(root, "GridInjectedPower")
        grid_power = self._get_measurement_value(root, "GridPower")

        # Calculate solar generator power (total generated)
        # If we have grid power and own consumed, we can estimate
        # For now, return None as BA sensor data structure is different
        # This can be enhanced later if needed

        if own_consumed is not None:
            # Return in format similar to BA sensor data
            # Structure: [?, ?, ?, ?, ?, solar_generator_power, ?, ?, consumption_phase_1, consumption_phase_2, consumption_phase_3]
            # We don't have all the data, so return minimal structure
            return [
                None, None, None, None, None,
                None,  # 5: solar_generator_power (not directly available)
                None, None,
                None,  # 8: consumption_phase_1 (could use own_consumed/3)
                None,  # 9: consumption_phase_2
                None,  # 10: consumption_phase_3
            ]

        return None


def create_parser(model: str, host: str, username: str | None = None, password: str | None = None) -> BasePikoParser:
    """Factory function to create the appropriate parser."""
    if model == INVERTER_MODEL_PIKO_55:
        if not username or not password:
            raise ValueError("Username and password are required for PIKO 5.5")
        return Piko55Parser(host, username, password)
    elif model == INVERTER_MODEL_PIKO_36_MP_PLUS:
        return Piko36MPPlusParser(host)
    else:
        raise ValueError(f"Unsupported inverter model: {model}")


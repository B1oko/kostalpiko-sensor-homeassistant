"""Config flow for Kostal piko integration."""
import logging
import xml.etree.ElementTree as ET

import voluptuous as vol
import requests
from requests.exceptions import HTTPError, ConnectTimeout, RequestException

from homeassistant import config_entries, exceptions
import homeassistant.helpers.config_validation as cv

from homeassistant.const import (
    CONF_NAME,
    CONF_HOST,
    CONF_USERNAME,
    CONF_PASSWORD,
    CONF_MONITORED_CONDITIONS,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import slugify

from .const import (
    DOMAIN,
    DEFAULT_NAME,
    SENSOR_TYPES,
    CONF_INVERTER_MODEL,
    INVERTER_MODELS,
    INVERTER_MODEL_PIKO_55,
    INVERTER_MODEL_PIKO_36_MP_PLUS,
    DEFAULT_INVERTER_MODEL,
)
from .parser import create_parser

_LOGGER = logging.getLogger(__name__)


# DATA_SCHEMA = vol.Schema({"host": str, "username": str, "password": str})

SUPPORTED_SENSOR_TYPES = list(SENSOR_TYPES)

DEFAULT_MONITORED_CONDITIONS = [
    "current_power",
    "total_energy",
    "daily_energy",
    "status",
]


@callback
def kostal_entries(hass: HomeAssistant):
    """Return the hosts for the domain."""
    return set(
        (entry.data[CONF_HOST]) for entry in hass.config_entries.async_entries(DOMAIN)
    )


class KostalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Kostal piko."""

    VERSION = 1

    CONNECTION_CLASS = config_entries.CONN_CLASS_LOCAL_POLL

    # @staticmethod
    # @callback
    # def async_get_options_flow(config_entry):
    #     """Get the options flow for this handler."""
    #     return KostalOptionsFlowHandler(config_entry)

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._errors = {}

    def _host_in_configuration_exists(self, host) -> bool:
        """Return True if site_id exists in configuration."""
        if host in kostal_entries(self.hass):
            return True
        return False

    def _check_host_piko55(self, host, username, password) -> bool:
        """Check if we can connect to PIKO 5.5 inverter."""
        from kostalpyko.kostalpyko import Piko
        piko = Piko(host, username, password)
        try:
            # pylint: disable=protected-access
            response = piko._get_info()
            if not response or len(response) < 2:
                self._errors[CONF_HOST] = "invalid_response"
                return False
        except (ConnectTimeout, HTTPError):
            self._errors[CONF_HOST] = "could_not_connect"
            return False
        except Exception as err:
            _LOGGER.error("Error checking PIKO 5.5 connection: %s", err)
            self._errors[CONF_HOST] = "could_not_connect"
            return False

        return True

    def _check_host_piko36_mp_plus(self, host) -> bool:
        """Check if we can connect to PIKO 3.6-1 MP plus inverter."""
        # Ensure host has protocol
        if not host.startswith(("http://", "https://")):
            host = f"http://{host}"
        xml_url = f"{host}/measurements.xml"

        try:
            response = requests.get(xml_url, timeout=10)
            response.raise_for_status()
            # Try to parse XML to validate
            ET.fromstring(response.content)
            return True
        except RequestException as err:
            _LOGGER.error("Error connecting to PIKO 3.6-1 MP plus: %s", err)
            self._errors[CONF_HOST] = "could_not_connect"
            return False
        except ET.ParseError as err:
            _LOGGER.error("Invalid XML response from PIKO 3.6-1 MP plus: %s", err)
            self._errors[CONF_HOST] = "invalid_response"
            return False

    def _check_host(self, model, host, username=None, password=None) -> bool:
        """Check if we can connect to the kostal inverter based on model."""
        if model == INVERTER_MODEL_PIKO_55:
            if not username or not password:
                self._errors[CONF_USERNAME] = "username_required"
                return False
            return self._check_host_piko55(host, username, password)
        elif model == INVERTER_MODEL_PIKO_36_MP_PLUS:
            return self._check_host_piko36_mp_plus(host)
        else:
            self._errors["base"] = "unknown_model"
            return False

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        self._errors = {}

        if user_input is not None:
            name = slugify(user_input.get(CONF_NAME, DEFAULT_NAME))
            model = user_input.get(CONF_INVERTER_MODEL, DEFAULT_INVERTER_MODEL)
            host = user_input[CONF_HOST].strip()

            # Ensure host has protocol
            if not host.startswith(("http://", "https://")):
                host = f"http://{host}"

            if self._host_in_configuration_exists(host):
                self._errors[CONF_HOST] = "host_exists"
            else:
                username = user_input.get(CONF_USERNAME, "").strip() if model == INVERTER_MODEL_PIKO_55 else None
                password = user_input.get(CONF_PASSWORD, "") if model == INVERTER_MODEL_PIKO_55 else None
                conditions = user_input[CONF_MONITORED_CONDITIONS]

                can_connect = await self.hass.async_add_executor_job(
                    self._check_host, model, host, username, password
                )
                if can_connect:
                    data = {
                        CONF_HOST: host,
                        CONF_INVERTER_MODEL: model,
                        CONF_MONITORED_CONDITIONS: conditions,
                    }
                    # Only add username/password for PIKO 5.5
                    if model == INVERTER_MODEL_PIKO_55:
                        data[CONF_USERNAME] = username
                        data[CONF_PASSWORD] = password

                    return self.async_create_entry(
                        title=name,
                        data=data,
                    )
        else:
            user_input = {}
            user_input[CONF_NAME] = DEFAULT_NAME
            user_input[CONF_HOST] = "http://"
            user_input[CONF_INVERTER_MODEL] = DEFAULT_INVERTER_MODEL
            user_input[CONF_USERNAME] = ""
            user_input[CONF_PASSWORD] = ""
            user_input[CONF_MONITORED_CONDITIONS] = DEFAULT_MONITORED_CONDITIONS

        default_monitored_conditions = (
            [] if self._async_current_entries() else DEFAULT_MONITORED_CONDITIONS
        )
        selected_model = user_input.get(CONF_INVERTER_MODEL, DEFAULT_INVERTER_MODEL)

        # Build schema - username/password are optional but will be validated
        # based on selected model
        schema_dict = {
            vol.Required(
                CONF_NAME, default=user_input.get(CONF_NAME, DEFAULT_NAME)
            ): str,
            vol.Required(
                CONF_INVERTER_MODEL,
                default=selected_model,
            ): vol.In(INVERTER_MODELS),
            vol.Required(CONF_HOST, default=user_input.get(CONF_HOST, "http://")): str,
            vol.Required(
                CONF_MONITORED_CONDITIONS, default=default_monitored_conditions
            ): cv.multi_select(SUPPORTED_SENSOR_TYPES),
        }

        # Add username/password fields conditionally
        # For PIKO 5.5 they are required, for PIKO 3.6-1 MP plus they are optional (hidden in UI)
        if selected_model == INVERTER_MODEL_PIKO_55:
            schema_dict[vol.Required(
                CONF_USERNAME,
                default=user_input.get(CONF_USERNAME, ""),
                description={"suggested_value": "pvserver"}
            )] = str
            schema_dict[vol.Required(
                CONF_PASSWORD,
                default=user_input.get(CONF_PASSWORD, "")
            )] = str
        else:
            # Optional for PIKO 3.6-1 MP plus (won't be shown but won't cause errors)
            schema_dict[vol.Optional(
                CONF_USERNAME,
                default=""
            )] = str
            schema_dict[vol.Optional(
                CONF_PASSWORD,
                default=""
            )] = str

        setup_schema = vol.Schema(schema_dict)

        return self.async_show_form(
            step_id="user", data_schema=setup_schema, errors=self._errors
        )

    async def async_step_import(self, user_input=None):
        """Import a config entry."""
        if user_input is None:
            return self.async_abort(reason="invalid_config")
        
        host = user_input.get(CONF_HOST, "").strip()
        if not host.startswith(("http://", "https://")):
            host = f"http://{host}"
        user_input[CONF_HOST] = host
        
        # Add default model if not present (for backward compatibility)
        if CONF_INVERTER_MODEL not in user_input:
            user_input[CONF_INVERTER_MODEL] = DEFAULT_INVERTER_MODEL
        
        if self._host_in_configuration_exists(host):
            return self.async_abort(reason="host_exists")
        return await self.async_step_user(user_input)


class CannotConnect(exceptions.HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(exceptions.HomeAssistantError):
    """Error to indicate there is invalid auth."""

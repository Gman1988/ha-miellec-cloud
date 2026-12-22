"""Sensor platform for Miellec Cloud."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import MiellecConfigEntry
from .api import MiellecInverterData, MiellecLoggerData
from .const import DOMAIN, SYSTEM_WORK_STATUS_MAP
from .coordinator import MiellecDataUpdateCoordinator


def _to_float(value: Any) -> float | None:
    """Safely convert a value to float."""
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    """Safely convert a value to int."""
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _format_work_status(value: Any) -> str | None:
    """Format SystemWorkStatus code with safe fallback."""
    code = _to_int(value)
    if code is None:
        return None
    return SYSTEM_WORK_STATUS_MAP.get(code, str(code))


@dataclass(frozen=True, kw_only=True)
class MiellecInverterSensorDescription(SensorEntityDescription):
    """Describe a Miellec Cloud inverter sensor."""

    value_fn: Callable[[MiellecInverterData], Any]


@dataclass(frozen=True, kw_only=True)
class MiellecLoggerSensorDescription(SensorEntityDescription):
    """Describe a Miellec Cloud logger diagnostic sensor."""

    value_fn: Callable[[MiellecLoggerData], Any]


INVERTER_SENSORS: tuple[MiellecInverterSensorDescription, ...] = (
    # --- PV ---
    MiellecInverterSensorDescription(
        key="pv_power",
        translation_key="pv_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.second_level.get("PVTotalPower")),
    ),
    MiellecInverterSensorDescription(
        key="pv1_power",
        translation_key="pv1_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.pv.get("Power1")),
    ),
    MiellecInverterSensorDescription(
        key="pv2_power",
        translation_key="pv2_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.pv.get("Power2")),
    ),
    MiellecInverterSensorDescription(
        key="pv3_power",
        translation_key="pv3_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.pv.get("Power3")),
    ),
    MiellecInverterSensorDescription(
        key="pv4_power",
        translation_key="pv4_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.pv.get("Power4")),
    ),
    MiellecInverterSensorDescription(
        key="pv1_voltage",
        translation_key="pv1_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        value_fn=lambda inv: _to_float(inv.pv.get("Voltage1")),
    ),
    MiellecInverterSensorDescription(
        key="pv2_voltage",
        translation_key="pv2_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        value_fn=lambda inv: _to_float(inv.pv.get("Voltage2")),
    ),
    MiellecInverterSensorDescription(
        key="pv_total_energy",
        translation_key="pv_total_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.pv.get("TotalEnergy")),
    ),
    MiellecInverterSensorDescription(
        key="pv1_total_energy",
        translation_key="pv1_total_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.pv.get("PV1EnergyTotal")),
    ),
    MiellecInverterSensorDescription(
        key="pv2_total_energy",
        translation_key="pv2_total_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.pv.get("PV2EnergyTotal")),
    ),
    MiellecInverterSensorDescription(
        key="daily_pv_energy",
        translation_key="daily_pv_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.additional.get("DailyTotalPVPower")),
    ),
    # --- Grid ---
    MiellecInverterSensorDescription(
        key="grid_power",
        translation_key="grid_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.grid.get("TotalActivePower")),
    ),
    MiellecInverterSensorDescription(
        key="grid_power_a",
        translation_key="grid_power_a",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.grid.get("PowerA")),
    ),
    MiellecInverterSensorDescription(
        key="grid_power_b",
        translation_key="grid_power_b",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.grid.get("PowerB")),
    ),
    MiellecInverterSensorDescription(
        key="grid_power_c",
        translation_key="grid_power_c",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.grid.get("PowerC")),
    ),
    MiellecInverterSensorDescription(
        key="grid_voltage_a",
        translation_key="grid_voltage_a",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        value_fn=lambda inv: _to_float(inv.grid.get("VoltageA")),
    ),
    MiellecInverterSensorDescription(
        key="grid_voltage_b",
        translation_key="grid_voltage_b",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.grid.get("VoltageB")),
    ),
    MiellecInverterSensorDescription(
        key="grid_voltage_c",
        translation_key="grid_voltage_c",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.grid.get("VoltageC")),
    ),
    MiellecInverterSensorDescription(
        key="grid_frequency",
        translation_key="grid_frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        value_fn=lambda inv: _to_float(inv.grid.get("Frequency")),
    ),
    MiellecInverterSensorDescription(
        key="grid_total_buy",
        translation_key="grid_total_buy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.grid.get("TotalBuy")),
    ),
    MiellecInverterSensorDescription(
        key="grid_total_sell",
        translation_key="grid_total_sell",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.grid.get("TotalSell")),
    ),
    MiellecInverterSensorDescription(
        key="daily_grid_buy",
        translation_key="daily_grid_buy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.additional.get("DailyGridBuyPower")),
    ),
    MiellecInverterSensorDescription(
        key="daily_grid_sell",
        translation_key="daily_grid_sell",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.additional.get("DailyGridSellPower")),
    ),
    # --- Battery ---
    MiellecInverterSensorDescription(
        key="battery_soc",
        translation_key="battery_soc",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda inv: _to_float(inv.battery.get("StateOfCharge")),
    ),
    MiellecInverterSensorDescription(
        key="battery_power",
        translation_key="battery_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.battery.get("power1")),
    ),
    MiellecInverterSensorDescription(
        key="battery_current",
        translation_key="battery_current",
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        value_fn=lambda inv: _to_float(inv.battery.get("current1")),
    ),
    MiellecInverterSensorDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        value_fn=lambda inv: _to_float(inv.battery.get("VoltageDC")),
    ),
    MiellecInverterSensorDescription(
        key="battery_health",
        translation_key="battery_health",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda inv: _to_float(inv.battery.get("BatteryHealth")),
    ),
    MiellecInverterSensorDescription(
        key="battery_temp_high",
        translation_key="battery_temp_high",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda inv: _to_float(inv.battery.get("CellTempHigh")),
    ),
    MiellecInverterSensorDescription(
        key="battery_temp_low",
        translation_key="battery_temp_low",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda inv: _to_float(inv.battery.get("CellTempLow")),
    ),
    MiellecInverterSensorDescription(
        key="battery_cell_max_voltage",
        translation_key="battery_cell_max_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.battery.get("CellMaxVoltage")),
    ),
    MiellecInverterSensorDescription(
        key="battery_cell_min_voltage",
        translation_key="battery_cell_min_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.battery.get("CellMinVoltage")),
    ),
    MiellecInverterSensorDescription(
        key="battery_total_charge",
        translation_key="battery_total_charge",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.battery.get("totalCharge")),
    ),
    MiellecInverterSensorDescription(
        key="battery_total_discharge",
        translation_key="battery_total_discharge",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.battery.get("totalDischarge")),
    ),
    MiellecInverterSensorDescription(
        key="daily_battery_charge",
        translation_key="daily_battery_charge",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.additional.get("DailyBatteryCharge")),
    ),
    MiellecInverterSensorDescription(
        key="daily_battery_discharge",
        translation_key="daily_battery_discharge",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.additional.get("DailyBatteryDischarge")),
    ),
    # --- Load & Inverter ---
    MiellecInverterSensorDescription(
        key="load_power",
        translation_key="load_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(
            inv.second_level.get("LoadActivePower")
            if inv.second_level.get("LoadActivePower") is not None
            else inv.load.get("ActivePower")
        ),
    ),
    MiellecInverterSensorDescription(
        key="inverter_power",
        translation_key="inverter_power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.second_level.get("InvActivePower")),
    ),
    MiellecInverterSensorDescription(
        key="daily_load_energy",
        translation_key="daily_load_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        value_fn=lambda inv: _to_float(inv.additional.get("DailyLoadPower")),
    ),
    MiellecInverterSensorDescription(
        key="system_work_status",
        translation_key="system_work_status",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda inv: _format_work_status(inv.second_level.get("SystemWorkStatus")),
    ),
    MiellecInverterSensorDescription(
        key="radiator_temperature",
        translation_key="radiator_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda inv: _to_float(inv.info.get("RadiatorTemperature")),
    ),
    MiellecInverterSensorDescription(
        key="battery_radiator_temperature",
        translation_key="battery_radiator_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.info.get("BatteryRadiatorTemperature")),
    ),
    MiellecInverterSensorDescription(
        key="ambient_temperature",
        translation_key="ambient_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda inv: _to_float(inv.info.get("AmbientTemperature")),
    ),
    # --- Energy Flows ---
    MiellecInverterSensorDescription(
        key="flow_pv_to_load",
        translation_key="flow_pv_to_load",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.flow.get("PvToLoadPower")),
    ),
    MiellecInverterSensorDescription(
        key="flow_pv_to_battery",
        translation_key="flow_pv_to_battery",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.flow.get("PvToBatPower")),
    ),
    MiellecInverterSensorDescription(
        key="flow_pv_to_grid",
        translation_key="flow_pv_to_grid",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.flow.get("PvToGridPower")),
    ),
    MiellecInverterSensorDescription(
        key="flow_battery_to_load",
        translation_key="flow_battery_to_load",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.flow.get("LoadFromBatPower")),
    ),
    MiellecInverterSensorDescription(
        key="flow_grid_to_load",
        translation_key="flow_grid_to_load",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        value_fn=lambda inv: _to_float(inv.flow.get("LoadFromGridPower")),
    ),
)

LOGGER_SENSORS: tuple[MiellecLoggerSensorDescription, ...] = (
    MiellecLoggerSensorDescription(
        key="wifi_rssi",
        translation_key="wifi_rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda logger: logger.rssi,
    ),
    MiellecLoggerSensorDescription(
        key="uptime",
        translation_key="uptime",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda logger: logger.uptime,
    ),
    MiellecLoggerSensorDescription(
        key="last_seen_seconds_ago",
        translation_key="last_seen_seconds_ago",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda logger: logger.last_seen_seconds_ago,
    ),
    MiellecLoggerSensorDescription(
        key="ems_active_choice",
        translation_key="ems_active_choice",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda logger: logger.active_choice,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MiellecConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Miellec Cloud sensor entities."""
    coordinator = entry.runtime_data
    device_registry = dr.async_get(hass)
    logger_device_ids: dict[str, str] = {}
    entities: list[SensorEntity] = []

    for logger in coordinator.data.loggers.values():
        logger_device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, f"logger_{logger.logger_id}")},
            manufacturer="Miellec",
            model="Miellec EMS C1",
            name=f"Miellec EMS ({logger.short_id})",
            sw_version=logger.firmware_version,
        )
        logger_device_ids[logger.logger_id] = logger_device.id
        for description in LOGGER_SENSORS:
            entities.append(MiellecLoggerSensor(coordinator, logger.logger_id, description))

    for inv in coordinator.data.inverters.values():
        via_device_id = logger_device_ids.get(inv.logger_id)
        for description in INVERTER_SENSORS:
            entities.append(
                MiellecInverterSensor(
                    coordinator, inv.serial, description, via_device_id=via_device_id
                )
            )

    async_add_entities(entities)


class MiellecLoggerSensor(CoordinatorEntity[MiellecDataUpdateCoordinator], SensorEntity):
    """Representation of a Miellec EMS logger diagnostic sensor."""

    _attr_has_entity_name = True
    entity_description: MiellecLoggerSensorDescription

    def __init__(
        self,
        coordinator: MiellecDataUpdateCoordinator,
        logger_id: str,
        description: MiellecLoggerSensorDescription,
    ) -> None:
        """Initialize the logger sensor."""
        super().__init__(coordinator)
        self._logger_id = logger_id
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_logger_{logger_id}_{description.key}"

    @property
    def _logger_data(self) -> MiellecLoggerData | None:
        return self.coordinator.data.loggers.get(self._logger_id)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device metadata for the EMS logger."""
        logger = self._logger_data
        short_id = logger.short_id if logger else self._logger_id
        return DeviceInfo(
            identifiers={(DOMAIN, f"logger_{self._logger_id}")},
            manufacturer="Miellec",
            model="Miellec EMS C1",
            name=f"Miellec EMS ({short_id})",
            sw_version=logger.firmware_version if logger else None,
        )

    @property
    def available(self) -> bool:
        """Return True if coordinator has fresh data for this logger."""
        return super().available and self._logger_data is not None

    @property
    def native_value(self) -> Any:
        """Return sensor state value."""
        logger = self._logger_data
        if logger is None:
            return None
        return self.entity_description.value_fn(logger)


class MiellecInverterSensor(CoordinatorEntity[MiellecDataUpdateCoordinator], SensorEntity):
    """Representation of a Miellec Cloud inverter sensor."""

    _attr_has_entity_name = True
    entity_description: MiellecInverterSensorDescription

    def __init__(
        self,
        coordinator: MiellecDataUpdateCoordinator,
        inverter_serial: str,
        description: MiellecInverterSensorDescription,
        via_device_id: str | None = None,
    ) -> None:
        """Initialize the inverter sensor."""
        super().__init__(coordinator)
        self._inverter_serial = inverter_serial
        self._via_device_id = via_device_id
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_inverter_{inverter_serial}_{description.key}"

    @property
    def _inverter_data(self) -> MiellecInverterData | None:
        return self.coordinator.data.inverters.get(self._inverter_serial)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device metadata for the inverter."""
        inv = self._inverter_data
        short_sn = inv.short_serial if inv else self._inverter_serial[-6:]
        brand = inv.brand_label if inv else "Inverter"
        model = inv.kind if inv and inv.kind else "Hybrid Inverter"
        info = DeviceInfo(
            identifiers={(DOMAIN, f"inverter_{self._inverter_serial}")},
            manufacturer=f"Miellec / {brand}",
            model=model,
            name=f"Miellec Inverter ({short_sn})",
            serial_number=self._inverter_serial,
        )
        if self._via_device_id:
            info["via_device_id"] = self._via_device_id
        return info

    @property
    def available(self) -> bool:
        """Return True if coordinator has fresh data for this inverter."""
        return super().available and self._inverter_data is not None

    @property
    def native_value(self) -> Any:
        """Return sensor state value."""
        inv = self._inverter_data
        if inv is None:
            return None
        return self.entity_description.value_fn(inv)

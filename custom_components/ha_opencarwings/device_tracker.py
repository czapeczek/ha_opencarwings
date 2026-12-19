from __future__ import annotations

from typing import Any

from homeassistant.components.device_tracker import SourceType

try:
    from homeassistant.components.device_tracker.config_entry import TrackerEntity
except Exception:  # pragma: no cover - tests running without hass stubs
    class TrackerEntity:  # type: ignore
        """Fallback base class used when TrackerEntity cannot be imported in tests."""
        pass

from . import DOMAIN
from .sensor import OpenCarwingsCarEntity, _format_dt
from .util import CarData



async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    coordinator = data.get("coordinator")

    # If we have a coordinator, prefer its data; ensure it's primed before use
    cars = data.get("cars", [])
    if coordinator:
        if getattr(coordinator, "data", None) is None and hasattr(coordinator, "async_request_refresh"):
            try:
                await coordinator.async_request_refresh()
            except Exception:  # pragma: no cover - network
                pass
        cars = getattr(coordinator, "data", None) or cars

    # Only create trackers for cars with a VIN
    entities = [CarTracker(entry.entry_id, car, coordinator) for car in cars if car.vin]
    # Tests call entity methods directly; set hass on the entities for testability
    for ent in entities:
        ent.hass = hass
    async_add_entities(entities)

class CarTracker(OpenCarwingsCarEntity, TrackerEntity):
    """GPS tracker; reads the car from the coordinator so it follows every refresh."""

    def __init__(self, entry_id: str, car: CarData, coordinator=None) -> None:
        super().__init__(coordinator, entry_id, car.vin, car)

    @property
    def name(self) -> str:
        # Prefer the car nickname, then model name, then a fallback that includes the VIN
        car_instance = self._car.get_latest_car()
        if car_instance is not None:
            return f"{car_instance.nickname or f'Car {self._vin}'} Tracker"
        return f"{self._vin} Tracker"

    @property
    def unique_id(self) -> str:
        return f"ha_opencarwings_tracker_{self._vin}"

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    def _get_lat_lon(self):
        # Look for various forms of last location in the car data.
        car_instance = self._car.get_latest_car()

        if car_instance is not None and car_instance.location is not None:
            lat = car_instance.location.lat
            lon = car_instance.location.lon
            if lat is not None and lon is not None:
                # Accept commas as decimal separators ("53,0")
                try:
                    lat_f = float(str(lat).replace(",", "."))
                    lon_f = float(str(lon).replace(",", "."))
                    return lat_f, lon_f
                except Exception:
                    return None, None

        return None, None

    @property
    def latitude(self) -> float | None:
        return self._get_lat_lon()[0]

    @property
    def longitude(self) -> float | None:
        return self._get_lat_lon()[1]

    @property
    def available(self) -> bool:
        lat, lon = self._get_lat_lon()
        return lat is not None and lon is not None

    @property
    def location_name(self) -> str | None:
        # TODO reverse geolocate address
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        # Raw location payload (lat, lon, home) plus the time of the last fix,
        # so a stale position is visible in Home Assistant.
        latest_car = self._car.get_latest_car()
        location = getattr(latest_car, "location", None)
        if location is None:
            return {}
        attrs = dict(location.to_dict())
        last_updated = _format_dt(getattr(location, "last_updated", None))
        if last_updated:
            attrs["last_updated"] = last_updated
        return attrs

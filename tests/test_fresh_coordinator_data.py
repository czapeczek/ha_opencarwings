"""Entities must read the car from the coordinator, not from a setup-time snapshot."""
import pytest

from custom_components.ha_opencarwings import button as button_mod
from custom_components.ha_opencarwings import device_tracker as tracker_mod
from custom_components.ha_opencarwings import switch as switch_mod
from tests.helpers import make_car


class Coordinator:
    def __init__(self, data):
        self.data = data


def _hass(coord, cars):
    return type("H", (), {"data": {"ha_opencarwings": {"e1": {"cars": cars, "coordinator": coord, "client": object()}}}})()


async def _setup(mod, coord, cars):
    added = []
    entry = type("E", (), {"entry_id": "e1"})()
    await mod.async_setup_entry(_hass(coord, cars), entry, added.extend)
    return added


@pytest.mark.asyncio
async def test_tracker_follows_coordinator_updates():
    coord = Coordinator([make_car("VIN1", location={"lat": "50.0", "lon": "20.0"})])
    tracker = (await _setup(tracker_mod, coord, coord.data))[0]
    assert tracker.latitude == 50.0

    coord.data = [make_car("VIN1", location={"lat": "51.5", "lon": "21.0"})]
    assert (tracker.latitude, tracker.longitude) == (51.5, 21.0)


@pytest.mark.asyncio
async def test_tracker_attributes_include_last_updated():
    car = make_car("VIN1", location={"lat": "50.0", "lon": "20.0", "last_updated": "2026-01-04T12:00:00Z"})
    tracker = (await _setup(tracker_mod, Coordinator([car]), [car]))[0]
    assert tracker.extra_state_attributes["last_updated"] == "2026-01-04T12:00:00Z"


@pytest.mark.asyncio
async def test_switch_and_buttons_see_new_car_data():
    coord = Coordinator([make_car("VIN1", nickname="Old")])
    switch = (await _setup(switch_mod, coord, coord.data))[0]
    buttons = await _setup(button_mod, coord, coord.data)
    assert "Old" in switch.name

    coord.data = [make_car("VIN1", nickname="New", supported_commands=[1])]
    assert "New" in switch.name
    refresh = next(b for b in buttons if b.unique_id == "ha_opencarwings_car_refresh_VIN1")
    assert refresh._car.get_latest_car().nickname == "New"
    assert refresh.is_available is True

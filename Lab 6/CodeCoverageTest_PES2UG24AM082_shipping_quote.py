import pytest

from shipping_quote import monitor_container_pressures, process_shipments


def test_invalid_shipment_list():
    with pytest.raises(ValueError):
        process_shipments("not-a-list", 10)


def test_negative_handling_fee():
    with pytest.raises(ValueError):
        process_shipments([], -0.01)


def test_unapproved_manifest_is_skipped():
    shipments = [
        {
            "manifest_approved": False,
            "mode": "air",
            "packages": [{"weight_kg": 8, "is_hazmat": False}],
        }
    ]
    result = process_shipments(shipments, 15)
    assert result == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_air_heavy_express_and_ground_standard():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "air",
            "is_fragile": False,
            "express_priority": True,
            "packages": [{"weight_kg": 40, "is_hazmat": False}],
        },
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": False,
            "express_priority": False,
            "packages": [
                {"weight_kg": 10, "is_hazmat": False},
                {"weight_kg": 30, "is_hazmat": False},
            ],
        },
    ]
    # Air: (20 + 40 * 18) * 1.25 = 925. Ground: 5 + 10*4 + 30*4 = 165.
    result = process_shipments(shipments, 5.0)
    # handling fee is applied per approved shipment, so recompute explicitly
    air = (5 + 40 * (12 * 1.5)) * 1.25
    ground = 5 + (10 * 4) + (30 * 4)
    assert result["total_quote"] == round(air + ground, 2)
    assert result["status"] == "CLEARED"


def test_unknown_mode_zero_weight_and_hazmat():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "sea",
            "packages": [{"weight_kg": 12, "is_hazmat": False}],
        },
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": False,
            "express_priority": False,
            "packages": [
                {"weight_kg": 0, "is_hazmat": False},
                {"weight_kg": -3, "is_hazmat": False},
                {"weight_kg": 6, "is_hazmat": True},
            ],
        },
    ]
    # Sea + two bad weights + hazmat = 4 rejections, so the quote is flagged.
    # Ground cost is the 8 handling fee plus the 50 hazmat surcharge.
    result = process_shipments(shipments, 8)
    assert result["total_quote"] == 58.0
    assert result["status"] == "FLAGGED_REVIEW"


def test_fragile_hazmat_clears_the_quote():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "air",
            "is_fragile": True,
            "express_priority": True,
            "packages": [
                {"weight_kg": 9, "is_hazmat": True},
                {"weight_kg": 80, "is_hazmat": False},
            ],
        }
    ]
    result = process_shipments(shipments, 25)
    assert result == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_flagged_when_too_many_parcels_are_rejected():
    shipments = [
        {"manifest_approved": True, "mode": "rail", "packages": []},
        {"manifest_approved": True, "mode": "ocean", "packages": []},
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": False,
            "express_priority": False,
            "packages": [
                {"weight_kg": 0},
                {"weight_kg": -1},
                {"weight_kg": 2, "is_hazmat": False},
            ],
        },
    ]
    result = process_shipments(shipments, 8)
    assert result["status"] == "FLAGGED_REVIEW"
    assert result["total_quote"] == 16.0


def test_missing_keys_use_defaults():
    shipments = [{"manifest_approved": True}]
    result = process_shipments(shipments, 0)
    assert result == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_pressure_logs_cover_each_outcome():
    assert monitor_container_pressures([]) == "NO_DATA"
    assert monitor_container_pressures(None) == "NO_DATA"
    assert monitor_container_pressures([[14.0, 15.5], [18.0, 16.2]]) == "STABLE"
    assert monitor_container_pressures([[15.0, 13.2, 14.5]]) == "STABLE"
    assert monitor_container_pressures([[15.0], [13.5, 12.0, 11.0]]) == "LEAK_DETECTED"

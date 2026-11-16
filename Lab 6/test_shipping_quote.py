import pytest

from shipping_quote import monitor_container_pressures, process_shipments


def test_single_ground_shipment():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": False,
            "express_priority": False,
            "packages": [{"weight_kg": 10, "is_hazmat": False}],
        }
    ]
    result = process_shipments(shipments, 20.0)
    assert result["total_quote"] == 60.0
    assert result["status"] == "CLEARED"


def test_invalid_inputs_raise():
    with pytest.raises(ValueError):
        process_shipments("bad", 1)
    with pytest.raises(ValueError):
        process_shipments([], -1)


def test_branch_outcomes_for_quote_and_pressure():
    cleared = process_shipments(
        [
            {
                "manifest_approved": True,
                "mode": "air",
                "is_fragile": False,
                "express_priority": True,
                "packages": [{"weight_kg": 40, "is_hazmat": False}, {"weight_kg": 10, "is_hazmat": True}],
            }
        ],
        0,
    )
    assert cleared["status"] == "CLEARED"

    flagged = process_shipments(
        [
            {"manifest_approved": True, "mode": "sea"},
            {"manifest_approved": True, "mode": "rail"},
            {"manifest_approved": True, "mode": "drone"},
            {"manifest_approved": True, "mode": "ground", "packages": [{"weight_kg": 0}]},
        ],
        4,
    )
    assert flagged["status"] == "FLAGGED_REVIEW"

    empty = process_shipments([{"manifest_approved": False}], 9)
    assert empty["status"] == "NO_CARGO"

    fragile = process_shipments(
        [
            {
                "manifest_approved": True,
                "mode": "ground",
                "is_fragile": True,
                "packages": [{"weight_kg": 2, "is_hazmat": True}, {"weight_kg": 50}],
            }
        ],
        10,
    )
    assert fragile["status"] == "NO_CARGO"

    assert monitor_container_pressures([]) == "NO_DATA"
    assert monitor_container_pressures([[14.0, 13.0, 15.0]]) == "STABLE"
    assert monitor_container_pressures([[12.0, 11.0]]) == "LEAK_DETECTED"

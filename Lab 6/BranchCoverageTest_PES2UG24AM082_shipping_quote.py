import pytest

from shipping_quote import monitor_container_pressures, process_shipments


def test_rejects_a_non_list_even_with_a_valid_fee():
    with pytest.raises(ValueError):
        process_shipments({"mode": "air"}, 0)


def test_rejects_a_negative_fee_even_with_a_valid_list():
    with pytest.raises(ValueError):
        process_shipments([], -5)


def test_zero_fee_and_empty_cargo_is_not_an_error():
    assert process_shipments([], 0) == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_skipped_when_manifest_flag_is_missing_or_false():
    shipments = [
        {"mode": "air", "packages": [{"weight_kg": 4, "is_hazmat": False}]},
        {"manifest_approved": False, "mode": "ground", "packages": [{"weight_kg": 4}]},
    ]
    assert process_shipments(shipments, 12) == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_air_branch_above_and_at_the_weight_boundary():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "air",
            "is_fragile": False,
            "express_priority": False,
            "packages": [
                {"weight_kg": 31, "is_hazmat": False},
                {"weight_kg": 30, "is_hazmat": False},
            ],
        }
    ]
    # 0 + 31 * 18 + 30 * 12 = 918
    result = process_shipments(shipments, 0)
    assert result == {"total_quote": 918.0, "status": "CLEARED"}


def test_ground_express_and_plain_packages():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": False,
            "express_priority": True,
            "packages": [{"weight_kg": 10, "is_hazmat": False}],
        }
    ]
    # (20 + 40) * 1.25 = 75
    result = process_shipments(shipments, 20)
    assert result == {"total_quote": 75.0, "status": "CLEARED"}


def test_ground_without_express_matches_the_starter_case():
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


def test_default_mode_is_ground_when_the_key_is_absent():
    shipments = [
        {
            "manifest_approved": True,
            "express_priority": False,
            "packages": [{"weight_kg": 5, "is_hazmat": False}],
        }
    ]
    result = process_shipments(shipments, 0)
    assert result == {"total_quote": 20.0, "status": "CLEARED"}


def test_unknown_mode_does_not_add_a_quote():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "sea",
            "express_priority": True,
            "packages": [{"weight_kg": 10, "is_hazmat": False}],
        }
    ]
    assert process_shipments(shipments, 50) == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_non_positive_weight_is_rejected_and_remaining_cargo_is_priced():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": False,
            "express_priority": False,
            "packages": [
                {},
                {"weight_kg": -2, "is_hazmat": True},
                {"weight_kg": 4, "is_hazmat": False},
            ],
        }
    ]
    # fee 3 + 4 * 4 = 19; two parcels rejected
    result = process_shipments(shipments, 3)
    assert result == {"total_quote": 19.0, "status": "CLEARED"}


def test_hazmat_on_a_normal_parcel_adds_the_surcharge():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "air",
            "is_fragile": False,
            "express_priority": False,
            "packages": [{"weight_kg": 7, "is_hazmat": True}],
        }
    ]
    result = process_shipments(shipments, 10)
    assert result == {"total_quote": 60.0, "status": "CLEARED"}


def test_fragile_hazmat_stops_the_package_loop():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "ground",
            "is_fragile": True,
            "express_priority": False,
            "packages": [
                {"weight_kg": 3, "is_hazmat": True},
                {"weight_kg": 100, "is_hazmat": False},
            ],
        }
    ]
    assert process_shipments(shipments, 40) == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_fragile_hazmat_express_still_contributes_nothing():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "air",
            "is_fragile": True,
            "express_priority": True,
            "packages": [{"weight_kg": 3, "is_hazmat": True}],
        }
    ]
    assert process_shipments(shipments, 40) == {"total_quote": 0.0, "status": "NO_CARGO"}


def test_empty_package_list_still_charges_the_handling_fee():
    shipments = [
        {
            "manifest_approved": True,
            "mode": "air",
            "is_fragile": False,
            "express_priority": False,
            "packages": [],
        }
    ]
    result = process_shipments(shipments, 12.5)
    assert result == {"total_quote": 12.5, "status": "CLEARED"}


def test_more_than_three_rejections_flags_the_quote():
    shipments = [
        {"manifest_approved": True, "mode": "rail"},
        {"manifest_approved": True, "mode": "sea"},
        {"manifest_approved": True, "mode": "drone"},
        {
            "manifest_approved": True,
            "mode": "ground",
            "packages": [{"weight_kg": 0}, {"weight_kg": 5, "is_hazmat": False}],
        },
    ]
    result = process_shipments(shipments, 2)
    assert result["status"] == "FLAGGED_REVIEW"
    assert result["total_quote"] == 22.0


def test_exactly_three_rejections_stays_cleared():
    shipments = [
        {"manifest_approved": True, "mode": "rail"},
        {"manifest_approved": True, "mode": "sea"},
        {
            "manifest_approved": True,
            "mode": "ground",
            "express_priority": False,
            "packages": [
                {"weight_kg": 0},
                {"weight_kg": 5, "is_hazmat": False},
            ],
        },
    ]
    result = process_shipments(shipments, 2)
    assert result == {"total_quote": 22.0, "status": "CLEARED"}


def test_no_pressure_data():
    assert monitor_container_pressures([]) == "NO_DATA"
    assert monitor_container_pressures(None) == "NO_DATA"


def test_stable_when_every_reading_stays_at_or_above_threshold():
    assert monitor_container_pressures([[14.0, 14.0], [20.0]]) == "STABLE"


def test_a_single_dip_resets_and_stays_stable():
    logs = [[16.0, 13.9, 15.0, 13.5, 18.0]]
    assert monitor_container_pressures(logs) == "STABLE"


def test_two_consecutive_lows_report_a_leak():
    assert monitor_container_pressures([[13.9, 13.9]]) == "LEAK_DETECTED"


def test_leak_is_reported_from_a_later_container():
    logs = [[15.0, 15.2, 14.1], [13.0, 10.5]]
    assert monitor_container_pressures(logs) == "LEAK_DETECTED"


def test_streak_does_not_carry_between_containers():
    logs = [[13.0], [13.5, 16.0]]
    assert monitor_container_pressures(logs) == "STABLE"

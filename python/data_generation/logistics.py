import random

from datetime import timedelta

from config import RANDOM_SEED

rng = random.Random(RANDOM_SEED + 7)


# Logistics assumptions
# All probabilities and durations are synthetic.

LOGISTICS_PROFILES = {

    "LOCAL": {
        "transport_delay_probability": 0.08,
        "max_transport_delay_days": 2
    },

    "EXPRESS_COURIER": {
        "transport_delay_probability": 0.10,
        "max_transport_delay_days": 4
    },

    "AIR_FREIGHT": {
        "transport_delay_probability": 0.15,
        "max_transport_delay_days": 5
    },

    "SEA_FREIGHT": {
        "transport_delay_probability": 0.25,
        "max_transport_delay_days": 10
    }
}


CUSTOMS_PROFILE = {
    "delay_probability": 0.35,
    "minimum_delay_days": 2,
    "maximum_delay_days": 14
}

# 1. Determine planned logistics stages

def calculate_planned_stages(
    country_code,
    standard_lead_time,
    purchase_reason
):

    # Orders are placed at the end of the day.
    # The minimum planned lead time is one day.

    lead_time = max(
        1, int(standard_lead_time)
    )

    if country_code == "KE":

        return {
            "shipping_method": "LOCAL",
            "preparation_days": lead_time - 1,
            "freight_days": 0,
            "customs_days": 0,
            "domestic_transport_days": 1
        }

    if country_code != "CN":

        raise ValueError(
            f"Unsupported country: {country_code}"
        )

    assert lead_time >= 4

    # Urgent orders are more likely to use
    # express courier or air freight.

    if purchase_reason == "BUY_TO_ORDER":

        shipping_method = rng.choices(
            [
                "EXPRESS_COURIER",
                "AIR_FREIGHT",
                "SEA_FREIGHT"
            ],
            weights=[65, 30, 5],
            k=1
        )[0]

    else:

        shipping_method = rng.choices(
            [
                "EXPRESS_COURIER",
                "AIR_FREIGHT",
                "SEA_FREIGHT"
            ],
            weights=[25, 35, 40],
            k=1
        )[0]

    # Allocate the existing standard lead time
    # across the logistics stages.

    if shipping_method == "EXPRESS_COURIER":

        freight_share = 0.20

    elif shipping_method == "AIR_FREIGHT":

        freight_share = 0.30

    else:

        freight_share = 0.65

    freight_days = max(
        1, round(lead_time * freight_share)
    )

    customs_days = max(
        1, round(lead_time * 0.15)
    )

    domestic_days = 1

    preparation_days = (
        lead_time
        - freight_days
        - customs_days
        - domestic_days
    )

    assert preparation_days >= 0

    return {
        "shipping_method": shipping_method,
        "preparation_days": preparation_days,
        "freight_days": freight_days,
        "customs_days": customs_days,
        "domestic_transport_days": domestic_days
    }

# 2. Generate actual logistics milestones

def simulate_logistics(
    purchase_order_id,
    supplier_id,
    country_code,
    order_date,
    standard_lead_time,
    purchase_reason,
    supplier_profile
):

    planned = calculate_planned_stages(
        country_code,
        standard_lead_time,
        purchase_reason
    )

    shipping_method = planned["shipping_method"]

    logistics_profile = LOGISTICS_PROFILES[
        shipping_method
    ]

    # A. Calculate planned dates

    expected_dispatch = (
        order_date
        + timedelta(
            days=planned["preparation_days"]
        )
    )

    expected_arrival = (
        expected_dispatch
        + timedelta(
            days=planned["freight_days"]
        )
    )

    expected_clearance = (
        expected_arrival
        + timedelta(
            days=planned["customs_days"]
        )
    )

    expected_receipt = (
        expected_clearance
        + timedelta(
            days=planned[
                "domestic_transport_days"
            ]
        )
    )


    # B. Simulate supplier dispatch

    dispatch_draw = rng.random()

    early_probability = float(
        supplier_profile[
            "early_dispatch_probability"
        ]
    )

    on_time_probability = float(
        supplier_profile[
            "on_time_dispatch_probability"
        ]
    )

    dispatch_variance = 0

    if dispatch_draw < early_probability:

        maximum_early_days = min(
            int(
                supplier_profile[
                    "max_early_dispatch_days"
                ]
            ),
            planned["preparation_days"]
        )

        if maximum_early_days > 0:

            dispatch_variance = -rng.randint(
                1, maximum_early_days
            )

    elif dispatch_draw >= on_time_probability:

        dispatch_variance = rng.randint(
            1,
            int(
                supplier_profile[
                    "max_dispatch_delay_days"
                ]
            )
        )

    actual_dispatch = (
        expected_dispatch
        + timedelta(days=dispatch_variance)
    )


    # C. Simulate transportation delays

    transport_delay = 0

    if rng.random() < logistics_profile[
        "transport_delay_probability"
    ]:

        transport_delay = rng.randint(
            1,
            logistics_profile[
                "max_transport_delay_days"
            ]
        )


    # D. Simulate customs clearance

    customs_delay = 0

    customs_delay_reason = None

    if country_code == "CN":

        actual_arrival = (
            actual_dispatch
            + timedelta(
                days=planned["freight_days"]
                + transport_delay
            )
        )

        if rng.random() < CUSTOMS_PROFILE[
            "delay_probability"
        ]:

            customs_delay = rng.randint(
                CUSTOMS_PROFILE[
                    "minimum_delay_days"
                ],
                CUSTOMS_PROFILE[
                    "maximum_delay_days"
                ]
            )

            customs_delay_reason = rng.choices(
                [
                    "CLEARANCE_BACKLOG",
                    "ADDITIONAL_INSPECTION",
                    "SYSTEM_PROCESSING_DELAY"
                ],
                weights=[50, 30, 20],
                k=1
            )[0]

        actual_clearance = (
            actual_arrival
            + timedelta(
                days=planned["customs_days"]
                + customs_delay
            )
        )

        actual_receipt = (
            actual_clearance
            + timedelta(
                days=planned[
                    "domestic_transport_days"
                ]
            )
        )

    else:

        # Local suppliers do not require customs.

        actual_arrival = None

        actual_clearance = None

        actual_receipt = (
            actual_dispatch
            + timedelta(
                days=planned[
                    "domestic_transport_days"
                ]
                + transport_delay
            )
        )


    # E. Calculate delivery performance

    actual_lead_time = (
        actual_receipt - order_date
    ).days

    planned_lead_time = (
        expected_receipt - order_date
    ).days

    delivery_variance = (
        actual_receipt - expected_receipt
    ).days

    delay_causes = []

    if dispatch_variance > 0:
        delay_causes.append("SUPPLIER")

    if transport_delay > 0:
        delay_causes.append("TRANSPORT")

    if customs_delay > 0:
        delay_causes.append("CUSTOMS")


    # F. Create logistics record

    logistics_record = {

        "purchase_order_id": purchase_order_id,

        "supplier_id": supplier_id,

        "country_code": country_code,

        "shipping_method": shipping_method,

        "order_date": order_date,

        "expected_dispatch_date": expected_dispatch,

        "actual_dispatch_date": actual_dispatch,

        "expected_arrival_date": (
            expected_arrival
            if country_code == "CN"
            else None
        ),

        "actual_arrival_date": actual_arrival,

        "expected_customs_clearance_date": (
            expected_clearance
            if country_code == "CN"
            else None
        ),

        "actual_customs_clearance_date": (
            actual_clearance
        ),

        "expected_receipt_date": expected_receipt,

        "actual_receipt_date": actual_receipt,

        "planned_lead_time_days": planned_lead_time,

        "actual_lead_time_days": actual_lead_time,

        "dispatch_variance_days": dispatch_variance,

        "supplier_delay_days": max(
            0, dispatch_variance
        ),

        "transport_delay_days": transport_delay,

        "customs_delay_days": customs_delay,

        "customs_delay_reason": customs_delay_reason,

        "delivery_variance_days": delivery_variance,

        "delay_causes": (
            "|".join(delay_causes)
            if delay_causes
            else None
        ),

        "on_time_dispatch": (
            actual_dispatch <= expected_dispatch
        ),

        "on_time_delivery": (
            actual_receipt <= expected_receipt
        )
    }


    # G. Validate logistics milestones

    assert actual_dispatch >= order_date

    assert actual_receipt >= actual_dispatch

    if country_code == "CN":

        assert (
            actual_dispatch
            <= actual_arrival
            <= actual_clearance
            <= actual_receipt
        )

    else:

        assert customs_delay == 0

    assert delivery_variance == (
        dispatch_variance
        + transport_delay
        + customs_delay
    )

    return logistics_record

if __name__ == "__main__":

    from datetime import date
    from collections import Counter

    supplier_profile = {
        "on_time_dispatch_probability": 0.98,
        "early_dispatch_probability": 0.35,
        "max_dispatch_delay_days": 3,
        "max_early_dispatch_days": 5
    }

    # Test international shipments

    international_results = []

    for i in range(1000):

        result = simulate_logistics(
            purchase_order_id=f"TEST-PO-CN-{i}",
            supplier_id="TEST-SUPPLIER-CN",
            country_code="CN",
            order_date=date(2023, 1, 1),
            standard_lead_time=35,
            purchase_reason="REPLENISHMENT",
            supplier_profile=supplier_profile
        )

        international_results.append(result)

    assert all(
        row["planned_lead_time_days"] == 35
        for row in international_results
    )

    early_dispatches = sum(
        row["dispatch_variance_days"] < 0
        for row in international_results
    )

    customs_delays = sum(
        row["customs_delay_days"] > 0
        for row in international_results
    )

    reliable_supplier_late_delivery = sum(
        row["on_time_dispatch"]
        and not row["on_time_delivery"]
        and row["customs_delay_days"] > 0
        for row in international_results
    )

    assert early_dispatches > 0
    assert customs_delays > 0

    assert reliable_supplier_late_delivery > 0

    print("International logistics tests passed.")

    print("\nInternational shipment test results:")

    print("Simulated shipments: 1000")

    print(
        f"Early supplier dispatches: "
        f"{early_dispatches}"
    )

    print(
        f"Shipments with customs delays: "
        f"{customs_delays}"
    )

    print(
        "On-time dispatch but late receipt "
        "with customs delays:",
        reliable_supplier_late_delivery
    )

    print("\nShipping methods:")

    print(Counter(
        row["shipping_method"]
        for row in international_results
    ))

    # Test local shipments

    for i in range(100):

        local_result = simulate_logistics(
            purchase_order_id=f"TEST-PO-KE-{i}",
            supplier_id="TEST-SUPPLIER-KE",
            country_code="KE",
            order_date=date(2023, 1, 1),
            standard_lead_time=i % 3,
            purchase_reason="REPLENISHMENT",
            supplier_profile=supplier_profile
        )

        assert local_result["customs_delay_days"] == 0

        assert local_result[
            "actual_customs_clearance_date"
        ] is None

        assert local_result[
            "actual_lead_time_days"
        ] >= 1

    print("\nLocal logistics tests passed.")

    print("\nAll logistics validation checks passed.")

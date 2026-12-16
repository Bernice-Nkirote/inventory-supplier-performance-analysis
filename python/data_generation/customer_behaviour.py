import random

from datetime import timedelta

from config import RANDOM_SEED


rng = random.Random(RANDOM_SEED + 8)


# 1. Customer urgency distributions

CUSTOMER_URGENCY = {

    "MECHANIC": [35, 45, 15, 5],

    "GARAGE": [20, 35, 35, 10],

    "INDIVIDUAL": [30, 40, 25, 5],

    "RETAILER": [5, 15, 40, 40]
}


URGENCY_LEVELS = [
    "CRITICAL",
    "HIGH",
    "NORMAL",
    "PLANNED"
]


WAITING_PERIODS = {

    "CRITICAL": (0, 0),

    "HIGH": (1, 2),

    "NORMAL": (3, 7),

    "PLANNED": (8, 21),

    "SPECIAL_ORDER": (22, 60)
}


# 2. Generate customer purchasing behaviour

def generate_customer_behaviour(
    customer_type,
    product_name,
    category_name,
    request_date
):

    if customer_type not in CUSTOMER_URGENCY:

        raise ValueError(
            f"Unknown customer type: {customer_type}"
        )

    urgency = rng.choices(
        URGENCY_LEVELS,
        weights=CUSTOMER_URGENCY[customer_type],
        k=1
    )[0]

    # Specialist products may require importing.

    if category_name == "Heavy Equipment Parts":

        if rng.random() < 0.45:

            urgency = "SPECIAL_ORDER"

    # Common products are readily available
    # from alternative shops.

    elif product_name.startswith(
        ("Hex bolt", "Washer")
    ):

        if rng.random() < 0.65:

            urgency = rng.choice(
                ["CRITICAL", "HIGH"]
            )

    minimum_wait, maximum_wait = (
        WAITING_PERIODS[urgency]
    )

    maximum_wait_days = rng.randint(
        minimum_wait,
        maximum_wait
    )

    cancellation_date = (
        request_date
        + timedelta(days=maximum_wait_days)
    )

    willing_to_wait = maximum_wait_days > 0

    # Some customers accept partial fulfilment.

    partial_acceptance_probability = {

        "MECHANIC": 0.65,

        "GARAGE": 0.80,

        "INDIVIDUAL": 0.45,

        "RETAILER": 0.90
    }

    accepts_partial_fulfilment = (
        rng.random()
        < partial_acceptance_probability[
            customer_type
        ]
    )

    # Specialist equipment repairs may require
    # the entire requested quantity.

    if category_name == "Heavy Equipment Parts":

        accepts_partial_fulfilment = (
            accepts_partial_fulfilment
            and rng.random() < 0.60
        )

    return {

        "urgency": urgency,

        "maximum_wait_days": maximum_wait_days,

        "cancellation_date": cancellation_date,

        "willing_to_wait": willing_to_wait,

        "accepts_partial_fulfilment": (
            accepts_partial_fulfilment
        )
    }


# 3. Determine whether a customer request
# has exceeded its acceptable waiting period

def has_customer_cancelled(
    current_date,
    cancellation_date,
    outstanding_quantity
):

    return (
        outstanding_quantity > 0
        and current_date > cancellation_date
    )

if __name__ == "__main__":

    from datetime import date
    from collections import Counter

    request_date = date(2023, 1, 10)

    test_products = [

        {
            "name": "Hex bolt M6x20",
            "category": "Fasteners and Bearings"
        },

        {
            "name": "Ignition switch",
            "category": "Motor Vehicle Electrical"
        },

        {
            "name": "Pressure sensor",
            "category": "Heavy Equipment Parts"
        }
    ]

    for product in test_products:

        results = []

        for customer_type in CUSTOMER_URGENCY:

            for i in range(250):

                behaviour = (
                    generate_customer_behaviour(
                        customer_type=customer_type,
                        product_name=product["name"],
                        category_name=product["category"],
                        request_date=request_date
                    )
                )

                results.append(behaviour)

                assert (
                    behaviour["maximum_wait_days"]
                    >= 0
                )

                assert (
                    behaviour["cancellation_date"]
                    >= request_date
                )

                assert behaviour[
                    "willing_to_wait"
                ] == (
                    behaviour["maximum_wait_days"] > 0
                )

        print(
            f"\nProduct: {product['name']}"
        )

        print("Urgency distribution:")

        print(Counter(
            row["urgency"]
            for row in results
        ))

        average_wait = sum(
            row["maximum_wait_days"]
            for row in results
        ) / len(results)

        print(
            f"Average waiting period: "
            f"{average_wait:.2f} days"
        )

    # Test customer cancellation

    assert has_customer_cancelled(
        current_date=date(2023, 1, 13),
        cancellation_date=date(2023, 1, 12),
        outstanding_quantity=5
    )

    assert not has_customer_cancelled(
        current_date=date(2023, 1, 12),
        cancellation_date=date(2023, 1, 12),
        outstanding_quantity=5
    )

    assert not has_customer_cancelled(
        current_date=date(2023, 1, 13),
        cancellation_date=date(2023, 1, 12),
        outstanding_quantity=0
    )

    print("\nCustomer cancellation tests passed.")

    print(
        "\nAll customer behaviour "
        "validation checks passed."
    )

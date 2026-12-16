import random
import pandas as pd

from config import (
    RAW_DATA_DIR,
    RANDOM_SEED
)

rng = random.Random(RANDOM_SEED + 6)


# 1. Load supplier master data

suppliers = pd.read_csv(
    RAW_DATA_DIR / "suppliers.csv"
)

suppliers = suppliers.sort_values(
    "id"
).reset_index(drop=True)


# 2. Define supplier performance ranges
# All values are synthetic simulation assumptions.

performance_ranges = {

    "HIGH": {
        "on_time": (0.93, 0.99),
        "availability": (0.94, 0.99),
        "incomplete": (0.01, 0.04),
        "defect": (0.001, 0.008),
        "price_variability": (0.01, 0.04)
    },

    "AVERAGE": {
        "on_time": (0.80, 0.92),
        "availability": (0.85, 0.95),
        "incomplete": (0.04, 0.10),
        "defect": (0.008, 0.025),
        "price_variability": (0.03, 0.08)
    },

    "LOW": {
        "on_time": (0.60, 0.79),
        "availability": (0.70, 0.85),
        "incomplete": (0.10, 0.20),
        "defect": (0.025, 0.060),
        "price_variability": (0.06, 0.15)
    }
}


# 3. Generate individual supplier profiles

# Establish a controlled supplier performance distribution

local_ids = suppliers.loc[
    suppliers["country_code"] == "KE",
    "id"
].tolist()

international_ids = suppliers.loc[
    suppliers["country_code"] == "CN",
    "id"
].tolist()

# Randomly assign suppliers to performance categories

rng.shuffle(local_ids)
rng.shuffle(international_ids)

supplier_tiers = {}

# Local supplier distribution:
# Approximately 33% high, 50% average and 17% low

local_high = round(len(local_ids) / 3)
local_low = round(len(local_ids) / 6)

for index, supplier_id in enumerate(local_ids):

    if index < local_high:

        tier = "HIGH"

    elif index < local_high + local_low:

        tier = "LOW"

    else:

        tier = "AVERAGE"

    supplier_tiers[supplier_id] = tier


# International supplier distribution:
# Approximately 67% high and 33% average

international_high = round(
    len(international_ids) * 2 / 3
)

for index, supplier_id in enumerate(
    international_ids
):

    if index < international_high:

        tier = "HIGH"

    else:

        tier = "AVERAGE"

    supplier_tiers[supplier_id] = tier


assert len(supplier_tiers) == len(suppliers)


profile_records = []

for supplier in suppliers.to_dict("records"):

    is_local = (
        supplier["country_code"] == "KE"
    )

    # Retrieve the assigned performance category

    performance_tier = supplier_tiers[
        supplier["id"]
    ]

    ranges = performance_ranges[
        performance_tier
    ]

    # Generate supplier-specific probabilities

    on_time_probability = round(
        rng.uniform(*ranges["on_time"]), 4
    )

    availability_probability = round(
        rng.uniform(*ranges["availability"]), 4
    )

    incomplete_probability = round(
        rng.uniform(*ranges["incomplete"]), 4
    )

    defect_probability = round(
        rng.uniform(*ranges["defect"]), 4
    )

    price_variability = round(
        rng.uniform(
            *ranges["price_variability"]
        ), 4
    )


    # 4. Model dispatch behaviour

    if is_local:

        early_share = rng.uniform(0.05, 0.15)

        max_early_days = 1

        if performance_tier == "HIGH":

            max_delay_days = 1

        elif performance_tier == "AVERAGE":

            max_delay_days = rng.randint(1, 3)

        else:

            max_delay_days = rng.randint(2, 5)

    else:

        # International suppliers may finish
        # processing and dispatch earlier than agreed.

        early_share = rng.uniform(0.20, 0.45)

        max_early_days = rng.randint(1, 5)

        if performance_tier == "HIGH":

            max_delay_days = rng.randint(1, 3)

        elif performance_tier == "AVERAGE":

            max_delay_days = rng.randint(3, 7)

        else:

            max_delay_days = rng.randint(5, 14)


    # Early dispatch is part of on-time dispatch,
    # not an additional independent probability.

    early_dispatch_probability = round(
        on_time_probability * early_share,
        4
    )

    late_dispatch_probability = round(
        1 - on_time_probability,
        4
    )


    # 5. Store supplier performance parameters

    profile_records.append({

        "supplier_id": supplier["id"],

        "performance_tier": performance_tier,

        "on_time_dispatch_probability": (
            on_time_probability
        ),

        "early_dispatch_probability": (
            early_dispatch_probability
        ),

        "late_dispatch_probability": (
            late_dispatch_probability
        ),

        "availability_probability": (
            availability_probability
        ),

        "incomplete_order_probability": (
            incomplete_probability
        ),

        "defect_probability": defect_probability,

        "max_dispatch_delay_days": (
            max_delay_days
        ),

        "max_early_dispatch_days": (
            max_early_days
        ),

        "price_variability_pct": (
            round(price_variability * 100, 2)
        )
    })


# 6. Create supplier performance table

supplier_profiles = pd.DataFrame(
    profile_records
)


# 7. Validate supplier profiles

assert len(supplier_profiles) == len(suppliers)

assert supplier_profiles[
    "supplier_id"
].is_unique

assert set(
    supplier_profiles["supplier_id"]
) == set(suppliers["id"])

probability_columns = [
    "on_time_dispatch_probability",
    "early_dispatch_probability",
    "late_dispatch_probability",
    "availability_probability",
    "incomplete_order_probability",
    "defect_probability"
]

for column in probability_columns:

    assert supplier_profiles[column].between(
        0, 1
    ).all()

assert (
    supplier_profiles[
        "early_dispatch_probability"
    ]
    <= supplier_profiles[
        "on_time_dispatch_probability"
    ]
).all()

assert (
    supplier_profiles[
        "on_time_dispatch_probability"
    ]
    + supplier_profiles[
        "late_dispatch_probability"
    ]
).round(4).eq(1).all()

assert supplier_profiles[
    "max_dispatch_delay_days"
].gt(0).all()

assert supplier_profiles[
    "max_early_dispatch_days"
].ge(0).all()

assert supplier_profiles[
    "price_variability_pct"
].ge(0).all()


# 8. Export simulation parameters

parameters_dir = (
    RAW_DATA_DIR / "simulation_parameters"
)

parameters_dir.mkdir(
    parents=True,
    exist_ok=True
)

supplier_profiles.to_csv(
    parameters_dir
    / "supplier_performance_profiles.csv",
    index=False
)


# 9. Display supplier performance summary

summary = suppliers[
    ["id", "name", "country_code"]
].merge(
    supplier_profiles,
    left_on="id",
    right_on="supplier_id",
    validate="one_to_one"
)

display_columns = [
    "name",
    "country_code",
    "performance_tier",
    "on_time_dispatch_probability",
    "early_dispatch_probability",
    "availability_probability",
    "defect_probability"
]

print(
    "\nSupplier performance profiles "
    "generated successfully."
)

print(
    f"\nTotal supplier profiles: "
    f"{len(supplier_profiles)}"
)

print("\nPerformance tier distribution:")

print(
    supplier_profiles[
        "performance_tier"
    ].value_counts()
)

print("\nSupplier performance details:")

print(
    summary[display_columns].to_string(
        index=False
    )
)

print(
    "\nAll supplier performance "
    "validation checks passed."
)

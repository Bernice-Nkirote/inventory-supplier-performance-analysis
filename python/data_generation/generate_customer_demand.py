import pandas as pd
import numpy as np

from uuid import uuid5, NAMESPACE_DNS

from config import (
    RAW_DATA_DIR,
    RANDOM_SEED,
    START_DATE,
    END_DATE
)

rng = np.random.default_rng(RANDOM_SEED + 5)


def generate_id(value):
    return str(
        uuid5(
            NAMESPACE_DNS,
            f"tendaflow-simulation:{value}"
        )
    )


# 1. Load existing master data

customers = pd.read_csv(
    RAW_DATA_DIR / "customers.csv"
)

products = pd.read_csv(
    RAW_DATA_DIR / "catalogue_items.csv"
)

warehouses = pd.read_csv(
    RAW_DATA_DIR / "warehouses.csv"
)

demand_parameters = pd.read_csv(
    RAW_DATA_DIR / "simulation_parameters"
    / "demand_parameters.csv"
)


# 2. Prepare customer information

customer_ids = customers["id"].to_numpy()

product_lookup = products.set_index(
    "id"
)["name"].to_dict()


# 3. Establish daily demand variations

weekday_factors = {
    0: 1.10,  # Monday
    1: 1.00,  # Tuesday
    2: 1.00,  # Wednesday
    3: 1.00,  # Thursday
    4: 1.15,  # Friday
    5: 1.20,  # Saturday
    6: 0.60   # Sunday
}


# 4. Prepare simulation dates

simulation_dates = pd.date_range(
    start=START_DATE,
    end=END_DATE,
    freq="D"
)

demand_rows = demand_parameters.to_dict(
    "records"
)

request_records = []

request_counter = 0


# 5. Generate customer demand for each day

for current_date in simulation_dates:

    weekday_factor = weekday_factors[
        current_date.weekday()
    ]

    for row in demand_rows:

        product_name = product_lookup[
            row["item_id"]
        ]

        expected_demand = (
            row["expected_daily_demand"]
            * weekday_factor
        )

        # Generate total units requested today

        daily_quantity = int(
            rng.poisson(expected_demand)
        )

        if daily_quantity == 0:
            continue

        remaining_quantity = daily_quantity

        # Divide daily demand into customer requests

        while remaining_quantity > 0:

            customer_id = str(
                rng.choice(customer_ids)
            )

            if product_name.startswith(
                ("Hex bolt", "Washer")
            ):

                requested_quantity = min(
                    remaining_quantity,
                    int(rng.integers(1, 11))
                )

            else:

                requested_quantity = min(
                    remaining_quantity,
                    int(rng.integers(1, 4))
                )

            # Generate a request during trading hours

            hour = int(rng.integers(8, 18))
            minute = int(rng.integers(0, 60))

            requested_at = (
                f"{current_date.date()}"
                f"T{hour:02d}:{minute:02d}:00+03:00"
            )

            request_counter += 1

            request_records.append({
                "id": generate_id(
                    f"request-{request_counter}"
                ),
                "customer_id": customer_id,
                "item_id": row["item_id"],
                "warehouse_id": row["warehouse_id"],
                "requested_at": requested_at,
                "quantity_requested": requested_quantity,
                "quoted_unit_price_kes": round(
                    row["initial_selling_price_kes"],
                    2
                )
            })

            remaining_quantity -= requested_quantity


# 6. Create the customer demand table

demand_events = pd.DataFrame(request_records)

demand_events = demand_events.sort_values(
    ["requested_at", "id"]
).reset_index(drop=True)


# 7. Validate customer demand

assert demand_events["id"].is_unique

assert demand_events["customer_id"].isin(
    customers["id"]
).all()

assert demand_events["item_id"].isin(
    products["id"]
).all()

assert demand_events["warehouse_id"].isin(
    warehouses["id"]
).all()

assert demand_events["quantity_requested"].gt(
    0
).all()

assert demand_events["quoted_unit_price_kes"].gt(
    0
).all()

assert demand_events[
    "requested_at"
].is_monotonic_increasing

request_dates = pd.to_datetime(
    demand_events["requested_at"]
).dt.date

assert request_dates.between(
    START_DATE,
    END_DATE
).all()


# 8. Export demand events

parameters_dir = (
    RAW_DATA_DIR / "simulation_parameters"
)

parameters_dir.mkdir(exist_ok=True)

demand_events.to_csv(
    parameters_dir / "customer_demand_events.csv",
    index=False
)


# 9. Display generation summary

print("Customer demand generated successfully.")

print(
    f"Simulation days: "
    f"{len(simulation_dates)}"
)

print(
    f"Customer requests: "
    f"{len(demand_events):,}"
)

print(
    f"Total requested units: "
    f"{demand_events['quantity_requested'].sum():,}"
)

print(
    f"Unique customers: "
    f"{demand_events['customer_id'].nunique()}"
)

print(
    f"Unique products requested: "
    f"{demand_events['item_id'].nunique()}"
)

print(
    f"Average requests per day: "
    f"{len(demand_events) / len(simulation_dates):.2f}"
)

print("\nAll customer demand checks passed.")

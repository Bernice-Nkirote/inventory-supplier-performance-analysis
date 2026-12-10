import random
import math
import pandas as pd
from uuid import uuid5, NAMESPACE_DNS

from config import RAW_DATA_DIR, RANDOM_SEED, START_DATE

rng = random.Random(RANDOM_SEED + 3)


def generate_id(value):
    return str(
        uuid5(
            NAMESPACE_DNS,
            f"tendaflow-simulation:{value}"
        )
    )


# 1. Load existing data

products = pd.read_csv(
    RAW_DATA_DIR / "catalogue_items.csv"
)

warehouses = pd.read_csv(
    RAW_DATA_DIR / "warehouses.csv"
)

categories = pd.read_csv(
    RAW_DATA_DIR / "inventory_categories.csv"
)

supplier_products = pd.read_csv(
    RAW_DATA_DIR / "supplier_products.csv"
)

category_lookup = categories.set_index(
    "id"
)["name"].to_dict()

sourcing_lookup = {
    (row["item_id"], row["supplier_id"]): row
    for row in supplier_products.to_dict("records")
}


# 2. Prepare record collections

policy_records = []
reorder_records = []
demand_records = []

REFERENCE_USD_RATE = 130.0

warehouse_factors = [1.0, 0.65, 0.8]


# 3. Establish product-level demand

for product in products.to_dict("records"):

    category = category_lookup[product["category_id"]]
    name = product["name"]

    is_fastener = name.startswith(
        ("Hex bolt", "Washer")
    )

    is_frequent = name.startswith(
        ("Headlight bulb", "Ignition switch", "Side mirror")
    )

    is_specialist = category == "Heavy Equipment Parts"

    # Expected daily demand in base units

    if is_fastener:
        base_demand = rng.uniform(5, 30)

    elif is_frequent:
        base_demand = rng.uniform(0.5, 5)

    elif is_specialist:
        base_demand = rng.uniform(0.01, 0.12)

    else:
        base_demand = rng.uniform(0.05, 2)

    # Retrieve preferred supplier information

    source = sourcing_lookup[
        (product["id"], product["preferred_supplier_id"])
    ]

    lead_time = int(
        source["standard_lead_time_days"]
    )

    moq = float(
        source["minimum_order_quantity"]
    )

    purchase_price = float(
        source["unit_purchase_price"]
    )

    if source["currency_code"] == "USD":
        purchase_price *= REFERENCE_USD_RATE

    # Simulated landed-cost estimate

    if source["currency_code"] == "USD":
        estimated_cost = purchase_price * 1.12
    else:
        estimated_cost = purchase_price * 1.02

    # Proposed markup on estimated cost

    if is_specialist:
        markup = rng.uniform(0.40, 1.20)
    else:
        markup = rng.uniform(0.15, 0.50)

    selling_price = round(
        estimated_cost * (1 + markup), 2
    )

    # 4. Generate warehouse-specific policies

    for index, warehouse in enumerate(
        warehouses.to_dict("records")
    ):

        factor = warehouse_factors[
            index % len(warehouse_factors)
        ]

        daily_demand = round(
            base_demand * factor
            * rng.uniform(0.8, 1.2), 4
        )

        # Assign purchasing strategy

        if is_specialist:
            policy_type = rng.choices(
                ["BUY_TO_ORDER", "DEPLETION"],
                weights=[80, 20],
                k=1
            )[0]

        elif name.startswith("Engine oil"):
            policy_type = rng.choices(
                ["BUY_TO_ORDER", "ROP", "DEPLETION"],
                weights=[50, 35, 15],
                k=1
            )[0]

        elif is_fastener or is_frequent:
            policy_type = "ROP"

        else:
            policy_type = rng.choices(
                ["ROP", "DEPLETION", "BUY_TO_ORDER"],
                weights=[55, 35, 10],
                k=1
            )[0]

        policy_id = generate_id(
            f"policy-{product['id']}-{warehouse['id']}"
        )

        safety_stock = None

        if policy_type == "ROP":

            safety_stock = max(
                1,
                math.ceil(daily_demand * rng.uniform(1, 3))
            )

            reorder_level = math.ceil(
                daily_demand * lead_time + safety_stock
            )

            reorder_quantity = max(
                math.ceil(moq),
                math.ceil(
                    daily_demand * rng.randint(7, 21)
                )
            )

            reorder_records.append({
                "id": generate_id(
                    f"reorder-{policy_id}"
                ),
                "policy_id": policy_id,
                "company_id": product["company_id"],
                "item_id": product["id"],
                "warehouse_id": warehouse["id"],
                "reorder_level": reorder_level,
                "desired_reorder_quantity": reorder_quantity,
                "updated_at": (
                    f"{START_DATE}T00:00:00+03:00"
                )
            })

        policy_records.append({
            "id": policy_id,
            "item_id": product["id"],
            "warehouse_id": warehouse["id"],
            "effective_from": START_DATE,
            "effective_to": None,
            "policy_type": policy_type,
            "safety_stock": safety_stock
        })

        demand_records.append({
            "item_id": product["id"],
            "warehouse_id": warehouse["id"],
            "expected_daily_demand": daily_demand,
            "initial_selling_price_kes": selling_price
        })


# 5. Create tables

policies = pd.DataFrame(policy_records)

reorder_settings = pd.DataFrame(reorder_records)

demand_parameters = pd.DataFrame(demand_records)


# 6. Validate data

assert len(policies) == len(products) * len(warehouses)

assert policies["id"].is_unique

assert not policies.duplicated(
    ["item_id", "warehouse_id"]
).any()

assert policies["item_id"].isin(
    products["id"]
).all()

assert policies["warehouse_id"].isin(
    warehouses["id"]
).all()

assert reorder_settings["policy_id"].isin(
    policies.loc[
        policies["policy_type"] == "ROP", "id"
    ]
).all()

assert len(reorder_settings) == (
    policies["policy_type"] == "ROP"
).sum()

assert demand_parameters[
    "expected_daily_demand"
].gt(0).all()

assert demand_parameters[
    "initial_selling_price_kes"
].gt(0).all()


# 7. Export ERP tables

policies.to_csv(
    RAW_DATA_DIR / "item_procurement_policies.csv",
    index=False
)

reorder_settings.to_csv(
    RAW_DATA_DIR / "inventory_reorder_settings.csv",
    index=False
)


# Export separate simulation parameters

parameters_dir = RAW_DATA_DIR / "simulation_parameters"
parameters_dir.mkdir(exist_ok=True)

demand_parameters.to_csv(
    parameters_dir / "demand_parameters.csv",
    index=False
)


# 8. Display summary

print("Demand and replenishment policies generated.")

print(f"Procurement policies: {len(policies)}")

print(f"Reorder settings: {len(reorder_settings)}")

print(f"Demand parameters: {len(demand_parameters)}")

print("\nPolicy distribution:")

print(policies["policy_type"].value_counts())

print("\nAll validation checks passed.")

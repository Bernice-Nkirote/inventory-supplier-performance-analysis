import random
import math
import pandas as pd

from config import RAW_DATA_DIR, RANDOM_SEED, START_DATE

rng = random.Random(RANDOM_SEED + 4)


# 1. Load previously generated data

products = pd.read_csv(
    RAW_DATA_DIR / "catalogue_items.csv"
)

supplier_products = pd.read_csv(
    RAW_DATA_DIR / "supplier_products.csv"
)

policies = pd.read_csv(
    RAW_DATA_DIR / "item_procurement_policies.csv"
)

reorder_settings = pd.read_csv(
    RAW_DATA_DIR / "inventory_reorder_settings.csv"
)

demand_parameters = pd.read_csv(
    RAW_DATA_DIR / "simulation_parameters"
    / "demand_parameters.csv"
)


# 2. Bring the information together

opening_data = policies.merge(
    demand_parameters,
    on=["item_id", "warehouse_id"],
    validate="one_to_one"
)

opening_data = opening_data.merge(
    products[
        ["id", "sku", "name", "preferred_supplier_id"]
    ],
    left_on="item_id",
    right_on="id",
    validate="many_to_one",
    suffixes=("", "_product")
)

opening_data = opening_data.merge(
    supplier_products,
    left_on=["item_id", "preferred_supplier_id"],
    right_on=["item_id", "supplier_id"],
    validate="many_to_one"
)

opening_data = opening_data.merge(
    reorder_settings[
        ["policy_id", "reorder_level",
         "desired_reorder_quantity"]
    ],
    left_on="id",
    right_on="policy_id",
    how="left",
    validate="one_to_one"
)


# 3. Determine opening stock requirements

opening_records = []

for row in opening_data.to_dict("records"):

    policy = row["policy_type"]
    demand = row["expected_daily_demand"]
    moq = math.ceil(row["minimum_order_quantity"])

    if policy == "ROP":

        quantity = max(
            moq,
            math.ceil(
                row["reorder_level"]
                + row["desired_reorder_quantity"]
            )
        )

    elif policy == "DEPLETION":

        quantity = max(
            moq,
            math.ceil(demand * rng.randint(3, 10))
        )

    elif policy == "BUY_TO_ORDER":

        quantity = 0

    else:
        raise ValueError(f"Unknown policy: {policy}")


    # Calculate estimated acquisition cost in KES

    exchange_rate = (
        130.0 if row["currency_code"] == "USD"
        else 1.0
    )

    unit_cost_kes = (
        row["unit_purchase_price"] * exchange_rate
    )

    inbound_cost_rate = (
        0.12 if row["currency_code"] == "USD"
        else 0.02
    )

    landed_unit_cost = round(
        unit_cost_kes * (1 + inbound_cost_rate), 4
    )

    opening_records.append({
        "item_id": row["item_id"],
        "sku": row["sku"],
        "product_name": row["name"],
        "warehouse_id": row["warehouse_id"],
        "supplier_id": row["supplier_id"],
        "policy_type": policy,
        "opening_quantity": quantity,
        "currency_code": row["currency_code"],
        "unit_purchase_price": row["unit_purchase_price"],
        "exchange_rate": exchange_rate,
        "estimated_landed_unit_cost_kes": landed_unit_cost,
        "estimated_inventory_value_kes": round(
            quantity * landed_unit_cost, 2
        ),
        "standard_lead_time_days": (
            row["standard_lead_time_days"]
        ),
        "target_receipt_date": START_DATE
    })


# 4. Create the opening inventory purchase plan

opening_plan = pd.DataFrame(opening_records)


# 5. Validate the opening plan

assert len(opening_plan) == len(policies)

assert not opening_plan.duplicated(
    ["item_id", "warehouse_id"]
).any()

assert opening_plan["opening_quantity"].ge(0).all()

assert opening_plan.loc[
    opening_plan["policy_type"] == "BUY_TO_ORDER",
    "opening_quantity"
].eq(0).all()

assert opening_plan[
    "estimated_landed_unit_cost_kes"
].gt(0).all()


# 6. Export the opening purchase plan

parameters_dir = RAW_DATA_DIR / "simulation_parameters"
parameters_dir.mkdir(exist_ok=True)

opening_plan.to_csv(
    parameters_dir / "opening_inventory_plan.csv",
    index=False
)


# 7. Display results

print("Opening inventory plan generated successfully.")

print(f"Product-warehouse records: {len(opening_plan)}")

print(
    "Products requiring initial purchases:",
    (opening_plan["opening_quantity"] > 0).sum()
)

print(
    "Total opening units:",
    opening_plan["opening_quantity"].sum()
)

print(
    "Estimated opening inventory value: KES",
    f"{opening_plan['estimated_inventory_value_kes'].sum():,.2f}"
)

print("\nOpening quantities by purchasing policy:")

print(
    opening_plan.groupby("policy_type")[
        "opening_quantity"
    ].sum()
)

print("\nAll validation checks passed.")

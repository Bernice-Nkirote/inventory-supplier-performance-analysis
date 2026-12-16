import random
import math
import pandas as pd

from config import RAW_DATA_DIR, RANDOM_SEED, START_DATE

from datetime import timedelta
from uuid import uuid5, NAMESPACE_DNS
from decimal import Decimal, ROUND_HALF_UP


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

# ==================================================
# SECTION 7.2: OPENING INVENTORY TRANSACTIONS
# ==================================================

def generate_id(value):
    return str(
        uuid5(
            NAMESPACE_DNS,
            f"tendaflow-simulation:{value}"
        )
    )


def money(value, precision="0.0001"):
    return Decimal(str(value)).quantize(
        Decimal(precision),
        rounding=ROUND_HALF_UP
    )


# 1. Retrieve company information

company_id = products["company_id"].iloc[0]


# 2. Prepare transaction record collections

purchase_orders = []
purchase_order_items = []
purchase_order_deliveries = []
purchase_order_delivery_items = []
product_batches = []
stock_movements = []


# 3. Select products requiring opening purchases

initial_purchases = opening_plan[
    opening_plan["opening_quantity"] > 0
].copy()


# 4. Generate opening inventory transactions

for i, row in enumerate(
    initial_purchases.to_dict("records"),
    start=1
):

    quantity = int(row["opening_quantity"])

    reference = (
        f"opening-{row['item_id']}-"
        f"{row['warehouse_id']}"
    )

    # Generate linked transaction IDs

    po_id = generate_id(f"{reference}-po")
    po_item_id = generate_id(f"{reference}-po-item")
    delivery_id = generate_id(f"{reference}-delivery")
    delivery_item_id = generate_id(
        f"{reference}-delivery-item"
    )
    batch_id = generate_id(f"{reference}-batch")
    movement_id = generate_id(f"{reference}-movement")

    # Calculate dates

    receipt_date = START_DATE

    order_date = receipt_date - timedelta(
        days=int(row["standard_lead_time_days"])
    )

    issued_at = f"{order_date}T07:00:00+03:00"
    received_at = f"{receipt_date}T08:00:00+03:00"

    # Calculate purchasing costs

    unit_price = money(row["unit_purchase_price"])

    total_price = money(unit_price * quantity)

    landed_cost = money(
        row["estimated_landed_unit_cost_kes"]
    )

    # A. Purchase order

    purchase_orders.append({
        "id": po_id,
        "company_id": company_id,
        "supplier_id": row["supplier_id"],
        "warehouse_id": row["warehouse_id"],
        "po_number": f"PO-OPEN-{i:06d}",
        "issued_at": issued_at,
        "expected_delivery_date": receipt_date,
        "supplier_proposed_delivery_date": None,
        "agreed_delivery_date": receipt_date,
        "currency": row["currency_code"],
        "exchange_rate": row["exchange_rate"],
        "total_amount": total_price,
        "status": "COMPLETE",
        "purchase_reason": "OPENING_STOCK",
        "transport_responsibility": "BUYER"
    })

    # B. Purchase order item

    purchase_order_items.append({
        "id": po_item_id,
        "company_id": company_id,
        "purchase_order_id": po_id,
        "catalogue_item_id": row["item_id"],
        "request_id": None,
        "item_name": row["product_name"],
        "quantity": quantity,
        "unit_price": unit_price,
        "total_price": total_price
    })

    # C. Goods receipt

    purchase_order_deliveries.append({
        "id": delivery_id,
        "company_id": company_id,
        "purchase_order_id": po_id,
        "grn_number": f"GRN-OPEN-{i:06d}",
        "warehouse_id": row["warehouse_id"],
        "received_at": received_at
    })

    # D. Goods receipt inspection

    purchase_order_delivery_items.append({
        "id": delivery_item_id,
        "company_id": company_id,
        "delivery_id": delivery_id,
        "purchase_order_item_id": po_item_id,
        "catalogue_item_id": row["item_id"],
        "quantity_received": quantity,
        "quantity_accepted": quantity,
        "quantity_rejected": 0,
        "quantity_damaged": 0,
        "exception_reason": None
    })

    # E. Product batch

    product_batches.append({
        "id": batch_id,
        "item_id": row["item_id"],
        "delivery_item_id": delivery_item_id,
        "batch_reference": f"BAT-OPEN-{i:06d}",
        "manufacturer_batch_number": None,
        "quantity_accepted": quantity,
        "landed_unit_cost_kes": landed_cost,
        "expiry_date": None
    })

    # F. Stock movement

    stock_movements.append({
        "id": movement_id,
        "company_id": company_id,
        "item_id": row["item_id"],
        "warehouse_id": row["warehouse_id"],
        "batch_id": batch_id,
        "movement_type": "GOODS_RECEIPT",
        "quantity_base": quantity,
        "source_transaction_type": (
            "PURCHASE_ORDER_DELIVERY_ITEM"
        ),
        "source_line_id": delivery_item_id,
        "posting_key": f"OPENING-{delivery_item_id}",
        "effective_date": receipt_date,
        "posted_at": received_at
    })


# 5. Convert records into tables

transaction_tables = {
    "purchase_orders": pd.DataFrame(purchase_orders),

    "purchase_order_items": pd.DataFrame(
        purchase_order_items
    ),

    "purchase_order_deliveries": pd.DataFrame(
        purchase_order_deliveries
    ),

    "purchase_order_delivery_items": pd.DataFrame(
        purchase_order_delivery_items
    ),

    "product_batches": pd.DataFrame(product_batches),

    "stock_movements": pd.DataFrame(stock_movements)
}


# 6. Derive opening stock balances from stock movements

movements_df = transaction_tables["stock_movements"]

balances_df = movements_df.groupby(
    ["company_id", "item_id", "warehouse_id", "batch_id"],
    as_index=False
)["quantity_base"].sum()

balances_df = balances_df.rename(
    columns={"quantity_base": "quantity_on_hand"}
)

balances_df["id"] = balances_df.apply(
    lambda row: generate_id(
        f"balance-{row['batch_id']}-{row['warehouse_id']}"
    ),
    axis=1
)

balances_df["updated_at"] = (
    f"{START_DATE}T08:00:00+03:00"
)

balances_df = balances_df[[
    "id",
    "company_id",
    "item_id",
    "warehouse_id",
    "batch_id",
    "quantity_on_hand",
    "updated_at"
]]

transaction_tables["stock_balances"] = balances_df


# 7. Validate all opening transactions

po_df = transaction_tables["purchase_orders"]
po_items_df = transaction_tables["purchase_order_items"]
grn_df = transaction_tables["purchase_order_deliveries"]
receipt_items_df = transaction_tables[
    "purchase_order_delivery_items"
]
batches_df = transaction_tables["product_batches"]

# Unique record IDs

for table_name, dataframe in transaction_tables.items():
    assert dataframe["id"].is_unique, (
        f"Duplicate IDs in {table_name}"
    )
    assert len(dataframe) == len(initial_purchases)

# Check relationships between tables

assert po_df["supplier_id"].isin(
    supplier_products["supplier_id"]
).all()

assert po_items_df["purchase_order_id"].isin(
    po_df["id"]
).all()

assert grn_df["purchase_order_id"].isin(
    po_df["id"]
).all()

assert receipt_items_df["delivery_id"].isin(
    grn_df["id"]
).all()

assert receipt_items_df["purchase_order_item_id"].isin(
    po_items_df["id"]
).all()

assert batches_df["delivery_item_id"].isin(
    receipt_items_df["id"]
).all()

assert movements_df["batch_id"].isin(
    batches_df["id"]
).all()

assert movements_df["source_line_id"].isin(
    receipt_items_df["id"]
).all()

assert movements_df["posting_key"].is_unique

# Check receipt quantities

assert (
    receipt_items_df["quantity_received"]
    == (
        receipt_items_df["quantity_accepted"]
        + receipt_items_df["quantity_rejected"]
        + receipt_items_df["quantity_damaged"]
    )
).all()

# Check ordered and received quantities

receipt_check = receipt_items_df.merge(
    po_items_df[["id", "quantity"]],
    left_on="purchase_order_item_id",
    right_on="id",
    validate="one_to_one"
)

assert (
    receipt_check["quantity_received"]
    == receipt_check["quantity"]
).all()

# Check purchase order totals

po_totals = po_items_df.groupby(
    "purchase_order_id"
)["total_price"].sum()

assert all(
    row["total_amount"] == po_totals[row["id"]]
    for row in po_df.to_dict("records")
)

# Check total inventory quantities

planned_units = opening_plan["opening_quantity"].sum()
ordered_units = po_items_df["quantity"].sum()
accepted_units = receipt_items_df["quantity_accepted"].sum()
batch_units = batches_df["quantity_accepted"].sum()
movement_units = movements_df["quantity_base"].sum()
balance_units = balances_df["quantity_on_hand"].sum()

assert (
    planned_units
    == ordered_units
    == accepted_units
    == batch_units
    == movement_units
    == balance_units
)

assert balances_df["quantity_on_hand"].ge(0).all()

# Check quantities at each product and warehouse

actual_stock = balances_df.groupby(
    ["item_id", "warehouse_id"],
    as_index=False
)["quantity_on_hand"].sum()

stock_check = opening_plan.merge(
    actual_stock,
    on=["item_id", "warehouse_id"],
    how="left",
    validate="one_to_one"
)

assert (
    stock_check["opening_quantity"]
    == stock_check["quantity_on_hand"].fillna(0)
).all()


# 8. Calculate opening inventory valuation

valuation = balances_df.merge(
    batches_df[["id", "landed_unit_cost_kes"]],
    left_on="batch_id",
    right_on="id",
    validate="many_to_one"
)

actual_inventory_value = sum(
    money(
        Decimal(str(row["quantity_on_hand"]))
        * row["landed_unit_cost_kes"],
        "0.01"
    )
    for row in valuation.to_dict("records")
)

planned_inventory_value = sum(
    money(value, "0.01")
    for value in opening_plan[
        "estimated_inventory_value_kes"
    ]
)

# Allow minor differences caused by rounding

assert abs(
    actual_inventory_value - planned_inventory_value
) <= Decimal("0.01") * len(initial_purchases)


# 9. Export all transaction tables

print("\nOpening inventory transactions:")

for table_name, dataframe in transaction_tables.items():

    dataframe.to_csv(
        RAW_DATA_DIR / f"{table_name}.csv",
        index=False
    )

    print(f"{table_name}: {len(dataframe)} records")


# 10. Display final opening inventory summary

print("\nOpening inventory reconciliation:")

print(f"Planned units: {planned_units}")
print(f"Ordered units: {ordered_units}")
print(f"Accepted units: {accepted_units}")
print(f"Batch units: {batch_units}")
print(f"Stock movement units: {movement_units}")
print(f"Available stock units: {balance_units}")

print(
    f"Opening inventory value: "
    f"KES {actual_inventory_value:,.2f}"
)

print("\nAll opening transaction checks passed.")

# ==================================================
# SECTION 7.5: INTEGRATED DAILY OPERATIONS
# ==================================================

from daily_operations import run_daily_operations

run_daily_operations(
    company_id=company_id,
    products=products,
    supplier_products=supplier_products,
    policies=policies,
    reorder_settings=reorder_settings,
    demand_parameters=demand_parameters,
    purchase_orders=purchase_orders,
    purchase_order_items=purchase_order_items,
    purchase_order_deliveries=purchase_order_deliveries,
    purchase_order_delivery_items=(
        purchase_order_delivery_items
    ),
    product_batches=product_batches,
    stock_movements=stock_movements
)

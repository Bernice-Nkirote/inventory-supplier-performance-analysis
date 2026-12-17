"""
Phase 8.1: Dataset Inventory and Schema Inspection

Purpose:
    Inspect all raw datasets without modifying them.
    Generate a dataset inventory and preliminary
    column-level schema report.
"""

from pathlib import Path
import pandas as pd


# 1. Define project directories

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

OUTPUT_DIR = (
    PROJECT_ROOT
    / "reports"
    / "data_quality"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# 2. Identify dataset categories

MASTER_DATA = {
    "companies",
    "inventory_categories",
    "units_of_measure",
    "warehouses",
    "catalogue_items",
    "suppliers",
    "customers"
}

REFERENCE_DATA = {
    "supplier_products",
    "item_procurement_policies",
    "inventory_reorder_settings"
}

TRANSACTION_DATA = {
    "purchase_orders",
    "purchase_order_items",
    "purchase_order_deliveries",
    "purchase_order_delivery_items",
    "product_batches",
    "customer_requests",
    "sales_orders",
    "sales_order_items",
    "sales_batch_allocations",
    "stock_movements",
    "stock_balances",
    "supplier_evaluations",
    "purchase_order_logistics",
    "purchase_order_costs",
    "product_returns"
}


def classify_dataset(file_path):

    name = file_path.stem

    if "simulation_parameters" in file_path.parts:
        return "SIMULATION_PARAMETERS"

    if name in MASTER_DATA:
        return "MASTER_DATA"

    if name in REFERENCE_DATA:
        return "REFERENCE_DATA"

    if name in TRANSACTION_DATA:
        return "TRANSACTION_DATA"

    return "OTHER"


# 3. Discover all CSV files

csv_files = sorted(
    RAW_DATA_DIR.rglob("*.csv")
)

if not csv_files:

    raise FileNotFoundError(
        f"No CSV files found in {RAW_DATA_DIR}"
    )


# 4. Prepare inspection results

inventory_records = []

schema_records = []

CHUNK_SIZE = 100_000


# 5. Inspect each dataset

for file_path in csv_files:

    dataset_name = file_path.stem

    dataset_type = classify_dataset(
        file_path
    )

    file_size_bytes = (
        file_path.stat().st_size
    )

    file_size_mb = (
        file_size_bytes / (1024 ** 2)
    )

    # Read a small sample for schema inspection

    sample = pd.read_csv(
        file_path,
        nrows=10000,
        low_memory=False
    )

    row_count = 0

    # Count records in manageable chunks
    # rather than loading every table into memory.

    for chunk in pd.read_csv(
        file_path,
        chunksize=CHUNK_SIZE,
        dtype=str
    ):

        row_count += len(chunk)

    inventory_records.append({

        "dataset": dataset_name,

        "dataset_type": dataset_type,

        "file_path": str(
            file_path.relative_to(
                PROJECT_ROOT
            )
        ),

        "row_count": row_count,

        "column_count": len(
            sample.columns
        ),

        "file_size_bytes": file_size_bytes,

        "file_size_mb": round(
            file_size_mb, 2
        )
    })


    # 6. Inspect individual columns

    for position, column in enumerate(
        sample.columns,
        start=1
    ):

        schema_records.append({

            "dataset": dataset_name,

            "dataset_type": dataset_type,

            "column_position": position,

            "column_name": column,

            "inferred_data_type": str(
                sample[column].dtype
            ),

            "sample_rows_inspected": len(
                sample
            ),

            "sample_missing_count": int(
                sample[column].isna().sum()
            )
        })

    print(
        f"Inspected: {dataset_name:<38}"
        f"{row_count:>12,} rows"
    )


# 7. Create inspection reports

inventory = pd.DataFrame(
    inventory_records
)

schema = pd.DataFrame(
    schema_records
)

inventory = inventory.sort_values(
    ["dataset_type", "row_count"],
    ascending=[True, False]
)

inventory.to_csv(
    OUTPUT_DIR / "dataset_inventory.csv",
    index=False
)

schema.to_csv(
    OUTPUT_DIR / "dataset_schema.csv",
    index=False
)


# 8. Summarise the available data

summary = inventory.groupby(
    "dataset_type"
).agg(

    datasets=("dataset", "count"),

    total_records=("row_count", "sum"),

    total_size_mb=("file_size_bytes", "sum")
)

summary["total_size_mb"] = (
    summary["total_size_mb"]
    / (1024 ** 2)
).round(2)


print("\n" + "=" * 65)

print("DATASET INVENTORY SUMMARY")

print("=" * 65)

print(
    f"\nTotal datasets: "
    f"{len(inventory):,}"
)

print(
    f"Total records: "
    f"{inventory['row_count'].sum():,}"
)

print(
    f"Total column definitions: "
    f"{len(schema):,}"
)

print(
    f"Total storage size: "
    f"{inventory['file_size_bytes'].sum() / (1024 ** 2):,.2f} MB"
)


print("\nSUMMARY BY DATASET TYPE")

print(summary.to_string())


print("\nFIVE LARGEST DATASETS")

print(

    inventory.nlargest(
        5, "row_count"
    )[[
        "dataset",
        "row_count",
        "column_count",
        "file_size_mb"
    ]].to_string(index=False)
)


print("\nINFERRED DATA TYPE DISTRIBUTION")

print(
    schema["inferred_data_type"]
    .value_counts()
)


print("\nReports generated successfully.")

print(
    OUTPUT_DIR / "dataset_inventory.csv"
)

print(
    OUTPUT_DIR / "dataset_schema.csv"
)

import random
import pandas as pd

from config import RAW_DATA_DIR, RANDOM_SEED, END_DATE

rng = random.Random(RANDOM_SEED + 2)


# 1. Load existing master data

products = pd.read_csv(
    RAW_DATA_DIR / "catalogue_items.csv"
)

suppliers = pd.read_csv(
    RAW_DATA_DIR / "suppliers.csv"
)

categories = pd.read_csv(
    RAW_DATA_DIR / "inventory_categories.csv"
)


# 2. Create category lookup

category_lookup = categories.set_index(
    "id"
)["name"].to_dict()


# 3. Separate local and international suppliers

local_suppliers = suppliers[
    suppliers["country_code"] == "KE"
].to_dict("records")

international_suppliers = suppliers[
    suppliers["country_code"] == "CN"
].to_dict("records")


# 4. Define indicative purchase price ranges in KES
# These are simulation assumptions, not market prices.

price_ranges = {
    "Motor Vehicle Electrical": (100, 6500),
    "Motorcycle Electrical": (100, 1800),
    "Engine Components": (150, 8000),
    "Braking Systems": (300, 6500),
    "Transmission Components": (400, 7500),
    "Suspension Components": (1500, 12000),
    "Filters and Belts": (150, 4500),
    "Heavy Equipment Parts": (2500, 45000),
    "Tyres and Tubes": (250, 20000),
    "Lubricants and Fluids": (200, 15000),
    "Fasteners and Bearings": (10, 2500),
    "Adhesives and Sealants": (100, 2500)
}

# Product-specific purchase price ranges in KES
# Assumed prices for simulation purposes

product_price_ranges = {
    "Hex bolt": (5, 80),
    "Washer": (2, 25),
    "Ball bearing": (150, 2500),
    "Headlight bulb": (80, 600),
    "Ignition switch": (150, 800),
    "Side mirror": (150, 1000),
    "Spark plug": (150, 800),
    "Fuel filter": (500, 8000),
    "Hydraulic oil filter": (1500, 15000),
    "Pressure sensor": (2000, 15000),
    "Temperature sensor": (1000, 8000),
    "Bucket pin": (3000, 20000),
    "Tooth adapter": (1500, 10000),
    "Fan belt": (200, 2000)
}

# Illustrative conversion for master data quotations.
# Historical transaction rates will be modelled later.
REFERENCE_USD_RATE = 130.0


# 5. Generate supplier-product relationships

supplier_product_records = []
preferred_suppliers = {}

sourcing_classification_records = []

# Products suitable for international bulk sourcing

bulk_import_families = (
    "Hex bolt",
    "Washer",
    "Ball bearing",
    "Headlight bulb",
    "Ignition switch",
    "Side mirror",
    "Spark plug",
    "Motorcycle chain"
)


def determine_sourcing_classification(
    product_name,
    category
):

    # Specialist heavy equipment parts

    if category == "Heavy Equipment Parts":

        return rng.choices(
            [
                "IMPORT_ONLY",
                "DUAL_SOURCE",
                "LOCAL_ONLY"
            ],
            weights=[35, 55, 10],
            k=1
        )[0]

    # Products suitable for bulk purchasing

    if product_name.startswith(
        bulk_import_families
    ):

        return rng.choices(
            ["DUAL_SOURCE", "LOCAL_ONLY"],
            weights=[65, 35],
            k=1
        )[0]

    # Fluids are generally sourced locally
    # in our fictional business.

    if category == "Lubricants and Fluids":

        return "LOCAL_ONLY"

    # Other automotive components

    return rng.choices(
        ["DUAL_SOURCE", "LOCAL_ONLY"],
        weights=[25, 75],
        k=1
    )[0]


for product in products.to_dict("records"):

    category = category_lookup[
        product["category_id"]
    ]

    product_id = product["id"]

    # Use the category price range as a default
    low, high = price_ranges[category]

    # Use a more specific range where available
    for product_type, specific_range in product_price_ranges.items():

        if product["name"].startswith(product_type):
            low, high = specific_range
            break

    # Establish a common reference price per SKU
    reference_price = round(
        rng.uniform(low, high), 2
    )

          # Determine the available sourcing options

    sourcing_classification = (
        determine_sourcing_classification(
            product["name"],
            category
        )
    )

    selected_suppliers = []

    if sourcing_classification in (
        "LOCAL_ONLY",
        "DUAL_SOURCE"
    ):

        local_count = min(
            len(local_suppliers),
            rng.randint(2, 4)
        )

        selected_suppliers.extend(
            rng.sample(
                local_suppliers,
                local_count
            )
        )

    if sourcing_classification in (
        "IMPORT_ONLY",
        "DUAL_SOURCE"
    ):

        international_count = min(
            len(international_suppliers),
            rng.randint(1, 3)
        )

        selected_suppliers.extend(
            rng.sample(
                international_suppliers,
                international_count
            )
        )

    assert selected_suppliers

    sourcing_classification_records.append({

        "item_id": product_id,

        "sourcing_classification": (
            sourcing_classification
        ),

        "local_supplier_count": sum(
            supplier["country_code"] == "KE"
            for supplier in selected_suppliers
        ),

        "international_supplier_count": sum(
            supplier["country_code"] == "CN"
            for supplier in selected_suppliers
        )
    })


    for supplier in selected_suppliers:

        is_local = supplier["country_code"] == "KE"

       
        # Supplier-specific price variation

        if is_local:

            # Local suppliers may include distributor
            # margins in their selling prices.

            purchase_price = round(
                reference_price
                * rng.uniform(0.85, 1.15),
                2
            )

            lead_time = rng.choices(
                [0, 1, 2],
                weights=[75, 20, 5],
                k=1
            )[0]

            # Local suppliers offer smaller MOQs.

            if product["name"].startswith(
                ("Hex bolt", "Washer")
            ):

                moq = rng.choice(
                    [1, 5, 10, 20]
                )

            elif category == "Heavy Equipment Parts":

                moq = rng.choice(
                    [1, 1, 2]
                )

            else:

                moq = rng.choice(
                    [1, 2, 5]
                )

        else:

            # International suppliers may offer
            # lower factory-level product prices.
            # Freight and import costs are excluded.

            price_kes = (
                reference_price
                * rng.uniform(0.45, 0.80)
            )

            purchase_price = round(
                price_kes / REFERENCE_USD_RATE,
                4
            )

            lead_time = rng.randint(30, 45)

            # International suppliers generally
            # require larger purchase quantities.

            if product["name"].startswith(
                ("Hex bolt", "Washer")
            ):

                moq = rng.choice(
                    [100, 200, 500, 1000]
                )

            elif category == "Heavy Equipment Parts":

                moq = rng.choice(
                    [1, 2, 5]
                )

            else:

                moq = rng.choice(
                    [10, 20, 50, 100]
                )


        supplier_product_records.append({
            "supplier_id": supplier["id"],
            "item_id": product_id,
            "supplier_part_number": (
                f"REF-{supplier['id'][:8]}-"
                f"{product['sku']}"
            ),
            "unit_purchase_price": purchase_price,
            "currency_code": supplier["currency"],
            "standard_lead_time_days": lead_time,
            "minimum_order_quantity": moq,
            "is_active": True,
            "price_updated_at": (
                f"{END_DATE}T00:00:00+03:00"
            )
        })

    # Assign an initial preferred supplier.
    # This represents an existing sourcing preference,
    # not necessarily the best-performing supplier.
    # Initial sourcing preference
    # Favour local suppliers when available.

    local_options = [
        supplier
        for supplier in selected_suppliers
        if supplier["country_code"] == "KE"
    ]

    international_options = [
        supplier
        for supplier in selected_suppliers
        if supplier["country_code"] == "CN"
    ]

    if local_options:

        preferred_supplier = rng.choice(
            local_options
        )

    else:

        preferred_supplier = rng.choice(
            international_options
        )

    preferred_suppliers[product_id] = (
        preferred_supplier["id"]
    )


# 6. Create supplier-products table

supplier_products = pd.DataFrame(
    supplier_product_records
)


# 7. Update preferred suppliers in catalogue

products["preferred_supplier_id"] = (
    products["id"].map(preferred_suppliers)
)


# 8. Validate the relationships

duplicates = supplier_products[
    supplier_products.duplicated(
        subset=["supplier_id", "item_id"],
        keep=False
    )
]

print("\nDuplicate supplier-product relationships:")
print(duplicates.to_string(index=False))

print(f"\nDuplicate records: {len(duplicates)}")

assert not supplier_products.duplicated(
    subset=["supplier_id", "item_id"]
).any()

assert supplier_products["supplier_id"].isin(
    suppliers["id"]
).all()

assert supplier_products["item_id"].isin(
    products["id"]
).all()

assert supplier_products[
    "unit_purchase_price"
].gt(0).all()

assert supplier_products[
    "minimum_order_quantity"
].gt(0).all()

assert supplier_products[
    "standard_lead_time_days"
].ge(0).all()

assert set(products["id"]) == set(
    supplier_products["item_id"]
)

valid_pairs = set(zip(
    supplier_products["item_id"],
    supplier_products["supplier_id"]
))

assert all(
    (item_id, supplier_id) in valid_pairs
    for item_id, supplier_id
    in preferred_suppliers.items()
)

# Validate product sourcing classifications

sourcing_profiles = pd.DataFrame(
    sourcing_classification_records
)

assert len(sourcing_profiles) == len(products)

assert sourcing_profiles["item_id"].is_unique

assert sourcing_profiles.loc[
    sourcing_profiles["sourcing_classification"]
    == "IMPORT_ONLY",
    "local_supplier_count"
].eq(0).all()

assert sourcing_profiles.loc[
    sourcing_profiles["sourcing_classification"]
    == "LOCAL_ONLY",
    "international_supplier_count"
].eq(0).all()

dual_source = sourcing_profiles[
    sourcing_profiles["sourcing_classification"]
    == "DUAL_SOURCE"
]

assert dual_source[
    "local_supplier_count"
].gt(0).all()

assert dual_source[
    "international_supplier_count"
].gt(0).all()

# Export sourcing parameters

parameters_dir = (
    RAW_DATA_DIR / "simulation_parameters"
)

parameters_dir.mkdir(
    parents=True,
    exist_ok=True
)

sourcing_profiles.to_csv(
    parameters_dir
    / "product_sourcing_profiles.csv",
    index=False
)

print("\nProduct sourcing distribution:")

print(
    sourcing_profiles[
        "sourcing_classification"
    ].value_counts()
)


# 9. Export generated data

supplier_products.to_csv(
    RAW_DATA_DIR / "supplier_products.csv",
    index=False
)

products.to_csv(
    RAW_DATA_DIR / "catalogue_items.csv",
    index=False
)


# 10. Display generation summary

print("Supplier-product generation successful.")
print(f"Products: {len(products)}")
print(f"Suppliers: {len(suppliers)}")
print(f"Sourcing options: {len(supplier_products)}")

print(
    "Average suppliers per product:",
    round(len(supplier_products) / len(products), 2)
)

print("\nAll relationship validation checks passed.")

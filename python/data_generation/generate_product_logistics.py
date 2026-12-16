import random
import math
import re
import pandas as pd

from config import RAW_DATA_DIR, RANDOM_SEED

rng = random.Random(RANDOM_SEED + 9)


# 1. Load existing product catalogue

products = pd.read_csv(
    RAW_DATA_DIR / "catalogue_items.csv"
)

products = products.sort_values(
    "sku"
).reset_index(drop=True)


# 2. Define indicative physical specifications
#
# Format:
# (minimum weight, maximum weight,
#  length, width, height, handling class)
#
# Weight in kilograms.
# Package dimensions in centimetres.
#
# All values are synthetic assumptions.

PRODUCT_SPECIFICATIONS = {

    "Headlight bulb":
        (0.03, 0.10, 8, 5, 5, "FRAGILE"),

    "Ignition coil":
        (0.20, 0.80, 18, 9, 8, "STANDARD"),

    "Ignition switch":
        (0.10, 0.40, 12, 8, 6, "STANDARD"),

    "Side mirror":
        (0.20, 0.60, 30, 15, 10, "FRAGILE"),

    "Spark plug":
        (0.03, 0.08, 10, 3, 3, "STANDARD"),

    "Piston ring set":
        (0.08, 0.30, 15, 15, 3, "STANDARD"),

    "Brake pad set":
        (0.50, 2.50, 20, 12, 8, "STANDARD"),

    "Brake shoe set":
        (0.40, 2.00, 25, 20, 8, "STANDARD"),

    "Motorcycle chain":
        (0.80, 2.50, 25, 15, 6, "STANDARD"),

    "Clutch plate set":
        (0.40, 1.50, 20, 20, 8, "STANDARD"),

    "Shock absorber":
        (1.20, 4.50, 65, 12, 12, "STANDARD"),

    "Oil filter":
        (0.20, 0.80, 18, 12, 12, "STANDARD"),

    "Fan belt":
        (0.08, 0.40, 30, 20, 5, "STANDARD"),

    "Pressure sensor":
        (0.08, 0.30, 12, 8, 6, "FRAGILE"),

    "Temperature sensor":
        (0.05, 0.20, 10, 6, 5, "FRAGILE"),

    "Hydraulic oil filter":
        (0.80, 3.50, 35, 18, 18, "STANDARD"),

    "Fuel filter":
        (0.30, 1.50, 25, 15, 15, "STANDARD"),

    "Bucket pin":
        (2.50, 16.00, 45, 12, 12, "HEAVY"),

    "Tooth adapter":
        (3.00, 15.00, 35, 20, 18, "HEAVY"),

    "Motorcycle tyre":
        (2.50, 5.00, 65, 65, 12, "BULKY"),

    "Motor vehicle tyre":
        (7.00, 18.00, 75, 75, 25, "BULKY"),

    "Inner tube":
        (0.30, 1.50, 25, 20, 10, "STANDARD"),

    "Engine oil":
        (0.90, 18.00, 25, 15, 10, "LIQUID"),

    "Automatic transmission fluid":
        (0.85, 4.50, 25, 15, 10, "LIQUID"),

    "Multipurpose grease":
        (0.25, 5.00, 15, 15, 18, "SEMI_SOLID"),

    "Radiator coolant":
        (1.00, 22.00, 25, 15, 10, "LIQUID"),

    "Hex bolt":
        (0.005, 0.20, 12, 3, 3, "STANDARD"),

    "Washer":
        (0.001, 0.03, 5, 5, 0.5, "STANDARD"),

    "Ball bearing":
        (0.03, 0.80, 12, 12, 5, "STANDARD"),

    "Silicone sealant":
        (0.05, 0.40, 25, 6, 6, "SEMI_SOLID"),

    "Threadlocker":
        (0.01, 0.30, 12, 6, 6, "LIQUID")
}


# 3. Generate physical product characteristics

def calculate_product_characteristics(product_name):

    # Identify the product family

    family = next(
        (
            name
            for name in PRODUCT_SPECIFICATIONS
            if product_name.startswith(name)
        ),
        None
    )

    if family is None:

        raise ValueError(
            f"No specifications for: {product_name}"
        )

    (
        min_weight,
        max_weight,
        length,
        width,
        height,
        handling_class
    ) = PRODUCT_SPECIFICATIONS[family]

    net_weight = rng.uniform(
        min_weight, max_weight
    )

    # Introduce variation in package dimensions

    length *= rng.uniform(0.90, 1.10)
    width *= rng.uniform(0.90, 1.10)
    height *= rng.uniform(0.90, 1.10)


    # A. Liquid products

    if family in (
        "Engine oil",
        "Automatic transmission fluid",
        "Radiator coolant"
    ):

        match = re.search(
            r"(\d+(?:\.\d+)?)L$",
            product_name
        )

        if match:

            litres = float(match.group(1))

            density = (
                1.05
                if family == "Radiator coolant"
                else 0.88
            )

            net_weight = litres * density

            # Increase packaging dimensions
            # according to container capacity.

            scale = litres ** (1 / 3)

            length = 22 * scale
            width = 11 * scale
            height = 8 * scale


    # B. Heavy steel bucket pins

    elif family == "Bucket pin":

        match = re.search(
            r"(\d+)\s*x\s*(\d+)mm",
            product_name
        )

        if match:

            diameter_mm = float(match.group(1))
            length_mm = float(match.group(2))

            radius_m = diameter_mm / 2000

            steel_volume = (
                math.pi
                * radius_m ** 2
                * (length_mm / 1000)
            )

            # Approximate steel density: kg/m3

            net_weight = steel_volume * 7850

            length = length_mm / 10 + 4

            width = diameter_mm / 10 + 3

            height = diameter_mm / 10 + 3


    # C. Hex bolts

    elif family == "Hex bolt":

        match = re.search(
            r"M(\d+)\s*x\s*(\d+)mm",
            product_name
        )

        if match:

            diameter_mm = float(match.group(1))

            length_mm = float(match.group(2))

            shaft_volume = (
                math.pi
                * (diameter_mm / 2000) ** 2
                * (length_mm / 1000)
            )

            # Approximate additional weight
            # for the bolt head.

            net_weight = (
                shaft_volume * 7850 * 1.20
            )

            length = length_mm / 10 + 1

            width = diameter_mm / 10 * 1.7

            height = diameter_mm / 10 * 1.5


    # D. Washers

    elif family == "Washer":

        match = re.search(
            r"M(\d+)$",
            product_name
        )

        if match:

            diameter_mm = float(match.group(1))

            outer_radius_m = (
                diameter_mm * 2 / 2000
            )

            inner_radius_m = (
                diameter_mm / 2000
            )

            thickness_m = (
                diameter_mm * 0.15 / 1000
            )

            steel_volume = (
                math.pi
                * (
                    outer_radius_m ** 2
                    - inner_radius_m ** 2
                )
                * thickness_m
            )

            net_weight = steel_volume * 7850

            length = diameter_mm * 2 / 10

            width = length

            height = thickness_m * 100


    # E. Grease products

    elif family == "Multipurpose grease":

        match = re.search(
            r"(\d+(?:\.\d+)?)(kg|g)$",
            product_name
        )

        if match:

            amount = float(match.group(1))

            unit = match.group(2)

            net_weight = (
                amount
                if unit == "kg"
                else amount / 1000
            )

            scale = net_weight ** (1 / 3)

            length = 12 * scale

            width = 12 * scale

            height = 12 * scale


    # F. Sealants and threadlocker

    elif family in (
        "Silicone sealant",
        "Threadlocker"
    ):

        match = re.search(
            r"(\d+)ml$",
            product_name
        )

        if match:

            millilitres = float(match.group(1))

            litres = millilitres / 1000

            net_weight = litres * (
                1.20
                if family == "Silicone sealant"
                else 1.05
            )

            scale = (millilitres / 100) ** (1 / 3)

            length = 16 * scale

            width = 5 * scale

            height = 5 * scale


    # G. Estimate packaging weight

    if family in ("Hex bolt", "Washer"):

        packaging_rate = rng.uniform(
            0.02, 0.05
        )

    elif handling_class == "HEAVY":

        packaging_rate = rng.uniform(
            0.03, 0.08
        )

    elif handling_class == "FRAGILE":

        packaging_rate = rng.uniform(
            0.15, 0.30
        )

    elif handling_class == "LIQUID":

        packaging_rate = rng.uniform(
            0.05, 0.12
        )

    else:

        packaging_rate = rng.uniform(
            0.05, 0.15
        )

    gross_weight = net_weight * (
        1 + packaging_rate
    )

    # Standardise dimensions before deriving volume

    length = round(length, 4)

    width = round(width, 4)

    height = round(height, 4)

    cubic_cm = length * width * height

    volume_m3 = cubic_cm / 1000000

    volumetric_weight = cubic_cm / 5000

    gross_weight = round(gross_weight, 6)

    volumetric_weight = round(
        volumetric_weight, 6
    )

    chargeable_weight = max(
        gross_weight,
        volumetric_weight
    )

    return {

        "product_family": family,

        "net_weight_kg": round(net_weight, 6),

        "gross_weight_kg": gross_weight,

        "package_length_cm": length,

        "package_width_cm": width,

        "package_height_cm": height,

        "package_volume_m3": round(
            volume_m3, 10
        ),

        "volumetric_weight_kg": (
            volumetric_weight
        ),

        "chargeable_weight_kg": (
            chargeable_weight
        ),

        "handling_class": handling_class
    }

# 4. Generate logistics parameters for every SKU

logistics_records = []

for product in products.to_dict("records"):

    characteristics = (
        calculate_product_characteristics(
            product["name"]
        )
    )

    logistics_records.append({

        "item_id": product["id"],

        **characteristics
    })


product_logistics = pd.DataFrame(
    logistics_records
)


# 5. Validate logistics parameters

assert len(product_logistics) == len(products)

assert product_logistics["item_id"].is_unique

assert set(
    product_logistics["item_id"]
) == set(products["id"])

positive_columns = [
    "net_weight_kg",
    "gross_weight_kg",
    "package_length_cm",
    "package_width_cm",
    "package_height_cm",
    "package_volume_m3",
    "volumetric_weight_kg",
    "chargeable_weight_kg"
]

for column in positive_columns:

    assert product_logistics[column].gt(0).all(), (
        f"Invalid values in {column}"
    )

assert (
    product_logistics["gross_weight_kg"]
    >= product_logistics["net_weight_kg"]
).all()

assert (
    product_logistics["chargeable_weight_kg"]
    >= product_logistics["gross_weight_kg"]
).all()

assert (
    product_logistics["chargeable_weight_kg"]
    >= product_logistics["volumetric_weight_kg"]
).all()

# Confirm dimensional weight calculation

expected_volumetric_weight = (
    product_logistics["package_length_cm"]
    * product_logistics["package_width_cm"]
    * product_logistics["package_height_cm"]
    / 5000
).round(6)

assert (
    expected_volumetric_weight
    == product_logistics["volumetric_weight_kg"]
).all()


# 6. Export product logistics parameters

parameters_dir = (
    RAW_DATA_DIR / "simulation_parameters"
)

parameters_dir.mkdir(
    parents=True,
    exist_ok=True
)

product_logistics.to_csv(
    parameters_dir
    / "product_logistics_parameters.csv",
    index=False
)


# 7. Display results

summary = products[
    ["id", "sku", "name"]
].merge(
    product_logistics,
    left_on="id",
    right_on="item_id",
    validate="one_to_one"
)

print(
    "\nProduct logistics parameters "
    "generated successfully."
)

print(f"\nProducts: {len(product_logistics)}")

print("\nHandling class distribution:")

print(
    product_logistics[
        "handling_class"
    ].value_counts()
)

print("\nAverage gross weight by product family:")

print(
    product_logistics.groupby(
        "product_family"
    )["gross_weight_kg"]
    .mean()
    .round(4)
    .sort_values(ascending=False)
)

print("\nFive heaviest products:")

print(
    summary.nlargest(
        5, "gross_weight_kg"
    )[
        [
            "name",
            "net_weight_kg",
            "gross_weight_kg"
        ]
    ].to_string(index=False)
)

print("\nFive lightest products:")

print(
    summary.nsmallest(
        5, "gross_weight_kg"
    )[
        [
            "name",
            "net_weight_kg",
            "gross_weight_kg"
        ]
    ].to_string(index=False)
)

print("\nProducts charged by volumetric weight:")

print(
    (
        product_logistics["volumetric_weight_kg"]
        > product_logistics["gross_weight_kg"]
    ).sum()
)

print(
    "\nAll product logistics "
    "validation checks passed."
)

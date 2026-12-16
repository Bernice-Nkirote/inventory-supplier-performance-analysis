import pandas as pd
from uuid import uuid5, NAMESPACE_DNS

from config import RAW_DATA_DIR, BASE_CURRENCY, NUM_WAREHOUSES


# Generate reproducible unique identifiers
def generate_id(value):
    return str(uuid5(NAMESPACE_DNS, f"tendaflow-simulation:{value}"))


# 1. Company
company_id = generate_id("company-001")

companies = pd.DataFrame([
    {
        "id": company_id,
        "name": "Meridian Spare Parts Distribution",
        "currency": BASE_CURRENCY
    }
])


# 2. Inventory categories
category_names = [
    "Motor Vehicle Electrical",
    "Motorcycle Electrical",
    "Engine Components",
    "Braking Systems",
    "Transmission Components",
    "Suspension Components",
    "Filters and Belts",
    "Heavy Equipment Parts",
    "Tyres and Tubes",
    "Lubricants and Fluids",
    "Fasteners and Bearings",
    "Adhesives and Sealants"
]

inventory_categories = pd.DataFrame([
    {
        "id": generate_id(f"category-{i}"),
        "company_id": company_id,
        "name": name
    }
    for i, name in enumerate(category_names, start=1)
])


# 3. Units of measure
unit_definitions = [
    ("PCS", "Pieces"),
    ("BTL", "Bottles"),
    ("PK", "Packs"),
    ("SET", "Sets"),
    ("LTR", "Litres")
]

units_of_measure = pd.DataFrame([
    {
        "id": generate_id(f"uom-{code}"),
        "company_id": company_id,
        "code": code,
        "name": name
    }
    for code, name in unit_definitions
])


# 4. Warehouses
warehouse_names = [
    "Nairobi Central Warehouse",
    "Nakuru Distribution Centre",
    "Mombasa Distribution Centre"
]

warehouses = pd.DataFrame([
    {
        "id": generate_id(f"warehouse-{i}"),
        "company_id": company_id,
        "code": f"WH-{i:03d}",
        "name": name
    }
    for i, name in enumerate(
        warehouse_names[:NUM_WAREHOUSES], start=1
    )
])

# 5. Product catalogue

from config import NUM_PRODUCTS

# Fictional manufacturers for the simulation
manufacturers = [
    "Meridian Components",
    "Axion Parts",
    "Nexora Automotive",
    "Vertex Components",
    "Atlas Spares",
    "PrimeMotion",
    "TorqueLine",
    "Vector Automotive"
]

# Product families: category, product, specifications, unit, batch tracking
product_templates = [
    (
        "Motor Vehicle Electrical",
        "Headlight bulb",
        [f"{v}V {w}W" for v in [12, 24]
         for w in [35, 55, 60, 70, 75]],
        "PCS", False
    ),
    (
        "Motor Vehicle Electrical",
        "Ignition coil",
        [f"Type IC-{i:03d}" for i in range(1, 31)],
        "PCS", False
    ),
    (
        "Motorcycle Electrical",
        "Ignition switch",
        [f"Type IS-{i:03d}" for i in range(1, 31)],
        "PCS", False
    ),
    (
        "Motorcycle Electrical",
        "Side mirror",
        [f"{size}mm {side}" for size in [8, 10]
         for side in ["Left", "Right"]],
        "PCS", False
    ),
    (
        "Engine Components",
        "Spark plug",
        [f"Type SP-{i:03d}" for i in range(1, 31)],
        "PCS", False
    ),
    (
        "Engine Components",
        "Piston ring set",
        [f"{size}mm" for size in range(50, 101)],
        "SET", False
    ),
    (
        "Braking Systems",
        "Brake pad set",
        [f"Type BP-{i:03d}" for i in range(1, 41)],
        "SET", False
    ),
    (
        "Braking Systems",
        "Brake shoe set",
        [f"{size}mm" for size in range(100, 251, 10)],
        "SET", False
    ),
    (
        "Transmission Components",
        "Motorcycle chain",
        [f"{pitch} - {links} links"
         for pitch in [420, 428, 520]
         for links in range(100, 141, 2)],
        "PCS", False
    ),
    (
        "Transmission Components",
        "Clutch plate set",
        [f"Type CP-{i:03d}" for i in range(1, 31)],
        "SET", False
    ),
    (
        "Suspension Components",
        "Shock absorber",
        [f"{size}mm" for size in range(250, 601, 10)],
        "PCS", False
    ),
    (
        "Filters and Belts",
        "Oil filter",
        [f"Type OF-{i:03d}" for i in range(1, 41)],
        "PCS", True
    ),
    (
        "Filters and Belts",
        "Fan belt",
        [f"{width} x {length}mm"
         for width in [10, 13, 17]
         for length in range(600, 1501, 50)],
        "PCS", False
    ),
    (
        "Heavy Equipment Parts",
        "Pressure sensor",
        [f"{pressure} bar"
         for pressure in [10, 25, 50, 100, 250, 400]],
        "PCS", False
    ),
    (
        "Heavy Equipment Parts",
        "Temperature sensor",
        [f"Type TS-{i:03d}" for i in range(1, 21)],
        "PCS", False
    ),
    (
        "Heavy Equipment Parts",
        "Hydraulic oil filter",
        [f"Type HF-{i:03d}" for i in range(1, 31)],
        "PCS", True
    ),
    (
        "Heavy Equipment Parts",
        "Fuel filter",
        [f"Type FF-{i:03d}" for i in range(1, 21)],
        "PCS", True
    ),
    (
        "Heavy Equipment Parts",
        "Bucket pin",
        [f"{diameter} x {length}mm"
         for diameter in [40, 50, 60, 70, 80]
         for length in [250, 300, 350, 400]],
        "PCS", False
    ),
    (
        "Heavy Equipment Parts",
        "Tooth adapter",
        [f"Type TA-{i:03d}" for i in range(1, 21)],
        "PCS", False
    ),
    (
        "Tyres and Tubes",
        "Motorcycle tyre",
        ["2.75-17", "3.00-17", "2.75-18",
         "3.00-18", "90/90-17", "100/90-18"],
        "PCS", True
    ),
    (
        "Tyres and Tubes",
        "Motor vehicle tyre",
        ["175/65R14", "185/65R15", "195/65R15",
         "205/55R16", "215/60R16", "225/45R17",
         "265/65R17"],
        "PCS", True
    ),
    (
        "Tyres and Tubes",
        "Inner tube",
        ["2.75-17", "3.00-17", "2.75-18",
         "3.00-18", "7.50-16"],
        "PCS", True
    ),
    (
        "Lubricants and Fluids",
        "Engine oil",
        [f"{grade} {size}L"
         for grade in ["5W-30", "10W-40",
                       "15W-40", "20W-50"]
         for size in [1, 4, 5, 20]],
        "BTL", True
    ),
    (
        "Lubricants and Fluids",
        "Automatic transmission fluid",
        [f"{grade} {size}L"
         for grade in ["Type A", "Dexron III",
                       "Dexron VI"]
         for size in [1, 4, 5]],
        "BTL", True
    ),
    (
        "Lubricants and Fluids",
        "Multipurpose grease",
        ["250g", "500g", "1kg", "5kg"],
        "PK", True
    ),
    (
        "Lubricants and Fluids",
        "Radiator coolant",
        ["1L", "2L", "5L", "20L"],
        "BTL", True
    ),
    (
        "Fasteners and Bearings",
        "Hex bolt",
        [f"M{diameter} x {length}mm"
         for diameter in [6, 8, 10, 12, 14, 16]
         for length in range(20, 101, 10)],
        "PCS", False
    ),
    (
        "Fasteners and Bearings",
        "Washer",
        [f"M{size}" for size in range(4, 25)],
        "PCS", False
    ),
    (
        "Fasteners and Bearings",
        "Ball bearing",
        [f"{series}{size:02d}-2RS"
         for series in [60, 62, 63]
         for size in range(0, 10)],
        "PCS", False
    ),
    (
        "Adhesives and Sealants",
        "Silicone sealant",
        [f"{colour} {size}ml"
         for colour in ["Black", "Red", "Clear"]
         for size in [50, 85, 100, 300]],
        "PCS", True
    ),
    (
        "Adhesives and Sealants",
        "Threadlocker",
        [f"{strength} {size}ml"
         for strength in ["Low", "Medium", "High"]
         for size in [10, 50, 250]],
        "BTL", True
    )
]


# Map category names and unit codes to their database IDs
category_lookup = inventory_categories.set_index(
    "name"
)["id"].to_dict()

uom_lookup = units_of_measure.set_index(
    "code"
)["id"].to_dict()


# Build candidate SKUs for each product family
from collections import deque

product_pools = []

for category, product, specs, unit, batch in product_templates:

    pool = deque()

    for spec in specs:
        for manufacturer in manufacturers:

            pool.append({
                "category": category,
                "product": product,
                "specification": spec,
                "manufacturer": manufacturer,
                "unit": unit,
                "batch_tracking": batch
            })

    product_pools.append(pool)


# Select products across families, rather than filling
# the catalogue with only one product type
product_records = []

while len(product_records) < NUM_PRODUCTS:

    if not any(product_pools):
        raise ValueError("Not enough unique product variants.")

    for pool in product_pools:

        if not pool:
            continue

        if len(product_records) >= NUM_PRODUCTS:
            break

        product = pool.popleft()

        i = len(product_records) + 1
        sku = f"SKU-{i:05d}"

        product_records.append({
            "id": generate_id(f"product-{sku}"),
            "company_id": company_id,
            "sku": sku,
            "name": (
                f"{product['product']} "
                f"{product['specification']}"
            ),
            "category_id": category_lookup[
                product["category"]
            ],
            "base_uom_id": uom_lookup[
                product["unit"]
            ],
            "preferred_supplier_id": None,
            "manufacturer": product["manufacturer"],
            "manufacturer_part_number": f"MPN-{i:05d}",
            "batch_tracking_enabled": product[
                "batch_tracking"
            ],
            "is_active": True
        })


catalogue_items = pd.DataFrame(product_records)


# Basic data validation
assert len(catalogue_items) == NUM_PRODUCTS
assert catalogue_items["id"].is_unique
assert catalogue_items["sku"].is_unique

assert catalogue_items["category_id"].isin(
    inventory_categories["id"]
).all()

assert catalogue_items["base_uom_id"].isin(
    units_of_measure["id"]
).all()

# 6. Supplier master data

import random
from config import NUM_SUPPLIERS, RANDOM_SEED

supplier_rng = random.Random(RANDOM_SEED)

local_supplier_count = int(NUM_SUPPLIERS * 0.80)

# Generate realistic fictional supplier names

local_prefixes = [
    "Kifaru",
    "Apex",
    "Eastgate",
    "Riftline",
    "Summit",
    "Coastline",
    "Prime",
    "Jitegemea",
    "Vertex",
    "Equator",
    "Metro",
    "Pioneer",
    "Highland",
    "Savanna",
    "Acacia"
]

local_suffixes = [
    "Automotive Supplies",
    "Motor Components",
    "Engineering Supplies",
    "Industrial Parts",
    "Mechanical Supplies",
    "Auto Parts Distribution",
    "Spare Parts Traders",
    "Technical Components",
    "Motor Spares",
    "Equipment Supplies"
]

international_prefixes = [
    "Longwei",
    "Hailong",
    "Jinrui",
    "Tianhua",
    "Dongyuan",
    "Hengxin",
    "Yongtai",
    "Huasheng",
    "Xingda",
    "Jinhai"
]

international_suffixes = [
    "Machinery Components",
    "Industrial Parts",
    "Engineering Components",
    "Equipment Manufacturing",
    "Mechanical Products",
    "Precision Components"
]


def generate_supplier_name(index, is_local):

    if is_local:

        prefixes = local_prefixes
        suffixes = local_suffixes

    else:

        prefixes = international_prefixes
        suffixes = international_suffixes

    prefix = prefixes[index % len(prefixes)]

    suffix = suffixes[
        (index // len(prefixes)) % len(suffixes)
    ]

    name = f"{prefix} {suffix}"

    return name


supplier_records = []

for i in range(1, NUM_SUPPLIERS + 1):

    is_local = i <= local_supplier_count

    if is_local:
        country = "KE"
        currency = "KES"
        payment_terms = supplier_rng.choices(
            [0, 7, 14, 30],
            weights=[60, 10, 10, 20],
            k=1
        )[0]

        name = generate_supplier_name(
            i - 1,
            is_local=True
        )

    else:
        country = "CN"
        currency = "USD"
        payment_terms = supplier_rng.choices(
            [0, 30, 60],
            weights=[70, 20, 10],
            k=1
        )[0]

        name = generate_supplier_name(
            i - local_supplier_count - 1,
            is_local=False
        )

    supplier_records.append({
        "id": generate_id(f"supplier-{i}"),
        "company_id": company_id,
        "name": name,
        "currency": currency,
        "payment_terms_days": payment_terms,
        "country_code": country,
        "is_active": True
    })

suppliers = pd.DataFrame(supplier_records)

# Validate supplier data
assert len(suppliers) == NUM_SUPPLIERS
assert suppliers["id"].is_unique
assert suppliers["name"].is_unique
assert suppliers["payment_terms_days"].ge(0).all()

# 7. Customer master data

from config import NUM_CUSTOMERS

customer_rng = random.Random(RANDOM_SEED + 1)

customer_types = [
    "MECHANIC",
    "GARAGE",
    "INDIVIDUAL",
    "RETAILER"
]

customer_weights = [40, 30, 20, 10]

customer_records = []

for i in range(1, NUM_CUSTOMERS + 1):

    customer_type = customer_rng.choices(
        customer_types,
        weights=customer_weights,
        k=1
    )[0]

    customer_records.append({
        "id": generate_id(f"customer-{i}"),
        "company_id": company_id,
        "name": f"{customer_type.title()} {i:05d}",
        "customer_type": customer_type
    })

customers = pd.DataFrame(customer_records)

# Validate customer data
assert len(customers) == NUM_CUSTOMERS
assert customers["id"].is_unique
assert customers["customer_type"].isin(
    customer_types
).all()


# Export master data
def export_table(dataframe, table_name):
    file_path = RAW_DATA_DIR / f"{table_name}.csv"
    dataframe.to_csv(file_path, index=False)

    print(f"{table_name}: {len(dataframe)} records generated")


if __name__ == "__main__":

    export_table(companies, "companies")

    export_table(
        inventory_categories,
        "inventory_categories"
    )

    export_table(
        units_of_measure,
        "units_of_measure"
    )

    export_table(warehouses, "warehouses")
    export_table(catalogue_items, "catalogue_items")
    export_table(suppliers, "suppliers")
    export_table(customers, "customers")

    print("\nMaster data generated successfully.")

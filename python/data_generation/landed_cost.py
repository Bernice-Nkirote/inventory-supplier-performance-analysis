from decimal import Decimal

from replenishment import money


# 1. Synthetic transportation rates in KES

FREIGHT_RATES = {

    "LOCAL": {
        "rate": 25,
        "minimum_charge": 300
    },

    "EXPRESS_COURIER": {
        "rate": 1200,
        "minimum_charge": 4500
    },

    "AIR_FREIGHT": {
        "rate": 650,
        "minimum_charge": 8000
    },

    "SEA_FREIGHT": {
        "rate": 25000,
        "minimum_charge": 15000
    }
}


# Illustrative acquisition cost assumptions.
# These are not official Kenyan customs rates.

IMPORT_COST_ASSUMPTIONS = {

    "insurance_rate": 0.005,

    "minimum_insurance": 300,

    "import_duty_rate": 0.25,

    "other_import_levies_rate": 0.04,

    "clearance_agent_fee": 3500,

    "handling_fee": 1500,

    "minimum_domestic_transport": 1000,

    "domestic_transport_rate_per_kg": 25,

    "daily_storage_fee": 500,

    "free_storage_days": 3
}


def decimal_value(value):

    return Decimal(str(value))

# 2. Calculate shipment freight charges

def calculate_freight(
    shipping_method,
    gross_weight_kg,
    volume_m3
):

    if shipping_method not in FREIGHT_RATES:

        raise ValueError(
            f"Unknown shipping method: "
            f"{shipping_method}"
        )

    weight = decimal_value(gross_weight_kg)

    volume = decimal_value(volume_m3)

    assert weight > 0
    assert volume > 0

    rates = FREIGHT_RATES[shipping_method]

    rate = decimal_value(rates["rate"])

    minimum_charge = decimal_value(
        rates["minimum_charge"]
    )

    # Convert cubic metres to volumetric weight.
    # Equivalent to dividing cubic centimetres
    # by 5000.

    volumetric_weight = volume * 200

    if shipping_method == "LOCAL":

        chargeable_quantity = weight

        charging_unit = "KG"

    elif shipping_method in (
        "EXPRESS_COURIER",
        "AIR_FREIGHT"
    ):

        chargeable_quantity = max(
            weight,
            volumetric_weight
        )

        charging_unit = "KG"

    else:

        # Sea freight weight or measurement rule.
        # Compare metric tonnes against cubic metres.

        weight_tonnes = weight / 1000

        chargeable_quantity = max(
            weight_tonnes,
            volume
        )

        charging_unit = "W_M"

    freight_cost = max(
        minimum_charge,
        chargeable_quantity * rate
    )

    return {

        "gross_weight_kg": weight,

        "shipment_volume_m3": volume,

        "volumetric_weight_kg": (
            volumetric_weight
        ),

        "chargeable_quantity": (
            chargeable_quantity
        ),

        "charging_unit": charging_unit,

        "freight_cost_kes": money(
            freight_cost, "0.01"
        )
    }

# 3. Calculate total landed acquisition cost

def calculate_landed_cost(
    quantity,
    unit_purchase_price,
    currency_code,
    exchange_rate,
    country_code,
    shipping_method,
    product_logistics,
    customs_delay_days=0,
    discount_pct=0
):

    # Validate purchasing information

    assert quantity > 0

    assert int(quantity) == quantity

    assert unit_purchase_price > 0

    assert exchange_rate > 0

    assert customs_delay_days >= 0

    assert 0 <= discount_pct < 100

    if country_code == "KE":

        assert shipping_method == "LOCAL"
        assert currency_code == "KES"
        assert exchange_rate == 1
        assert customs_delay_days == 0

    elif country_code == "CN":

        assert shipping_method != "LOCAL"
        assert currency_code == "USD"

    else:

        raise ValueError(
            f"Unsupported country: {country_code}"
        )

    quantity = int(quantity)

    unit_price = decimal_value(
        unit_purchase_price
    )

    exchange_rate = decimal_value(
        exchange_rate
    )

    discount_rate = (
        decimal_value(discount_pct) / 100
    )


    # A. Calculate the supplier purchase value

    gross_product_value = (
        unit_price
        * quantity
        * exchange_rate
    )

    discount_value = (
        gross_product_value * discount_rate
    )

    product_value = money(
        gross_product_value - discount_value,
        "0.01"
    )


    # B. Calculate shipment characteristics

    shipment_weight = (
        decimal_value(
            product_logistics["gross_weight_kg"]
        )
        * quantity
    )

    shipment_volume = (
        decimal_value(
            product_logistics["package_volume_m3"]
        )
        * quantity
    )

    freight = calculate_freight(
        shipping_method=shipping_method,
        gross_weight_kg=shipment_weight,
        volume_m3=shipment_volume
    )

    freight_cost = freight["freight_cost_kes"]


    # C. Initialise acquisition costs

    insurance = Decimal("0")

    import_duty = Decimal("0")

    other_import_levies = Decimal("0")

    clearance_fee = Decimal("0")

    handling_fee = Decimal("0")

    domestic_transport = Decimal("0")

    storage_cost = Decimal("0")

    customs_value = Decimal("0")


    # D. Local purchasing costs

    if country_code == "KE":

        handling_fee = money(
            max(
                Decimal("50"),
                shipment_weight * Decimal("2")
            ),
            "0.01"
        )


    # E. International purchasing costs

    else:

        assumptions = IMPORT_COST_ASSUMPTIONS

        insurance = money(
            max(
                decimal_value(
                    assumptions["minimum_insurance"]
                ),
                product_value * decimal_value(
                    assumptions["insurance_rate"]
                )
            ),
            "0.01"
        )

        # Illustrative CIF customs value

        customs_value = (
            product_value
            + freight_cost
            + insurance
        )

        import_duty = money(
            customs_value * decimal_value(
                assumptions["import_duty_rate"]
            ),
            "0.01"
        )

        other_import_levies = money(
            customs_value * decimal_value(
                assumptions["other_import_levies_rate"]
            ),
            "0.01"
        )

        clearance_fee = decimal_value(
            assumptions["clearance_agent_fee"]
        )

        handling_fee = decimal_value(
            assumptions["handling_fee"]
        )

        domestic_transport = money(
            max(
                decimal_value(
                    assumptions[
                        "minimum_domestic_transport"
                    ]
                ),
                shipment_weight * decimal_value(
                    assumptions[
                        "domestic_transport_rate_per_kg"
                    ]
                )
            ),
            "0.01"
        )

        # Additional storage caused by clearance delays

        chargeable_storage_days = max(
            0,
            customs_delay_days
            - assumptions["free_storage_days"]
        )

        storage_cost = money(
            chargeable_storage_days
            * decimal_value(
                assumptions["daily_storage_fee"]
            ),
            "0.01"
        )


    # F. Calculate total acquisition cost

    normal_acquisition_cost = (
        product_value
        + freight_cost
        + insurance
        + import_duty
        + other_import_levies
        + clearance_fee
        + handling_fee
        + domestic_transport
    )

    total_landed_cost = (
        normal_acquisition_cost
        + storage_cost
    )

    landed_unit_cost = money(
        total_landed_cost / quantity
    )

    inventory_unit_cost = money(
        normal_acquisition_cost / quantity
    )

    additional_cost = (
        total_landed_cost - product_value
    )

    acquisition_markup_pct = money(
        additional_cost / product_value * 100,
        "0.01"
    )


    # G. Validate cost calculations

    assert total_landed_cost >= product_value

    assert landed_unit_cost > 0

    assert inventory_unit_cost > 0

    assert (
        total_landed_cost
        - normal_acquisition_cost
        == storage_cost
    )

    # Allow rounding to four decimal places
    # in the reported landed unit cost.

    assert abs(
        landed_unit_cost * quantity
        - total_landed_cost
    ) <= Decimal("0.00005") * quantity


    # H. Return the complete cost breakdown

    return {

        "quantity": quantity,

        "country_code": country_code,

        "currency_code": currency_code,

        "exchange_rate": exchange_rate,

        "shipping_method": shipping_method,

        "unit_purchase_price": unit_price,

        "discount_pct": discount_pct,

        "discount_value_kes": money(
            discount_value, "0.01"
        ),

        "product_value_kes": product_value,

        "gross_weight_kg": shipment_weight,

        "shipment_volume_m3": shipment_volume,

        "chargeable_quantity": freight[
            "chargeable_quantity"
        ],

        "charging_unit": freight[
            "charging_unit"
        ],

        "freight_cost_kes": freight_cost,

        "insurance_kes": insurance,

        "customs_value_kes": customs_value,

        "import_duty_kes": import_duty,

        "other_import_levies_kes": (
            other_import_levies
        ),

        "clearance_fee_kes": clearance_fee,

        "handling_fee_kes": handling_fee,

        "domestic_transport_kes": (
            domestic_transport
        ),

        "storage_cost_kes": storage_cost,

        "inventory_acquisition_cost_kes": (
            normal_acquisition_cost
        ),

        "inventory_unit_cost_kes": (
            inventory_unit_cost
        ),

        "total_landed_cost_kes": (
            total_landed_cost
        ),

        "landed_unit_cost_kes": (
            landed_unit_cost
        ),

        "acquisition_markup_pct": (
            acquisition_markup_pct
        )
    }

if __name__ == "__main__":

    import pandas as pd

    # Illustrative pressure sensor specifications

    product = {

        "gross_weight_kg": 0.25,

        "package_volume_m3": 0.000576
    }

    comparison_records = []

    quantities = [
        1, 2, 5, 10, 20, 50, 100
    ]

    for quantity in quantities:

        local = calculate_landed_cost(
            quantity=quantity,
            unit_purchase_price=8500,
            currency_code="KES",
            exchange_rate=1,
            country_code="KE",
            shipping_method="LOCAL",
            product_logistics=product
        )

        international = calculate_landed_cost(
            quantity=quantity,
            unit_purchase_price=35,
            currency_code="USD",
            exchange_rate=130,
            country_code="CN",
            shipping_method="EXPRESS_COURIER",
            product_logistics=product
        )

        local_unit_cost = local[
            "landed_unit_cost_kes"
        ]

        import_unit_cost = international[
            "landed_unit_cost_kes"
        ]

        comparison_records.append({

            "quantity": quantity,

            "local_unit_cost_kes": float(
                local_unit_cost
            ),

            "import_unit_cost_kes": float(
                import_unit_cost
            ),

            "cheaper_option": (
                "LOCAL"
                if local_unit_cost <= import_unit_cost
                else "INTERNATIONAL"
            )
        })

    comparison = pd.DataFrame(
        comparison_records
    )

    print("\nLANDED COST COMPARISON")

    print(
        comparison.round(2).to_string(
            index=False
        )
    )


    # Test economies of scale

    assert (
        comparison.iloc[-1]["import_unit_cost_kes"]
        < comparison.iloc[0]["import_unit_cost_kes"]
    )

    print("\nEconomies of scale test passed.")


    # Test customs delay-related costs

    normal_shipment = calculate_landed_cost(
        quantity=10,
        unit_purchase_price=35,
        currency_code="USD",
        exchange_rate=130,
        country_code="CN",
        shipping_method="EXPRESS_COURIER",
        product_logistics=product,
        customs_delay_days=0
    )

    delayed_shipment = calculate_landed_cost(
        quantity=10,
        unit_purchase_price=35,
        currency_code="USD",
        exchange_rate=130,
        country_code="CN",
        shipping_method="EXPRESS_COURIER",
        product_logistics=product,
        customs_delay_days=10
    )

    assert delayed_shipment[
        "storage_cost_kes"
    ] == Decimal("3500")

    assert (
        delayed_shipment["total_landed_cost_kes"]
        - normal_shipment["total_landed_cost_kes"]
        == Decimal("3500")
    )

    assert (
        delayed_shipment[
            "inventory_acquisition_cost_kes"
        ]
        == normal_shipment[
            "inventory_acquisition_cost_kes"
        ]
    )

    print("Customs delay cost test passed.")


    # Test quantity discounts

    discounted_shipment = calculate_landed_cost(
        quantity=10,
        unit_purchase_price=35,
        currency_code="USD",
        exchange_rate=130,
        country_code="CN",
        shipping_method="EXPRESS_COURIER",
        product_logistics=product,
        discount_pct=5
    )

    assert (
        discounted_shipment["total_landed_cost_kes"]
        < normal_shipment["total_landed_cost_kes"]
    )

    print("Quantity discount test passed.")


    # Compare shipping methods

    print("\nSHIPPING METHOD COMPARISON")

    for method in (
        "EXPRESS_COURIER",
        "AIR_FREIGHT",
        "SEA_FREIGHT"
    ):

        result = calculate_landed_cost(
            quantity=100,
            unit_purchase_price=35,
            currency_code="USD",
            exchange_rate=130,
            country_code="CN",
            shipping_method=method,
            product_logistics=product
        )

        print(
            f"{method}: "
            f"Freight KES "
            f"{result['freight_cost_kes']:,.2f}, "
            f"Landed unit cost KES "
            f"{result['landed_unit_cost_kes']:,.2f}"
        )

    print(
        "\nAll landed cost validation checks passed."
    )

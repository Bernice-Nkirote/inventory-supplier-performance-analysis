import math

from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid5, NAMESPACE_DNS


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


# 1. Determine whether additional stock is required

def calculate_purchase_quantity(
    policy_type,
    on_hand,
    on_order,
    outstanding_demand,
    moq,
    expected_daily_demand,
    reorder_level=None,
    desired_reorder_quantity=None
):

    # Stock position includes incoming purchase orders
    # and outstanding customer commitments.

    inventory_position = (
        on_hand
        + on_order
        - outstanding_demand
    )

    moq = math.ceil(moq)

    # A. Reorder point purchasing

    if policy_type == "ROP":

        if inventory_position <= reorder_level:

            quantity = max(
                moq,
                desired_reorder_quantity,
                reorder_level
                - inventory_position
                + 1
            )

            return math.ceil(quantity)

    # B. Depletion purchasing

    elif policy_type == "DEPLETION":

        if inventory_position <= 0:

            quantity = max(
                moq,
                math.ceil(expected_daily_demand * 7),
                1 - inventory_position
            )

            return math.ceil(quantity)

    # C. Buy-to-order purchasing

    elif policy_type == "BUY_TO_ORDER":

        shortage = (
            outstanding_demand
            - on_hand
            - on_order
        )

        if shortage > 0:

            return math.ceil(
                max(moq, shortage)
            )

    else:

        raise ValueError(
            f"Unknown purchasing policy: {policy_type}"
        )

    return 0


# 2. Create a replenishment purchase order

def create_purchase_order(
    order_number,
    company_id,
    product,
    warehouse_id,
    source,
    quantity,
    order_date,
    purchase_reason
):

    po_id = generate_id(
        f"replenishment-po-{order_number}"
    )

    po_item_id = generate_id(
        f"replenishment-po-item-{order_number}"
    )

    unit_price = money(
        source["unit_purchase_price"]
    )

    currency = source["currency_code"]

    exchange_rate = (
        130.0 if currency == "USD"
        else 1.0
    )

    inbound_cost_rate = (
        Decimal("0.12")
        if currency == "USD"
        else Decimal("0.02")
    )

    landed_unit_cost = money(
        unit_price
        * Decimal(str(exchange_rate))
        * (1 + inbound_cost_rate)
    )

    standard_lead_time = int(
        source["standard_lead_time_days"]
    )

    expected_delivery_date = (
        order_date
        + timedelta(days=standard_lead_time)
    )

    # Replenishment is evaluated after daily sales.
    # Same-day orders therefore arrive the next day
    # in this simplified daily simulation.

    scheduled_receipt_date = (
        order_date
        + timedelta(
            days=max(1, standard_lead_time)
        )
    )

    total_price = money(
        unit_price * quantity
    )

    purchase_order = {
        "id": po_id,
        "company_id": company_id,
        "supplier_id": source["supplier_id"],
        "warehouse_id": warehouse_id,
        "po_number": (
            f"PO-REP-{order_number:06d}"
        ),
        "issued_at": (
            f"{order_date}T18:00:00+03:00"
        ),
        "expected_delivery_date": (
            expected_delivery_date
        ),
        "supplier_proposed_delivery_date": None,
        "agreed_delivery_date": (
            scheduled_receipt_date
        ),
        "currency": currency,
        "exchange_rate": exchange_rate,
        "total_amount": total_price,
        "status": "OPEN",
        "purchase_reason": purchase_reason,
        "transport_responsibility": "BUYER"
    }

    purchase_order_item = {
        "id": po_item_id,
        "company_id": company_id,
        "purchase_order_id": po_id,
        "catalogue_item_id": product["id"],
        "request_id": None,
        "item_name": product["name"],
        "quantity": quantity,
        "unit_price": unit_price,
        "total_price": total_price
    }

    scheduled_delivery = {
        "purchase_order_id": po_id,
        "purchase_order_item_id": po_item_id,
        "supplier_id": source["supplier_id"],
        "item_id": product["id"],
        "warehouse_id": warehouse_id,
        "quantity": quantity,
        "landed_unit_cost_kes": landed_unit_cost,
        "scheduled_receipt_date": (
            scheduled_receipt_date
        )
    }

    return (
        purchase_order,
        purchase_order_item,
        scheduled_delivery
    )

if __name__ == "__main__":

    # Test 1: ROP reached

    assert calculate_purchase_quantity(
        policy_type="ROP",
        on_hand=20,
        on_order=0,
        outstanding_demand=0,
        moq=10,
        expected_daily_demand=5,
        reorder_level=30,
        desired_reorder_quantity=100
    ) == 100

    # Test 2: Existing purchase order prevents
    # unnecessary replenishment

    assert calculate_purchase_quantity(
        policy_type="ROP",
        on_hand=20,
        on_order=50,
        outstanding_demand=10,
        moq=10,
        expected_daily_demand=5,
        reorder_level=30,
        desired_reorder_quantity=100
    ) == 0

    # Test 3: Depletion purchasing

    assert calculate_purchase_quantity(
        policy_type="DEPLETION",
        on_hand=0,
        on_order=0,
        outstanding_demand=0,
        moq=5,
        expected_daily_demand=2
    ) == 14

    # Test 4: Buy-to-order purchasing

    assert calculate_purchase_quantity(
        policy_type="BUY_TO_ORDER",
        on_hand=0,
        on_order=0,
        outstanding_demand=3,
        moq=5,
        expected_daily_demand=0.1
    ) == 5

    # Test 5: No customer demand

    assert calculate_purchase_quantity(
        policy_type="BUY_TO_ORDER",
        on_hand=0,
        on_order=0,
        outstanding_demand=0,
        moq=5,
        expected_daily_demand=0.1
    ) == 0

    print("ROP purchasing test passed.")
    print("Duplicate purchasing prevention test passed.")
    print("Depletion purchasing test passed.")
    print("Buy-to-order purchasing test passed.")
    print("No-demand purchasing test passed.")

    print("\nAll replenishment decision tests passed.")

from datetime import date

from replenishment import generate_id


# 1. Process an incoming supplier delivery

def receive_purchase_order(
    scheduled_delivery,
    purchase_order,
    company_id,
    receipt_date,
    receipt_number
):

    # Retrieve purchase order information

    po_id = scheduled_delivery["purchase_order_id"]

    po_item_id = scheduled_delivery[
        "purchase_order_item_id"
    ]

    item_id = scheduled_delivery["item_id"]

    warehouse_id = scheduled_delivery["warehouse_id"]

    quantity = int(scheduled_delivery["quantity"])

    landed_unit_cost = scheduled_delivery[
        "landed_unit_cost_kes"
    ]

    # Validate delivery eligibility

    assert purchase_order["id"] == po_id

    assert purchase_order["status"] == "OPEN"

    assert purchase_order["company_id"] == company_id

    assert purchase_order["supplier_id"] == (
        scheduled_delivery["supplier_id"]
    )

    assert purchase_order["warehouse_id"] == warehouse_id

    assert quantity > 0

    assert landed_unit_cost > 0

    assert receipt_date >= scheduled_delivery[
        "scheduled_receipt_date"
    ]

    # Generate linked transaction IDs

    delivery_id = generate_id(
        f"delivery-{po_id}"
    )

    delivery_item_id = generate_id(
        f"delivery-item-{po_item_id}"
    )

    batch_id = generate_id(
        f"batch-{delivery_item_id}"
    )

    movement_id = generate_id(
        f"movement-{delivery_item_id}"
    )

    received_at = (
        f"{receipt_date}T07:00:00+03:00"
    )

    # 2. Create goods receipt

    goods_receipt = {
        "id": delivery_id,
        "company_id": company_id,
        "purchase_order_id": po_id,
        "grn_number": (
            f"GRN-REP-{receipt_number:06d}"
        ),
        "warehouse_id": warehouse_id,
        "received_at": received_at
    }

    # 3. Record inspection results
    # All quantities are accepted at this stage.

    receipt_item = {
        "id": delivery_item_id,
        "company_id": company_id,
        "delivery_id": delivery_id,
        "purchase_order_item_id": po_item_id,
        "catalogue_item_id": item_id,
        "quantity_received": quantity,
        "quantity_accepted": quantity,
        "quantity_rejected": 0,
        "quantity_damaged": 0,
        "exception_reason": None
    }

    # 4. Create the inventory batch

    product_batch = {
        "id": batch_id,
        "item_id": item_id,
        "delivery_item_id": delivery_item_id,
        "batch_reference": (
            f"BAT-REP-{receipt_number:06d}"
        ),
        "manufacturer_batch_number": None,
        "quantity_accepted": quantity,
        "landed_unit_cost_kes": landed_unit_cost,
        "expiry_date": None
    }

    # 5. Create incoming stock movement

    stock_movement = {
        "id": movement_id,
        "company_id": company_id,
        "item_id": item_id,
        "warehouse_id": warehouse_id,
        "batch_id": batch_id,
        "movement_type": "GOODS_RECEIPT",
        "quantity_base": quantity,
        "source_transaction_type": (
            "PURCHASE_ORDER_DELIVERY_ITEM"
        ),
        "source_line_id": delivery_item_id,
        "posting_key": (
            f"RECEIPT-{delivery_item_id}"
        ),
        "effective_date": receipt_date,
        "posted_at": received_at
    }

    # 6. Prepare the batch for FIFO allocation

    inventory_batch = {
        "batch_id": batch_id,
        "quantity": quantity,
        "unit_cost_kes": landed_unit_cost
    }

    # 7. Validate quantities

    assert (
        receipt_item["quantity_received"]
        == receipt_item["quantity_accepted"]
        + receipt_item["quantity_rejected"]
        + receipt_item["quantity_damaged"]
    )

    assert (
        receipt_item["quantity_accepted"]
        == product_batch["quantity_accepted"]
        == stock_movement["quantity_base"]
        == inventory_batch["quantity"]
    )

    # 8. Complete the purchase order

    purchase_order["status"] = "COMPLETE"

    return (
        goods_receipt,
        receipt_item,
        product_batch,
        stock_movement,
        inventory_batch
    )
if __name__ == "__main__":

    from replenishment import create_purchase_order
    from decimal import Decimal

    # Prepare a sample product

    product = {
        "id": "TEST-ITEM-001",
        "name": "Fuel filter"
    }

    # Prepare a sample supplier quotation

    source = {
        "supplier_id": "TEST-SUPPLIER-001",
        "unit_purchase_price": 2000,
        "currency_code": "KES",
        "standard_lead_time_days": 2
    }

    # Create a purchase order

    po, po_item, scheduled = create_purchase_order(
        order_number=1,
        company_id="TEST-COMPANY",
        product=product,
        warehouse_id="TEST-WAREHOUSE",
        source=source,
        quantity=50,
        order_date=date(2023, 1, 10),
        purchase_reason="REPLENISHMENT"
    )

    assert po["status"] == "OPEN"

    assert scheduled["scheduled_receipt_date"] == (
        date(2023, 1, 12)
    )

    print("Purchase order generation test passed.")

    # Receive the purchase order

    (
        grn,
        receipt_item,
        batch,
        movement,
        inventory_batch
    ) = receive_purchase_order(
        scheduled_delivery=scheduled,
        purchase_order=po,
        company_id="TEST-COMPANY",
        receipt_date=date(2023, 1, 12),
        receipt_number=1
    )

    # Validate purchase order completion

    assert po["status"] == "COMPLETE"

    print("Purchase order completion test passed.")

    # Validate quantities

    assert receipt_item["quantity_accepted"] == 50

    assert batch["quantity_accepted"] == 50

    assert movement["quantity_base"] == 50

    assert inventory_batch["quantity"] == 50

    print("Received quantity test passed.")

    # Validate relationships

    assert grn["purchase_order_id"] == po["id"]

    assert receipt_item["delivery_id"] == grn["id"]

    assert receipt_item[
        "purchase_order_item_id"
    ] == po_item["id"]

    assert batch["delivery_item_id"] == receipt_item["id"]

    assert movement["batch_id"] == batch["id"]

    assert inventory_batch["batch_id"] == batch["id"]

    print("Transaction relationship test passed.")

    # Validate landed acquisition cost

    assert batch["landed_unit_cost_kes"] == (
        Decimal("2040.0000")
    )

    print("Landed cost test passed.")

    # Prevent receiving a completed order twice

    try:

        receive_purchase_order(
            scheduled_delivery=scheduled,
            purchase_order=po,
            company_id="TEST-COMPANY",
            receipt_date=date(2023, 1, 12),
            receipt_number=2
        )

    except AssertionError:
        print("Duplicate receipt prevention test passed.")

    else:
        raise AssertionError(
            "Completed order was received twice."
        )

    print("\nAll supplier delivery tests passed.")

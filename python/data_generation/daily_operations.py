import pandas as pd

from collections import defaultdict, deque
from decimal import Decimal

from config import (
    RAW_DATA_DIR,
    START_DATE,
    END_DATE
)

from replenishment import (
    generate_id,
    money,
    calculate_purchase_quantity,
    create_purchase_order
)

from supplier_deliveries import (
    receive_purchase_order
)


# 1. Check available inventory

def get_available_quantity(inventory, key):

    return sum(
        batch["quantity"]
        for batch in inventory[key]
    )


# 2. Fulfil customer demand using FIFO

def fulfil_request(
    request,
    outstanding_quantity,
    sold_at,
    inventory,
    company_id,
    sales_orders,
    sales_order_items,
    sales_batch_allocations,
    stock_movements
):

    key = (
        request["item_id"],
        request["warehouse_id"]
    )

    available_quantity = get_available_quantity(
        inventory, key
    )

    quantity_to_sell = min(
        outstanding_quantity,
        available_quantity
    )

    if quantity_to_sell == 0:
        return 0

    sale_reference = (
        f"{request['id']}-{len(sales_orders) + 1}"
    )

    sale_id = generate_id(
        f"sale-{sale_reference}"
    )

    sale_item_id = generate_id(
        f"sale-item-{sale_reference}"
    )

    selling_price = money(
        request["quoted_unit_price_kes"]
    )

    # Create sales order

    sales_orders.append({
        "id": sale_id,
        "customer_id": request["customer_id"],
        "warehouse_id": request["warehouse_id"],
        "sold_at": sold_at,
        "sale_type": "SALE"
    })

    # Create sales order item

    sales_order_items.append({
        "id": sale_item_id,
        "sales_order_id": sale_id,
        "item_id": request["item_id"],
        "request_id": request["id"],
        "quantity": quantity_to_sell,
        "unit_price_kes": selling_price
    })

    # Allocate available batches using FIFO

    remaining = quantity_to_sell

    while remaining > 0:

        batch = inventory[key][0]

        allocated_quantity = min(
            remaining,
            batch["quantity"]
        )

        allocation_id = generate_id(
            f"allocation-{sale_item_id}-"
            f"{batch['batch_id']}"
        )

        sales_batch_allocations.append({
            "id": allocation_id,
            "sales_order_item_id": sale_item_id,
            "batch_id": batch["batch_id"],
            "quantity": allocated_quantity,
            "unit_cost_kes": batch["unit_cost_kes"]
        })

        # Record outgoing stock

        stock_movements.append({
            "id": generate_id(
                f"movement-{allocation_id}"
            ),
            "company_id": company_id,
            "item_id": request["item_id"],
            "warehouse_id": request["warehouse_id"],
            "batch_id": batch["batch_id"],
            "movement_type": "SALE",
            "quantity_base": -allocated_quantity,
            "source_transaction_type": (
                "SALES_ORDER_ITEM"
            ),
            "source_line_id": sale_item_id,
            "posting_key": f"SALE-{allocation_id}",
            "effective_date": sold_at[:10],
            "posted_at": sold_at
        })

        batch["quantity"] -= allocated_quantity

        remaining -= allocated_quantity

        if batch["quantity"] == 0:
            inventory[key].popleft()

    return quantity_to_sell

# 3. Run integrated daily operations

def run_daily_operations(
    company_id,
    products,
    supplier_products,
    policies,
    reorder_settings,
    demand_parameters,
    purchase_orders,
    purchase_order_items,
    purchase_order_deliveries,
    purchase_order_delivery_items,
    product_batches,
    stock_movements
):

    # Load customer demand events

    demand_events = pd.read_csv(
        RAW_DATA_DIR
        / "simulation_parameters"
        / "customer_demand_events.csv"
    )

    demand_events = demand_events.sort_values(
        ["requested_at", "id"]
    )

    # Organise demand by simulation date

    demand_by_date = defaultdict(list)

    for request in demand_events.to_dict("records"):

        request_date = pd.Timestamp(
            request["requested_at"]
        ).date()

        demand_by_date[request_date].append(request)

    # Prepare lookup tables

    product_lookup = {
        row["id"]: row
        for row in products.to_dict("records")
    }

    source_lookup = {
        (row["item_id"], row["supplier_id"]): row
        for row in supplier_products.to_dict("records")
    }

    reorder_lookup = {
        (row["item_id"], row["warehouse_id"]): row
        for row in reorder_settings.to_dict("records")
    }

    demand_lookup = {
        (row["item_id"], row["warehouse_id"]): row
        for row in demand_parameters.to_dict("records")
    }

    policy_rows = policies.to_dict("records")

    # Prepare opening inventory FIFO queues

    inventory = defaultdict(deque)

    batch_lookup = {
        row["id"]: row
        for row in product_batches
    }

    opening_movements = sorted(
        stock_movements,
        key=lambda row: (
            row["posted_at"], row["id"]
        )
    )

    opening_units = sum(
        int(row["quantity_base"])
        for row in opening_movements
    )

    opening_inventory_value = sum(
        batch["landed_unit_cost_kes"]
        * int(batch["quantity_accepted"])
        for batch in product_batches
    )

    for row in opening_movements:

        key = (
            row["item_id"],
            row["warehouse_id"]
        )

        batch = batch_lookup[row["batch_id"]]

        inventory[key].append({
            "batch_id": row["batch_id"],
            "quantity": int(row["quantity_base"]),
            "unit_cost_kes": batch[
                "landed_unit_cost_kes"
            ]
        })

    # Prepare transaction collections

    customer_requests = {}
    sales_orders = []
    sales_order_items = []
    sales_batch_allocations = []

    pending_requests = defaultdict(deque)

    deliveries_by_date = defaultdict(list)

    stock_on_order = defaultdict(int)

    po_lookup = {
        row["id"]: row
        for row in purchase_orders
    }

    order_counter = 0
    receipt_counter = 0

    received_units = 0

    received_purchase_value = Decimal("0")

    daily_summary = []

    simulation_dates = pd.date_range(
        START_DATE,
        END_DATE,
        freq="D"
    )


    # 4. Begin daily business operations

    for timestamp in simulation_dates:

        current_date = timestamp.date()

        daily_received = 0
        daily_sold = 0
        daily_orders = 0
        daily_requested = 0

        # A. Receive scheduled supplier deliveries

        todays_deliveries = deliveries_by_date.pop(
            current_date, []
        )

        for scheduled in todays_deliveries:

            po = po_lookup[
                scheduled["purchase_order_id"]
            ]

            receipt_counter += 1

            (
                grn,
                receipt_item,
                batch,
                movement,
                inventory_batch
            ) = receive_purchase_order(
                scheduled_delivery=scheduled,
                purchase_order=po,
                company_id=company_id,
                receipt_date=current_date,
                receipt_number=receipt_counter
            )

            purchase_order_deliveries.append(grn)

            purchase_order_delivery_items.append(
                receipt_item
            )

            product_batches.append(batch)

            stock_movements.append(movement)

            key = (
                scheduled["item_id"],
                scheduled["warehouse_id"]
            )

            inventory[key].append(inventory_batch)

            accepted = int(
                receipt_item["quantity_accepted"]
            )

            stock_on_order[key] -= int(
                scheduled["quantity"]
            )

            assert stock_on_order[key] >= 0

            received_units += accepted

            daily_received += accepted

            received_purchase_value += (
                batch["landed_unit_cost_kes"]
                * accepted
            )


        # B. Fulfil outstanding customer requests

        for key in list(pending_requests):

            queue = pending_requests[key]

            while queue:

                if get_available_quantity(
                    inventory, key
                ) == 0:
                    break

                pending = queue[0]

                request = customer_requests[
                    pending["request_id"]
                ]

                sold = fulfil_request(
                    request=request,
                    outstanding_quantity=pending[
                        "outstanding_quantity"
                    ],
                    sold_at=(
                        f"{current_date}"
                        "T07:30:00+03:00"
                    ),
                    inventory=inventory,
                    company_id=company_id,
                    sales_orders=sales_orders,
                    sales_order_items=sales_order_items,
                    sales_batch_allocations=(
                        sales_batch_allocations
                    ),
                    stock_movements=stock_movements
                )

                daily_sold += sold

                pending["outstanding_quantity"] -= sold

                if pending["outstanding_quantity"] == 0:

                    queue.popleft()

                    request["status"] = "FULFILLED"

                    request["unfulfilled_reason"] = None

                else:

                    request["status"] = "PARTIAL"

                    break

            if not queue:

                del pending_requests[key]


        # C. Process new customer requests

        for event in demand_by_date[current_date]:

            key = (
                event["item_id"],
                event["warehouse_id"]
            )

            quantity_requested = int(
                event["quantity_requested"]
            )

            daily_requested += quantity_requested

            available_quantity = (
                get_available_quantity(inventory, key)
            )

            request = {
                "id": event["id"],
                "customer_id": event["customer_id"],
                "item_id": event["item_id"],
                "warehouse_id": event["warehouse_id"],
                "requested_at": event["requested_at"],
                "quantity_requested": quantity_requested,
                "available_quantity": available_quantity,
                "quoted_unit_price_kes": money(
                    event["quoted_unit_price_kes"]
                ),
                "quantity_lost": 0,
                "status": "PENDING",
                "unfulfilled_reason": None
            }

            customer_requests[request["id"]] = request

            sold = fulfil_request(
                request=request,
                outstanding_quantity=quantity_requested,
                sold_at=request["requested_at"],
                inventory=inventory,
                company_id=company_id,
                sales_orders=sales_orders,
                sales_order_items=sales_order_items,
                sales_batch_allocations=(
                    sales_batch_allocations
                ),
                stock_movements=stock_movements
            )

            daily_sold += sold

            outstanding = quantity_requested - sold

            if outstanding == 0:

                request["status"] = "FULFILLED"

            else:

                request["status"] = (
                    "PARTIAL" if sold > 0 else "PENDING"
                )

                request["unfulfilled_reason"] = (
                    "STOCKOUT"
                )

                pending_requests[key].append({
                    "request_id": request["id"],
                    "outstanding_quantity": outstanding
                })


        # D. Evaluate replenishment requirements

        for policy in policy_rows:

            key = (
                policy["item_id"],
                policy["warehouse_id"]
            )

            product = product_lookup[key[0]]

            source = source_lookup[
                (
                    product["id"],
                    product["preferred_supplier_id"]
                )
            ]

            reorder = reorder_lookup.get(key, {})

            demand = demand_lookup[key]

            outstanding_demand = sum(
                row["outstanding_quantity"]
                for row in pending_requests.get(key, [])
            )

            quantity = calculate_purchase_quantity(
                policy_type=policy["policy_type"],
                on_hand=get_available_quantity(
                    inventory, key
                ),
                on_order=stock_on_order[key],
                outstanding_demand=outstanding_demand,
                moq=source["minimum_order_quantity"],
                expected_daily_demand=demand[
                    "expected_daily_demand"
                ],
                reorder_level=reorder.get(
                    "reorder_level"
                ),
                desired_reorder_quantity=reorder.get(
                    "desired_reorder_quantity"
                )
            )

            if quantity == 0:
                continue

            order_counter += 1

            reason = (
                "BUY_TO_ORDER"
                if policy["policy_type"] == "BUY_TO_ORDER"
                else "REPLENISHMENT"
            )

            # E. Generate purchase order

            po, po_item, scheduled = create_purchase_order(
                order_number=order_counter,
                company_id=company_id,
                product=product,
                warehouse_id=key[1],
                source=source,
                quantity=quantity,
                order_date=current_date,
                purchase_reason=reason
            )

            purchase_orders.append(po)

            purchase_order_items.append(po_item)

            po_lookup[po["id"]] = po

            delivery_date = scheduled[
                "scheduled_receipt_date"
            ]

            deliveries_by_date[delivery_date].append(
                scheduled
            )

            stock_on_order[key] += quantity

            daily_orders += 1


        # F. Record daily operational summary

        daily_summary.append({
            "date": current_date,
            "requested_units": daily_requested,
            "received_units": daily_received,
            "sold_units": daily_sold,
            "purchase_orders_created": daily_orders,
            "closing_stock_units": sum(
                batch["quantity"]
                for queue in inventory.values()
                for batch in queue
            ),
            "outstanding_customer_units": sum(
                row["outstanding_quantity"]
                for queue in pending_requests.values()
                for row in queue
            ),
            "stock_on_order_units": sum(
                stock_on_order.values()
            )
        })

    # 5. Prepare final transaction tables

    requests_df = pd.DataFrame(
        customer_requests.values()
    )

    sales_df = pd.DataFrame(sales_orders)

    sales_items_df = pd.DataFrame(
        sales_order_items
    )

    allocations_df = pd.DataFrame(
        sales_batch_allocations
    )

    movements_df = pd.DataFrame(stock_movements)

    batches_df = pd.DataFrame(product_batches)

    po_df = pd.DataFrame(purchase_orders)

    po_items_df = pd.DataFrame(purchase_order_items)

    deliveries_df = pd.DataFrame(
        purchase_order_deliveries
    )

    receipt_items_df = pd.DataFrame(
        purchase_order_delivery_items
    )

    # Prepare remaining customer commitments

    pending_records = []

    for queue in pending_requests.values():

        for pending in queue:

            request = customer_requests[
                pending["request_id"]
            ]

            pending_records.append({
                **pending,
                "customer_id": request["customer_id"],
                "item_id": request["item_id"],
                "warehouse_id": request["warehouse_id"],
                "requested_at": request["requested_at"]
            })

    pending_df = pd.DataFrame(
        pending_records,
        columns=[
            "request_id",
            "outstanding_quantity",
            "customer_id",
            "item_id",
            "warehouse_id",
            "requested_at"
        ]
    )

    # Prepare outstanding supplier deliveries

    open_deliveries = [
        delivery
        for deliveries in deliveries_by_date.values()
        for delivery in deliveries
    ]

    open_deliveries_df = pd.DataFrame(
        open_deliveries,
        columns=[
            "purchase_order_id",
            "purchase_order_item_id",
            "supplier_id",
            "item_id",
            "warehouse_id",
            "quantity",
            "landed_unit_cost_kes",
            "scheduled_receipt_date"
        ]
    )

    # 6. Derive closing stock balances

    balances_df = movements_df.groupby(
        [
            "company_id",
            "item_id",
            "warehouse_id",
            "batch_id"
        ],
        as_index=False
    )["quantity_base"].sum()

    balances_df = balances_df.rename(
        columns={
            "quantity_base": "quantity_on_hand"
        }
    )

    balances_df["id"] = balances_df.apply(
        lambda row: generate_id(
            f"balance-{row['batch_id']}-"
            f"{row['warehouse_id']}"
        ),
        axis=1
    )

    balances_df["updated_at"] = (
        f"{END_DATE}T23:59:59+03:00"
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

    # 7. Inventory and demand reconciliation

    total_requested = int(
        requests_df["quantity_requested"].sum()
    )

    total_sold = int(
        sales_items_df["quantity"].sum()
    )

    total_pending = int(
        pending_df["outstanding_quantity"].sum()
    )

    closing_units = int(
        balances_df["quantity_on_hand"].sum()
    )

    assert len(requests_df) == len(demand_events)

    assert total_requested == (
        total_sold + total_pending
    )

    assert opening_units + received_units == (
        total_sold + closing_units
    )

    assert total_sold == (
        allocations_df["quantity"].sum()
    )

    assert balances_df[
        "quantity_on_hand"
    ].ge(0).all()

    assert movements_df["posting_key"].is_unique

    # Verify stock balances against FIFO queues

    fifo_remaining = {
        (item_id, warehouse_id, batch["batch_id"]):
        batch["quantity"]
        for (item_id, warehouse_id), queue
        in inventory.items()
        for batch in queue
    }

    assert all(
        row["quantity_on_hand"] == fifo_remaining.get(
            (
                row["item_id"],
                row["warehouse_id"],
                row["batch_id"]
            ),
            0
        )
        for row in balances_df.to_dict("records")
    )

    # Verify each individual customer request

    fulfilled_lookup = sales_items_df.groupby(
        "request_id"
    )["quantity"].sum().to_dict()

    pending_lookup = pending_df.set_index(
        "request_id"
    )["outstanding_quantity"].to_dict()

    for request in customer_requests.values():

        request_id = request["id"]

        assert request["quantity_requested"] == (
            fulfilled_lookup.get(request_id, 0)
            + pending_lookup.get(request_id, 0)
        )

    # Verify each sale's batch allocations

    allocation_totals = allocations_df.groupby(
        "sales_order_item_id"
    )["quantity"].sum().to_dict()

    assert all(
        row["quantity"] == allocation_totals.get(
            row["id"], 0
        )
        for row in sales_order_items
    )

    # Verify open purchase orders

    open_po_ids = {
        row["id"]
        for row in purchase_orders
        if row["status"] == "OPEN"
    }

    assert open_po_ids == {
        row["purchase_order_id"]
        for row in open_deliveries
    }

    assert sum(stock_on_order.values()) == sum(
        row["quantity"]
        for row in open_deliveries
    )

    # 8. Validate transaction relationships

    tables = {
        "purchase_orders": po_df,
        "purchase_order_items": po_items_df,
        "purchase_order_deliveries": deliveries_df,
        "purchase_order_delivery_items": receipt_items_df,
        "product_batches": batches_df,
        "customer_requests": requests_df,
        "sales_orders": sales_df,
        "sales_order_items": sales_items_df,
        "sales_batch_allocations": allocations_df,
        "stock_movements": movements_df,
        "stock_balances": balances_df
    }

    for name, dataframe in tables.items():

        assert dataframe["id"].is_unique, (
            f"Duplicate IDs in {name}"
        )

    assert po_items_df["purchase_order_id"].isin(
        po_df["id"]
    ).all()

    assert deliveries_df["purchase_order_id"].isin(
        po_df["id"]
    ).all()

    assert receipt_items_df["delivery_id"].isin(
        deliveries_df["id"]
    ).all()

    assert receipt_items_df[
        "purchase_order_item_id"
    ].isin(po_items_df["id"]).all()

    assert batches_df["delivery_item_id"].isin(
        receipt_items_df["id"]
    ).all()

    assert sales_items_df["request_id"].isin(
        requests_df["id"]
    ).all()

    assert sales_items_df["sales_order_id"].isin(
        sales_df["id"]
    ).all()

    assert allocations_df["sales_order_item_id"].isin(
        sales_items_df["id"]
    ).all()

    assert allocations_df["batch_id"].isin(
        batches_df["id"]
    ).all()

    assert movements_df["batch_id"].isin(
        batches_df["id"]
    ).all()

    # 9. Financial reconciliation
    # Retain full cost precision until reporting.

    sales_revenue = sum(
        row["unit_price_kes"] * int(row["quantity"])
        for row in sales_order_items
    )

    cost_of_goods_sold = sum(
        row["unit_cost_kes"] * int(row["quantity"])
        for row in sales_batch_allocations
    )

    closing_inventory_value = sum(
        batch["unit_cost_kes"] * batch["quantity"]
        for queue in inventory.values()
        for batch in queue
    )

    assert (
        opening_inventory_value
        + received_purchase_value
        - closing_inventory_value
        == cost_of_goods_sold
    ), "Inventory valuation does not reconcile."

    gross_profit = (
        sales_revenue - cost_of_goods_sold
    )

    # 10. Export all validated tables

    print("\nIntegrated transaction tables:")

    for name, dataframe in tables.items():

        dataframe.to_csv(
            RAW_DATA_DIR / f"{name}.csv",
            index=False
        )

        print(f"{name}: {len(dataframe):,} records")

    parameters_dir = (
        RAW_DATA_DIR / "simulation_parameters"
    )

    pd.DataFrame(daily_summary).to_csv(
        parameters_dir / "daily_operations_summary.csv",
        index=False
    )

    pending_df.to_csv(
        parameters_dir / "pending_requests.csv",
        index=False
    )

    open_deliveries_df.to_csv(
        parameters_dir / "open_supplier_deliveries.csv",
        index=False
    )

    # 11. Display final operational results

    print("\nDAILY OPERATIONS SUMMARY")

    print(f"Simulation days: {len(simulation_dates)}")

    print(f"Opening stock: {opening_units:,}")

    print(f"Additional units received: {received_units:,}")

    print(f"Units requested: {total_requested:,}")

    print(f"Units sold: {total_sold:,}")

    print(f"Outstanding demand: {total_pending:,}")

    print(f"Closing stock: {closing_units:,}")

    print(f"New purchase orders: {order_counter:,}")

    print(f"Open purchase orders: {len(open_po_ids):,}")

    print(
        f"Stock on order: "
        f"{sum(stock_on_order.values()):,}"
    )

    print("\nFINANCIAL RECONCILIATION")

    print(
        f"Opening inventory: "
        f"KES {opening_inventory_value:,.2f}"
    )

    print(
        f"Purchases received: "
        f"KES {received_purchase_value:,.2f}"
    )

    print(
        f"Closing inventory: "
        f"KES {closing_inventory_value:,.2f}"
    )

    print(
        f"Cost of goods sold: "
        f"KES {cost_of_goods_sold:,.2f}"
    )

    print(
        f"Sales revenue: "
        f"KES {sales_revenue:,.2f}"
    )

    print(
        f"Gross profit: "
        f"KES {gross_profit:,.2f}"
    )

    print("\nCustomer request status:")

    print(requests_df["status"].value_counts())

    print(
        "\nAll integrated simulation checks passed."
    )


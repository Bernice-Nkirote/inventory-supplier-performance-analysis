"""Integrated synthetic business operations; one purchase line per PO."""
from collections import defaultdict, deque
from decimal import Decimal
from datetime import timedelta
import random
import math
import pandas as pd
from config import RAW_DATA_DIR, START_DATE, END_DATE, RANDOM_SEED
from replenishment import generate_id, money, calculate_purchase_quantity, create_purchase_order
from supplier_deliveries import receive_purchase_order
from supplier_selection import select_supplier
from customer_behaviour import generate_customer_behaviour
from logistics import simulate_logistics
from landed_cost import calculate_landed_cost


def run_daily_operations(company_id, products, supplier_products, policies,
                         reorder_settings, demand_parameters, purchase_orders,
                         purchase_order_items, purchase_order_deliveries,
                         purchase_order_delivery_items, product_batches, stock_movements):
    rng = random.Random(RANDOM_SEED + 11)
    params = RAW_DATA_DIR / 'simulation_parameters'
    def read(name, folder=RAW_DATA_DIR):
        return pd.read_csv(folder / (name + '.csv'))
    def lookup(df, key):
        return df.set_index(key, drop=False).to_dict('index')
    customers = lookup(read('customers'), 'id')
    categories = lookup(read('inventory_categories'), 'id')
    supplier_master = lookup(read('suppliers'), 'id')
    countries = {k: v['country_code'] for k,v in supplier_master.items()}
    profiles = lookup(read('supplier_performance_profiles', params), 'supplier_id')
    physical = lookup(read('product_logistics_parameters', params), 'item_id')
    product_lookup = lookup(products, 'id')
    demand_lookup = lookup(demand_parameters, ['item_id','warehouse_id'])
    reorder_lookup = lookup(reorder_settings, ['item_id','warehouse_id'])
    sources = defaultdict(list)
    for s in supplier_products.to_dict('records'):
        if supplier_master[s['supplier_id']]['is_active']:
            sources[s['item_id']].append(s)
    events = read('customer_demand_events', params).sort_values(['requested_at','id'])
    demand_by_date = defaultdict(list)
    for e in events.to_dict('records'):
        demand_by_date[pd.Timestamp(e['requested_at']).date()].append(e)
    inventory = defaultdict(deque)
    on_hand = defaultdict(int)
    batches = {b['id']: b for b in product_batches}
    for m in sorted(stock_movements, key=lambda r: (r['posted_at'],r['id'])):
        key = (m['item_id'],m['warehouse_id'])
        q = int(m['quantity_base'])
        inventory[key].append(dict(batch_id=m['batch_id'],quantity=q,unit_cost_kes=batches[m['batch_id']]['landed_unit_cost_kes']))
        on_hand[key] += q
    opening_units = sum(on_hand.values())
    opening_value = sum(b['landed_unit_cost_kes'] * int(b['quantity_accepted']) for b in product_batches)
    po_lookup = {p['id']:p for p in purchase_orders}
    requests, pending = {}, defaultdict(deque)
    sales, sale_items, allocations = [], [], []
    scheduled_by_date, on_order = defaultdict(list), defaultdict(int)
    logistics_rows, cost_rows, evaluations, returns, daily = [], [], [], [], []
    return_schedule = defaultdict(list)
    order_counter = receipt_counter = decision_counter = 0
    received_units = sold_units = lost_units = returned_units = 0
    received_value = Decimal('0')
    return_value = refunds = Decimal('0')
    revenue = cogs = Decimal('0')
    policies_list = policies.to_dict('records')

    def sell(req, remaining, stamp):
        nonlocal sold_units, revenue, cogs
        key = (req['item_id'],req['warehouse_id'])
        q = min(remaining,on_hand[key])
        if not req['accepts_partial_fulfilment'] and q < remaining:
            return 0
        if not q:
            return 0
        sid = generate_id(f"sale-{req['id']}-{len(sales)+1}")
        line = generate_id(f'sale-item-{sid}')
        price = req['quoted_unit_price_kes']
        sales.append(dict(id=sid,customer_id=req['customer_id'],warehouse_id=key[1],sold_at=stamp,sale_type='SALE'))
        sale_items.append(dict(id=line,sales_order_id=sid,item_id=key[0],request_id=req['id'],quantity=q,unit_price_kes=price))
        remaining = q
        while remaining:
            b = inventory[key][0]
            n = min(remaining,b['quantity'])
            aid = generate_id(f"allocation-{line}-{b['batch_id']}")
            allocations.append(dict(id=aid,sales_order_item_id=line,batch_id=b['batch_id'],quantity=n,unit_cost_kes=b['unit_cost_kes']))
            stock_movements.append(dict(id=generate_id(f'movement-{aid}'),company_id=company_id,item_id=key[0],warehouse_id=key[1],batch_id=b['batch_id'],movement_type='SALE',quantity_base=-n,source_transaction_type='SALES_ORDER_ITEM',source_line_id=line,posting_key=f'SALE-{aid}',effective_date=stamp[:10],posted_at=stamp))
            cogs += b['unit_cost_kes'] * n
            # Rare customer returns of unused, resalable goods. One unit per allocation at most.
            if rng.random() < 0.008:
                rd = pd.Timestamp(stamp).date() + timedelta(days=rng.randint(1,7))
                return_schedule[rd].append(dict(sale_item_id=line,allocation_id=aid,batch_id=b['batch_id'],item_id=key[0],warehouse_id=key[1],unit_cost_kes=b['unit_cost_kes'],refund_kes=price))
            b['quantity'] -= n
            remaining -= n
            if not b['quantity']:
                inventory[key].popleft()
        on_hand[key] -= q
        sold_units += q
        revenue += price*q
        req['quantity_fulfilled'] += q
        return q

    def expire(today, inclusive=False):
        nonlocal lost_units
        for key in list(pending):
            keep = deque()
            for row in pending[key]:
                req = requests[row['request_id']]
                deadline = req['cancellation_date']
                if deadline < today or (inclusive and deadline == today):
                    n = row['outstanding_quantity']
                    req['quantity_lost'] += n
                    lost_units += n
                    req['status'] = 'PARTIAL_LOST' if req['quantity_fulfilled'] else 'LOST'
                    req['unfulfilled_reason'] = 'WAITING_DEADLINE_EXPIRED'
                    req['closed_at'] = f'{today}T17:59:59+03:00'
                else:
                    keep.append(row)
            if keep:
                pending[key] = keep
            else:
                del pending[key]

    def attempt_pending(key, today):
        if key not in pending:
            return
        # FIFO priority; do not bypass a customer requiring a complete order.
        queue = pending[key]
        while queue and on_hand[key]:
            row = queue[0]
            req = requests[row['request_id']]
            stamp = f'{today}T07:30:00+03:00'
            n = sell(req,row['outstanding_quantity'],stamp)
            row['outstanding_quantity'] -= n
            if row['outstanding_quantity'] == 0:
                queue.popleft()
                req.update(status='FULFILLED',unfulfilled_reason=None,closed_at=stamp)
            else:
                req['status'] = 'PARTIAL' if req['quantity_fulfilled'] else 'PENDING'
                break
        if not queue:
            del pending[key]

    for ts in pd.date_range(START_DATE, END_DATE):
        today = ts.date()
        before = (received_units,sold_units,lost_units,returned_units,order_counter)
        expire(today)
        # A. Receive and inspect supplier deliveries. Shortfalls are closed, not backordered.
        for scheduled, log, selected in scheduled_by_date.pop(today, []):
            po = po_lookup[scheduled['purchase_order_id']]
            receipt_counter += 1
            grn, ri, batch, movement, ib = receive_purchase_order(scheduled,po,company_id,today,receipt_counter)
            ordered = int(scheduled['quantity'])
            profile = profiles[po['supplier_id']]
            short = 0
            if rng.random() < float(profile['incomplete_order_probability']):
                short = min(ordered-1, max(1, math.ceil(ordered*rng.uniform(.05,.25))))
            received = ordered-short
            rejected = sum(rng.random() < float(profile['defect_probability']) for _ in range(received))
            accepted = received-rejected
            ri.update(quantity_received=received,quantity_accepted=accepted,quantity_rejected=rejected,quantity_damaged=0,exception_reason='|'.join(x for x,yes in [('SHORT_DELIVERY',short),('QUALITY_REJECTION',rejected)] if yes) or None)
            if short or rejected:
                po['status'] = 'CLOSED_SHORT' if short else 'CLOSED_WITH_REJECTION'
                if short and rejected:
                    po['status'] = 'CLOSED_SHORT_WITH_REJECTION'
            key = (scheduled['item_id'],scheduled['warehouse_id'])
            # Supplier credits unshipped/rejected merchandise. Freight is still incurred.
            # Allocate normal freight to received units; rejected share is a separate loss.
            cost = selected['cost_breakdown']
            actual = calculate_landed_cost(ordered,selected['source']['unit_purchase_price'],selected['source']['currency_code'],cost['exchange_rate'],selected['country_code'],selected['shipping_method'],physical[key[0]],customs_delay_days=log['customs_delay_days'],discount_pct=selected['discount_pct'])
            merchandise = actual['product_value_kes']
            normal_nonmerch = actual['inventory_acquisition_cost_kes']-merchandise
            per_merch = merchandise/ordered
            unit_cost = money(per_merch+normal_nonmerch/received)
            credit = money(per_merch*(short+rejected),'0.01')
            quality_loss = normal_nonmerch*Decimal(rejected)/Decimal(received)
            batch.update(quantity_accepted=accepted,landed_unit_cost_kes=unit_cost)
            movement['quantity_base'] = accepted
            ib.update(quantity=accepted,unit_cost_kes=unit_cost)
            purchase_order_deliveries.append(grn)
            purchase_order_delivery_items.append(ri)
            if accepted:
                product_batches.append(batch)
                stock_movements.append(movement)
                inventory[key].append(ib)
                on_hand[key] += accepted
            on_order[key] -= ordered
            assert on_order[key] >= 0
            received_units += accepted
            received_value += unit_cost*accepted
            log['receipt_status'] = 'RECEIVED'
            logistics_rows.append(log)
            cost_rows.append(dict(purchase_order_id=po['id'],cost_status='RECEIVED',ordered_quantity=ordered,received_quantity=received,accepted_quantity=accepted,short_quantity=short,rejected_quantity=rejected,estimated_landed_cost_kes=selected['total_landed_cost_kes'],**actual,supplier_credit_kes=credit,quality_acquisition_loss_kes=money(quality_loss,'0.01'),net_shipment_expenditure_kes=actual['total_landed_cost_kes']-credit,accepted_inventory_value_kes=unit_cost*accepted))
            if rejected:
                returns.append(dict(id=generate_id(f"supplier-return-{ri['id']}"),return_type='SUPPLIER_REJECTION',return_date=today,item_id=key[0],warehouse_id=key[1],supplier_id=po['supplier_id'],purchase_order_id=po['id'],delivery_item_id=ri['id'],batch_id=batch['id'] if accepted else None,sales_order_item_id=None,quantity=rejected,refund_or_credit_kes=money(per_merch*rejected,'0.01'),inventory_effect_units=0,reason='FAILED_RECEIPT_INSPECTION'))
        # B. Customer returns: resalable stock and refund, linked to original allocation.
        for r in return_schedule.pop(today, []):
            key = (r['item_id'],r['warehouse_id'])
            rid = generate_id(f"customer-return-{r['allocation_id']}")
            # Returned stock joins the available queue at its return date.
            # Merge if that batch is already in the queue to avoid duplicate allocations.
            existing = next((b for b in inventory[key] if b['batch_id']==r['batch_id']),None)
            if existing:
                existing['quantity'] += 1
            else:
                inventory[key].append(dict(batch_id=r['batch_id'],quantity=1,unit_cost_kes=r['unit_cost_kes']))
            on_hand[key] += 1
            returned_units += 1
            return_value += r['unit_cost_kes']
            refunds += r['refund_kes']
            returns.append(dict(id=rid,return_type='CUSTOMER_RETURN',return_date=today,item_id=key[0],warehouse_id=key[1],supplier_id=None,purchase_order_id=None,delivery_item_id=None,batch_id=r['batch_id'],sales_order_item_id=r['sale_item_id'],quantity=1,refund_or_credit_kes=r['refund_kes'],inventory_effect_units=1,reason='UNUSED_RESALEABLE'))
            stock_movements.append(dict(id=generate_id(f'movement-{rid}'),company_id=company_id,item_id=key[0],warehouse_id=key[1],batch_id=r['batch_id'],movement_type='CUSTOMER_RETURN',quantity_base=1,source_transaction_type='PRODUCT_RETURN',source_line_id=rid,posting_key=f'RETURN-{rid}',effective_date=today,posted_at=f'{today}T07:15:00+03:00'))
        for key in list(pending):
            attempt_pending(key,today)
        # C. Process current-day requests.
        requested_today = 0
        for e in demand_by_date.pop(today, []):
            key = (e['item_id'],e['warehouse_id'])
            p = product_lookup[key[0]]
            q = int(e['quantity_requested'])
            requested_today += q
            behaviour = generate_customer_behaviour(customers[e['customer_id']]['customer_type'],p['name'],categories[p['category_id']]['name'],today)
            req = dict(e,quantity_requested=q,available_quantity=on_hand[key],quoted_unit_price_kes=money(e['quoted_unit_price_kes']),quantity_fulfilled=0,quantity_lost=0,status='PENDING',unfulfilled_reason=None,closed_at=None,**behaviour)
            requests[req['id']] = req
            # Do not let new arrivals jump an older unfilled request.
            n = 0 if pending.get(key) else sell(req,q,e['requested_at'])
            if n == q:
                req.update(status='FULFILLED',closed_at=e['requested_at'])
            else:
                req.update(status='PARTIAL' if n else 'PENDING',unfulfilled_reason='STOCKOUT')
                pending[key].append(dict(request_id=req['id'],outstanding_quantity=q-n))
        expire(today,inclusive=True)
        # D. Select a supplier for each replenishment requirement.
        for policy in policies_list:
            key = (policy['item_id'],policy['warehouse_id'])
            p = product_lookup[key[0]]
            d = demand_lookup[key]
            ro = reorder_lookup.get(key,{})
            queue = pending.get(key,[])
            outstanding = sum(r['outstanding_quantity'] for r in queue)
            quantity = calculate_purchase_quantity(policy['policy_type'],on_hand[key],on_order[key],outstanding,1,d['expected_daily_demand'],ro.get('reorder_level'),ro.get('desired_reorder_quantity'))
            if not quantity:
                continue
            reason = 'BUY_TO_ORDER' if policy['policy_type']=='BUY_TO_ORDER' else 'REPLENISHMENT'
            # For BTO, evaluate the earliest deadline and its quoted price.
            wait = price = None
            if reason == 'BUY_TO_ORDER' and queue:
                reqs = [requests[r['request_id']] for r in queue]
                wait = min((r['cancellation_date']-today).days for r in reqs)
                price = min(r['quoted_unit_price_kes'] for r in reqs)
            decision_counter += 1
            did = generate_id(f'decision-{decision_counter}')
            result = select_supplier(sources[key[0]],profiles,countries,physical[key[0]],quantity,reason,d['expected_daily_demand'],maximum_wait_days=wait,selling_price_kes=price)
            selected = result['selected']
            po = None
            if selected is not None:
                order_counter += 1
                source = selected['source'].copy()
                source['unit_purchase_price'] = money(Decimal(str(source['unit_purchase_price']))*(1-Decimal(str(selected['discount_pct']))/100))
                po, pi, sched = create_purchase_order(order_counter,company_id,p,key[1],source,selected['order_quantity'],today,reason)
                log = simulate_logistics(po['id'],po['supplier_id'],selected['country_code'],today,source['standard_lead_time_days'],reason,profiles[po['supplier_id']],shipping_method=selected['shipping_method'])
                po['expected_delivery_date'] = log['expected_receipt_date']
                po['agreed_delivery_date'] = log['expected_receipt_date']
                sched['scheduled_receipt_date'] = log['actual_receipt_date']
                sched['landed_unit_cost_kes'] = selected['inventory_unit_cost_kes']
                purchase_orders.append(po)
                purchase_order_items.append(pi)
                po_lookup[po['id']] = po
                scheduled_by_date[sched['scheduled_receipt_date']].append((sched,log,selected))
                on_order[key] += int(sched['quantity'])
            for idx,c in enumerate(result['candidates']):
                evaluations.append(dict(id=generate_id(f'{did}-{idx}'),decision_id=did,decision_date=today,warehouse_id=key[1],purchase_reason=reason,decision_status=result['status'],purchase_order_id=po['id'] if po else None,is_selected=c is selected,maximum_wait_days=wait,**{k:v for k,v in c.items() if k not in ('source','cost_breakdown')}))
        daily.append(dict(date=today,requested_units=requested_today,received_units=received_units-before[0],sold_units=sold_units-before[1],lost_units=lost_units-before[2],customer_return_units=returned_units-before[3],purchase_orders_created=order_counter-before[4],closing_stock_units=sum(on_hand.values()),outstanding_customer_units=sum(r['outstanding_quantity'] for q in pending.values() for r in q),stock_on_order_units=sum(on_order.values())))

    # E. Export only milestones observed by the simulation cutoff, not future outcomes.
    open_deliveries=[]
    for group in scheduled_by_date.values():
        for sched,log,selected in group:
            masked=log.copy()
            for field in ('actual_dispatch_date','actual_arrival_date','actual_customs_clearance_date','actual_receipt_date'):
                if masked[field] is not None and masked[field]>END_DATE:
                    masked[field]=None
            if masked['actual_dispatch_date'] is None:
                for f in ('dispatch_variance_days','supplier_delay_days','on_time_dispatch'): masked[f]=None
            for f in ('actual_lead_time_days','delivery_variance_days','on_time_delivery','delay_causes','transport_delay_days','customs_delay_days','customs_delay_reason'): masked[f]=None
            masked['receipt_status']='OPEN'
            logistics_rows.append(masked)
            open_deliveries.append({**sched,'scheduled_receipt_date':log['expected_receipt_date']})
            cost_rows.append(dict(purchase_order_id=sched['purchase_order_id'],cost_status='ESTIMATE',ordered_quantity=sched['quantity'],estimated_landed_cost_kes=selected['total_landed_cost_kes'],**selected['cost_breakdown']))
    pending_records=[dict(**r,customer_id=requests[r['request_id']]['customer_id'],item_id=k[0],warehouse_id=k[1],requested_at=requests[r['request_id']]['requested_at']) for k,q in pending.items() for r in q]
    pending_units=sum(r['outstanding_quantity'] for r in pending_records)
    requested_units=sum(r['quantity_requested'] for r in requests.values())
    closing_units=sum(on_hand.values())
    closing_value=sum(b['quantity']*b['unit_cost_kes'] for q in inventory.values() for b in q)
    assert len(requests)==len(events)
    assert requested_units==sold_units+lost_units+pending_units
    pending_lookup={r['request_id']:r['outstanding_quantity'] for r in pending_records}
    for r in requests.values():
        assert r['quantity_requested']==r['quantity_fulfilled']+r['quantity_lost']+pending_lookup.get(r['id'],0)
    assert opening_units+received_units+returned_units-sold_units==closing_units
    assert opening_value+received_value+return_value-closing_value==cogs
    assert all(q>=0 for q in on_hand.values())
    assert sum(on_order.values())==sum(r['quantity'] for r in open_deliveries)
    assert {p['id'] for p in purchase_orders if p['status']=='OPEN'}=={r['purchase_order_id'] for r in open_deliveries}
    assert all(r['quantity_received']==r['quantity_accepted']+r['quantity_rejected']+r['quantity_damaged'] for r in purchase_order_delivery_items)
    movements=pd.DataFrame(stock_movements)
    assert movements['posting_key'].is_unique
    balances=movements.groupby(['company_id','item_id','warehouse_id','batch_id'],as_index=False)['quantity_base'].sum().rename(columns={'quantity_base':'quantity_on_hand'})
    balances['id']=[generate_id(f"balance-{b}-{w}") for b,w in zip(balances.batch_id,balances.warehouse_id)]
    balances['updated_at']=f'{END_DATE}T23:59:59+03:00'
    fifo={(k[0],k[1],b['batch_id']):b['quantity'] for k,q in inventory.items() for b in q}
    assert all(r.quantity_on_hand==fifo.get((r.item_id,r.warehouse_id,r.batch_id),0) for r in balances.itertuples())
    assert balances.quantity_on_hand.ge(0).all()
    tables={'purchase_orders':pd.DataFrame(purchase_orders),'purchase_order_items':pd.DataFrame(purchase_order_items),'purchase_order_deliveries':pd.DataFrame(purchase_order_deliveries),'purchase_order_delivery_items':pd.DataFrame(purchase_order_delivery_items),'product_batches':pd.DataFrame(product_batches),'customer_requests':pd.DataFrame(requests.values()),'sales_orders':pd.DataFrame(sales),'sales_order_items':pd.DataFrame(sale_items),'sales_batch_allocations':pd.DataFrame(allocations),'stock_movements':movements,'stock_balances':balances,'supplier_evaluations':pd.DataFrame(evaluations),'purchase_order_logistics':pd.DataFrame(logistics_rows),'purchase_order_costs':pd.DataFrame(cost_rows),'product_returns':pd.DataFrame(returns,columns=['id','return_type','return_date','item_id','warehouse_id','supplier_id','purchase_order_id','delivery_item_id','batch_id','sales_order_item_id','quantity','refund_or_credit_kes','inventory_effect_units','reason'])}
    for name,df in tables.items():
        if 'id' in df: assert df.id.is_unique,name
    for child,col,parent in [('purchase_order_items','purchase_order_id','purchase_orders'),('purchase_order_deliveries','purchase_order_id','purchase_orders'),('purchase_order_delivery_items','delivery_id','purchase_order_deliveries'),('purchase_order_delivery_items','purchase_order_item_id','purchase_order_items'),('product_batches','delivery_item_id','purchase_order_delivery_items'),('sales_order_items','request_id','customer_requests'),('sales_order_items','sales_order_id','sales_orders'),('sales_batch_allocations','sales_order_item_id','sales_order_items'),('sales_batch_allocations','batch_id','product_batches'),('stock_movements','batch_id','product_batches'),('purchase_order_logistics','purchase_order_id','purchase_orders'),('purchase_order_costs','purchase_order_id','purchase_orders')]:
        assert tables[child][col].isin(tables[parent].id).all(),(child,col)
    assert tables['purchase_order_logistics'].purchase_order_id.is_unique
    assert tables['purchase_order_costs'].purchase_order_id.is_unique
    assert tables['sales_batch_allocations'].groupby('sales_order_item_id').quantity.sum().to_dict()==tables['sales_order_items'].set_index('id').quantity.to_dict()
    for name,df in tables.items():
        df.to_csv(RAW_DATA_DIR/f'{name}.csv',index=False)
        print(f'{name}: {len(df):,} records')
    pd.DataFrame(daily).to_csv(params/'daily_operations_summary.csv',index=False)
    pd.DataFrame(pending_records,columns=['request_id','outstanding_quantity','customer_id','item_id','warehouse_id','requested_at']).to_csv(params/'pending_requests.csv',index=False)
    pd.DataFrame(open_deliveries,columns=['purchase_order_id','purchase_order_item_id','supplier_id','item_id','warehouse_id','quantity','landed_unit_cost_kes','scheduled_receipt_date']).to_csv(params/'open_supplier_deliveries.csv',index=False)
    print('\nDAILY OPERATIONS SUMMARY')
    for label,value in [('Opening stock',opening_units),('Accepted receipts',received_units),('Units requested',requested_units),('Gross units sold',sold_units),('Lost units',lost_units),('Pending units',pending_units),('Customer returns',returned_units),('Closing stock',closing_units),('New purchase orders',order_counter),('Open orders',len(open_deliveries))]: print(f'{label}: {value:,}')
    print('\nFINANCIAL RECONCILIATION')
    for label,value in [('Opening inventory',opening_value),('Accepted purchases',received_value),('Closing inventory',closing_value),('Gross sales revenue',revenue),('Customer refunds',refunds),('Net sales revenue',revenue-refunds),('Net COGS',cogs-return_value),('Gross profit',revenue-refunds-cogs+return_value)]: print(f'{label}: KES {value:,.2f}')
    print('\nCustomer request status:')
    print(tables['customer_requests'].status.value_counts())
    print('\nAll integrated simulation checks passed.')

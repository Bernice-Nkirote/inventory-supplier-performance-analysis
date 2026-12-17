"""Synchronise the logical analytics documentation with the inspected CSV schema.
Run from the project root or any directory after saving in python/validation.
Does not change raw data. Proposed constraints require Phase 8.3–8.4 validation.
"""
from pathlib import Path
import csv
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / 'documentation'
if not (DOC / 'data_dictionary.csv').exists():
    DOC = DOC / 'documentation'

def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

schema = read(ROOT / 'reports/data_quality/dataset_schema.csv')
old = {(r['table'], r['column']): r for r in read(DOC / 'data_dictionary.csv')}
assert len(schema) == 349 and len({(r['dataset'], r['column_name']) for r in schema}) == 349
GRAIN = {
 'purchase_order_logistics':'One operational PO logistics record',
 'purchase_order_costs':'One operational PO cost record (estimated or final)',
 'supplier_evaluations':'One candidate supplier and shipping option per purchasing decision',
 'product_returns':'One customer return or supplier rejection event',
 'sales_orders':'One recorded customer sale',
 'customer_demand_events':'One generated customer demand event',
 'daily_operations_summary':'One simulation day',
 'demand_parameters':'One SKU-warehouse demand assumption',
 'open_supplier_deliveries':'One outstanding PO line at cutoff',
 'opening_inventory_plan':'One SKU-warehouse opening stock plan',
 'pending_requests':'One outstanding customer request at cutoff',
 'product_logistics_parameters':'One SKU physical logistics profile',
 'product_sourcing_profiles':'One SKU sourcing classification',
 'supplier_performance_profiles':'One supplier simulation behaviour profile',
}
FK = {'company_id':'companies.id','supplier_id':'suppliers.id','preferred_supplier_id':'suppliers.id','customer_id':'customers.id','item_id':'catalogue_items.id','catalogue_item_id':'catalogue_items.id','warehouse_id':'warehouses.id','category_id':'inventory_categories.id','base_uom_id':'units_of_measure.id','policy_id':'item_procurement_policies.id','purchase_order_id':'purchase_orders.id','purchase_order_item_id':'purchase_order_items.id','delivery_id':'purchase_order_deliveries.id','delivery_item_id':'purchase_order_delivery_items.id','batch_id':'product_batches.id','sales_order_id':'sales_orders.id','sales_order_item_id':'sales_order_items.id','request_id':'customer_requests.id'}
PK = {'supplier_products':('supplier_id','item_id'),'purchase_order_costs':('purchase_order_id',),'purchase_order_logistics':('purchase_order_id',),'daily_operations_summary':('date',),'demand_parameters':('item_id','warehouse_id'),'open_supplier_deliveries':('purchase_order_item_id',),'opening_inventory_plan':('item_id','warehouse_id'),'pending_requests':('request_id',),'product_logistics_parameters':('item_id',),'product_sourcing_profiles':('item_id',),'supplier_performance_profiles':('supplier_id',)}
NULL = {
 'customer_requests': 'unfulfilled_reason closed_at',
 'purchase_order_costs':'received_quantity accepted_quantity short_quantity rejected_quantity supplier_credit_kes quality_acquisition_loss_kes net_shipment_expenditure_kes accepted_inventory_value_kes',
 'purchase_order_logistics':'actual_dispatch_date expected_arrival_date actual_arrival_date expected_customs_clearance_date actual_customs_clearance_date actual_receipt_date actual_lead_time_days dispatch_variance_days supplier_delay_days transport_delay_days customs_delay_days customs_delay_reason delivery_variance_days delay_causes on_time_dispatch on_time_delivery',
 'product_returns':'supplier_id purchase_order_id delivery_item_id batch_id sales_order_item_id',
 'supplier_evaluations':'purchase_order_id maximum_wait_days shipping_method rejection_reason order_quantity minimum_order_quantity excess_quantity discount_pct landed_unit_cost_kes total_landed_cost_kes inventory_unit_cost_kes excess_inventory_value_kes estimated_excess_stock_days estimated_holding_cost_kes estimated_obsolescence_cost_kes expected_defect_cost_kes expected_shortage_cost_kes expected_delay_cost_kes decision_cost_kes decision_cost_per_required_unit_kes planned_lead_time_days expected_delay_days risk_adjusted_lead_time_days',
}
DESC = {
 ('purchase_orders','status'):'OPEN, COMPLETE, CLOSED_SHORT, CLOSED_WITH_REJECTION or CLOSED_SHORT_WITH_REJECTION',
 ('purchase_orders','purchase_reason'):'OPENING_STOCK, REPLENISHMENT or BUY_TO_ORDER',
 ('customer_requests','status'):'FULFILLED, LOST, PARTIAL_LOST, PENDING or PARTIAL',
 ('customer_requests','quantity_fulfilled'):'Gross fulfilled units before customer returns',
 ('customer_requests','closed_at'):'Request closure timestamp; null while unresolved',
 ('customer_requests','cancellation_date'):'Last date customer is willing to wait under simulation rules',
 ('customer_requests','maximum_wait_days'):'Maximum customer waiting period in days',
 ('supplier_products','standard_lead_time_days'):'Reference lead time; for imports this is the sea freight baseline',
 ('purchase_order_items','request_id'):'Optional request link; currently not populated by the generator',
 ('stock_movements','source_line_id'):'Polymorphic source ID interpreted using source_transaction_type; no single FK',
 ('supplier_evaluations','decision_id'):'Groups candidate options for the same purchasing decision; not unique',
 ('supplier_evaluations','purchase_order_id'):'PO resulting from the decision, repeated on candidate rows; null when no supplier selected',
 ('supplier_evaluations','is_selected'):'True only for the winning candidate',
 ('supplier_evaluations','decision_cost_kes'):'Estimated landed cost plus modelled risk and excess-stock allowances; not actual expenditure',
 ('supplier_evaluations','rejection_reason'):'Pipe-separated infeasibility reasons; null for feasible candidates',
 ('purchase_order_costs','cost_status'):'Indicates estimated versus final cost record',
 ('purchase_order_costs','accepted_inventory_value_kes'):'Acquisition value assigned to accepted stock',
 ('purchase_order_costs','net_shipment_expenditure_kes'):'Shipment expenditure after assumed supplier credits',
 ('purchase_order_costs','quality_acquisition_loss_kes'):'Acquisition cost attributable to rejected units after assumed recovery',
 ('purchase_order_costs','storage_cost_kes'):'Customs-delay storage expense, excluded from inventory acquisition value',
 ('product_returns','return_type'):'CUSTOMER_RETURN or SUPPLIER_REJECTION',
 ('product_returns','refund_or_credit_kes'):'Customer refund or assumed supplier credit, depending on return type',
 ('product_returns','inventory_effect_units'):'Positive for restocked customer units; zero for rejected goods never admitted to inventory',
 ('product_returns','batch_id'):'Original batch for customer return; supplier rejection may reference accepted lot from same receipt, or be null',
 ('purchase_order_logistics','on_time_dispatch'):'Actual dispatch on or before expected dispatch; null if not observed',
 ('purchase_order_logistics','on_time_delivery'):'Actual receipt on or before expected receipt; null if not observed',
 ('open_supplier_deliveries','scheduled_receipt_date'):'Simulator scheduled receipt date; internal future outcome, not an observed actual',
 ('stock_balances','quantity_on_hand'):'Closing sellable units at cutoff; includes zero balances',
}

def dtype(c, inferred, prev):
    if c == 'id' or c.endswith('_id'): return 'UUID'
    if c.endswith('_date') or c in ('date','effective_from','effective_to'): return 'DATE'
    if c.endswith('_at'): return 'TIMESTAMPTZ'
    if c.startswith(('is_','on_time_','accepts_','willing_','batch_tracking_')) and not c.endswith('_probability'): return 'BOOLEAN'
    if c in ('currency','currency_code'): return 'CHAR(3)'
    if c=='country_code': return 'CHAR(2)'
    if c in ('manufacturer_batch_number','manufacturer_part_number'): return 'TEXT'
    if c in ('expected_daily_demand','estimated_excess_stock_days','expected_delay_days','chargeable_quantity'): return 'NUMERIC(20,6)'
    if c.endswith(('_kg','_m3','_cm','_probability')) or c=='exchange_rate': return 'NUMERIC(20,8)'
    if c.endswith('_pct'): return 'NUMERIC(12,4)'
    if c.endswith('_kes') or c in ('unit_price','total_price','total_amount','unit_purchase_price'): return 'NUMERIC(20,4)'
    if 'quantity' in c or c.endswith(('_days','_units','_count')) or c in ('safety_stock','reorder_level','purchase_orders_created'): return 'INTEGER'
    if prev: return prev['data_type']
    return {'str':'TEXT','object':'TEXT','bool':'BOOLEAN','int64':'INTEGER','float64':'NUMERIC(20,6)'}.get(inferred,'TEXT')

rows=[]
for s in schema:
    t,c = s['dataset'],s['column_name']; p=old.get((t,c),{})
    support=s['dataset_type']=='SIMULATION_PARAMETERS'
    key=[]
    if c in PK.get(t,('id',)): key.append('PK')
    if c in FK: key.append('FK '+FK[c])
    if t=='stock_movements' and c=='source_line_id': key=[]
    if 'UQ' in p.get('key_or_constraint',''):
        key.append(p['key_or_constraint'].split('UQ',1)[1].join(['UQ','']).strip())
    nullable = 'YES' if c in NULL.get(t,'').split() or p.get('nullable')=='YES' or int(s['sample_missing_count']) else 'NO'
    if 'PK' in key: nullable='NO'
    description = DESC.get((t,c),p.get('description') or c.replace('_',' ').capitalize())
    if support and t in ('demand_parameters','supplier_performance_profiles'): description += ' (simulation assumption, not observed performance)'
    rows.append(dict(table=t,grain=GRAIN.get(t,p.get('grain','One '+t.replace('_',' ')+' record')),source='Simulation support' if support else p.get('source','Simulation extension'),column=c,data_type=dtype(c,s['inferred_data_type'],p),key_or_constraint='; '.join(key),nullable=nullable,description=description,dataset_type=s['dataset_type'],sample_inferred_type=s['inferred_data_type'],sample_missing_count=s['sample_missing_count']))

# Validate every proposed FK target exists; source_line_id is polymorphic.
keys={(r['table'],r['column']) for r in rows}
for r in rows:
    for k in r['key_or_constraint'].split('; '):
        if k.startswith('FK '): assert tuple(k[3:].split('.')) in keys, (r,k)
by=defaultdict(list)
for r in rows: by[r['table']].append(r)
assert len(by)==34

# Generate readable subject-area diagrams with actual direct FK relationships.
groups={
 'Master data and sourcing':['companies','inventory_categories','units_of_measure','warehouses','catalogue_items','suppliers','customers','supplier_products','item_procurement_policies','inventory_reorder_settings'],
 'Procurement and logistics':['suppliers','catalogue_items','warehouses','purchase_orders','purchase_order_items','purchase_order_deliveries','purchase_order_delivery_items','purchase_order_logistics','purchase_order_costs','supplier_evaluations','customer_requests'],
 'Inventory, sales and returns':['customers','catalogue_items','warehouses','customer_requests','sales_orders','sales_order_items','sales_batch_allocations','product_batches','purchase_order_delivery_items','purchase_orders','suppliers','product_returns','stock_movements','stock_balances'],
}
lines=['# Consolidated ERD — final synthetic dataset','', 'Version 2 — observed CSV structure with proposed analytical database types and constraints. Not a production Tendaflow schema or migration.','', '200 SKUs · 30 suppliers · 1,000 customers · 3 warehouses · 2023–2025. 25 operational tables and 9 simulation support datasets.','', 'The schema report verifies column names, not full-column types, nullability or uniqueness. Proposed constraints must be confirmed in the subsequent audit.','']
for name,tables in groups.items():
    lines += ['## '+name,'','```mermaid','erDiagram']
    for t in tables:
        lines.append('    '+t+' {')
        for r in by[t]:
            k=r['key_or_constraint']; flags=','.join(f for f in ('PK','FK') if f in k)
            if flags: lines.append(f"        uuid {r['column']} {flags}")
        lines.append('    }')
    for t in tables:
        for r in by[t]:
            for k in r['key_or_constraint'].split('; '):
                if not k.startswith('FK '): continue
                parent=k[3:].split('.')[0]
                if parent not in tables: continue
                left='o|' if r['nullable']=='YES' else '||'
                right='o|' if PK.get(t,('id',))==(r['column'],) or 'UQ' in r['key_or_constraint'] else 'o{'
                lines.append(f'    {parent} {left}--{right} {t} : "{r["column"]}"')
    lines += ['```','']
lines += ['## Table grain and proposed keys','','| Dataset | Classification | Grain | Primary key |','|---|---|---|---|']
for t,rs in sorted(by.items()):
    lines.append(f"| `{t}` | {rs[0]['dataset_type']} | {rs[0]['grain']} | {', '.join(PK.get(t,('id',)))} |")
lines += ['', '## Complete proposed foreign key register','','| Child table | Column | Parent | Nullable |','|---|---|---|---|']
for r in rows:
    for k in r['key_or_constraint'].split('; '):
        if k.startswith('FK '): lines.append(f"| `{r['table']}` | `{r['column']}` | `{k[3:]}` | {r['nullable']} |")
lines += ['', '## Analytical safeguards','', '- Opening stock POs have no operational logistics or detailed cost records. Use left joins and exclude opening stock from operational supplier KPIs.', '- Aggregate supplier evaluations by decision before joining PO expenditure. Candidate costs are estimates, not spend.', '- Customer returns and supplier rejections share one table; rejected goods never enter stock. Customer refunds reduce revenue; resalable returns restore inventory.', '- Stock balances are derived at the cutoff, not a daily snapshot. Reconstruct historical balances from signed movements.', '- Source-line identifiers in stock movements are polymorphic; validate using source transaction type.', '- Do not treat simulation probabilities or future scheduled receipt dates as observed outcomes or forecasting inputs.', '- The historical design proposed separate logistics-event and return tables; these are replaced by purchase_order_logistics and product_returns in the actual export.', '- All quantities are base units. Monetary values in KES are distinct from original order currency; use exact decimal arithmetic.', '- The original model is Tendaflow-inspired; no private source code is reproduced and no claim is made that these simulation extensions exist in production.', '- Nullability and keys are proposed, pending full-data audit. Same-company and matching SKU/warehouse rules require additional validation.','']

# Write only after validation of the generated schema.
with (DOC/'data_dictionary.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
(DOC/'erd.md').write_text('\n'.join(lines),encoding='utf-8')
print(f'Documented {len(by)} datasets and {len(rows)} columns in {DOC}')
print('Proposed types and relationships generated; full-data verification pending.')

"""Phase 8.3–8.4: read-only, full-data quality and integrity audit.
Run from python/validation. Outputs compact CSV reports; never changes raw data.
"""
from pathlib import Path
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from uuid import UUID
import re
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data/raw'
OUT = ROOT / 'reports/data_quality'
OUT.mkdir(parents=True, exist_ok=True)
CHUNK = 50_000
D = pd.read_csv(ROOT / 'documentation/data_dictionary.csv', dtype=str, keep_default_na=False, encoding='utf-8-sig')
I = pd.read_csv(OUT / 'dataset_inventory.csv')
paths = {r.dataset: ROOT / r.file_path.replace('\\', '/') for r in I.itertuples()}
checks, columns = [], []

def record(table, check, failures, examined, note='', severity='ERROR'):
    checks.append(dict(dataset=table, check=check, examined=int(examined), failures=int(failures), status='PASS' if not failures else ('WARN' if severity=='WARNING' else 'FAIL'), note=note))

def read(t, cols=None):
    return pd.read_csv(paths[t], usecols=cols, dtype=str, keep_default_na=False)

# Cache only parent key columns; do not keep all tables in memory.
parents = set()
for x in D.key_or_constraint:
    for k in x.split(';'):
        if k.strip().startswith('FK '):
            parents.add(tuple(k.strip()[3:].split('.')))
parent_keys = {}
for t,c in sorted(parents):
    parent_keys[t,c] = set(read(t,[c])[c]) - {''}

uuid_pattern = r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'

def invalid_values(s, typ):
    s = s[s.ne('')]
    if typ=='UUID': return int((~s.str.fullmatch(uuid_pattern)).sum())
    if typ=='BOOLEAN': return int((~s.str.lower().isin(['true','false'])).sum())
    if typ=='DATE':
        return int((~s.str.fullmatch(r'\d{4}-\d{2}-\d{2}') | pd.to_datetime(s,format='%Y-%m-%d',errors='coerce').isna()).sum())
    if typ=='TIMESTAMPTZ':
        parsed = pd.to_datetime(s,errors='coerce',utc=True,format='mixed')
        return int((parsed.isna() | ~s.str.contains(r'(?:Z|[+-]\d{2}:?\d{2})$',regex=True)).sum())
    if typ=='INTEGER' or typ.startswith('NUMERIC'):
        # Numeric CSV columns can contain 12.0 for nullable whole quantities.
        n = pd.to_numeric(s,errors='coerce')
        bad = n.isna() | n.isin([float('inf'),float('-inf')])
        if typ=='INTEGER': bad |= n.mod(1).ne(0)
        return int(bad.sum())
    if typ.startswith('CHAR('): return int(s.str.len().ne(int(typ[5:-1])).sum())
    return 0

for t, definition in D.groupby('table',sort=False):
    expected = list(definition.column)
    pk = [r.column for r in definition.itertuples() if 'PK' in r.key_or_constraint.split('; ')]
    uq = set()
    for r in definition.itertuples():
        for k in r.key_or_constraint.split(';'):
            k=k.strip()
            if k=='UQ': uq.add((r.column,))
            elif k.startswith('UQ '): uq.add(tuple(x.strip() for x in k[3:].split(',')))
    if t=='stock_balances': uq.add(('company_id','item_id','warehouse_id','batch_id'))
    if t=='stock_movements': uq.add(('posting_key',))
    keys = ([tuple(pk)] if pk else []) + sorted(uq-set([tuple(pk)]))
    seen = {k:set() for k in keys}
    duplicate = defaultdict(int); blankkeys=defaultdict(int)
    missing=defaultdict(int); invalid=defaultdict(int); orphan=defaultdict(int)
    total=0
    actual=list(pd.read_csv(paths[t],nrows=0).columns)
    record(t,'schema_columns',len(set(expected)^set(actual)),len(expected))
    if set(expected)!=set(actual):
        print(f'{t}: schema mismatch; remaining table tests skipped'); continue
    for chunk in pd.read_csv(paths[t],dtype=str,keep_default_na=False,chunksize=CHUNK):
        total+=len(chunk)
        for r in definition.itertuples():
            s=chunk[r.column]
            missing[r.column]+=int(s.eq('').sum())
            invalid[r.column]+=invalid_values(s,r.data_type)
            for k in r.key_or_constraint.split(';'):
                k=k.strip()
                if k.startswith('FK '):
                    parent=tuple(k[3:].split('.'))
                    orphan[r.column]+=int((s.ne('') & ~s.isin(parent_keys[parent])).sum())
        for k in keys:
            for v in chunk[list(k)].itertuples(index=False,name=None):
                if '' in v:
                    blankkeys[k]+=1; continue
                if v in seen[k]: duplicate[k]+=1
                else: seen[k].add(v)
    record(t,'row_count_vs_inventory',abs(total-int(I.loc[I.dataset.eq(t),'row_count'].iloc[0])),total)
    for k in keys:
        record(t,'duplicate_key:'+','.join(k),duplicate[k],total)
        if k==tuple(pk): record(t,'blank_primary_key',blankkeys[k],total)
    for r in definition.itertuples():
        c=r.column
        columns.append(dict(dataset=t,column=c,rows=total,missing=missing[c],missing_pct=round(100*missing[c]/total,4) if total else 0,proposed_nullable=r.nullable,proposed_type=r.data_type,invalid_type=invalid[c],orphan_fk=orphan[c]))
        if r.nullable=='NO': record(t,'required:'+c,missing[c],total)
        record(t,'type:'+c,invalid[c],total-missing[c])
        if 'FK ' in r.key_or_constraint: record(t,'foreign_key:'+c,orphan[c],total-missing[c])
    print(f'Inspected {t:<38} {total:>10,} rows',flush=True)

# Business rules: use narrow projections rather than full tables.
def nums(df, *cols):
    for c in cols: df[c]=pd.to_numeric(df[c],errors='raise')
    return df

def rule(t,name,bad,note='',severity='ERROR'):
    record(t,name,int(bad.sum()),len(bad),note,severity)

req=nums(read('customer_requests',['id','quantity_requested','quantity_fulfilled','quantity_lost','status']), 'quantity_requested','quantity_fulfilled','quantity_lost')
pend=nums(read('pending_requests',['request_id','outstanding_quantity']),'outstanding_quantity').set_index('request_id').outstanding_quantity
remaining=req.id.map(pend).fillna(0)
rule('customer_requests','demand_reconciliation',req.quantity_requested.ne(req.quantity_fulfilled+req.quantity_lost+remaining))
rule('customer_requests','nonnegative_quantities',(req[['quantity_requested','quantity_fulfilled','quantity_lost']]<0).any(axis=1)|req.quantity_requested.le(0))
rule('customer_requests','allowed_status',~req.status.isin(['FULFILLED','LOST','PARTIAL_LOST','PENDING','PARTIAL']))
status_expected=pd.Series('PENDING',index=req.index)
status_expected.loc[req.quantity_fulfilled.gt(0)&remaining.gt(0)]='PARTIAL'
status_expected.loc[remaining.eq(0)&req.quantity_lost.gt(0)]='LOST'
status_expected.loc[remaining.eq(0)&req.quantity_lost.gt(0)&req.quantity_fulfilled.gt(0)]='PARTIAL_LOST'
status_expected.loc[remaining.eq(0)&req.quantity_lost.eq(0)]='FULFILLED'
rule('customer_requests','status_vs_quantities',req.status.ne(status_expected))
sale=nums(read('sales_order_items',['id','request_id','quantity','unit_price_kes']),'quantity')
rule('customer_requests','fulfilled_vs_sales',req.quantity_fulfilled.ne(req.id.map(sale.groupby('request_id').quantity.sum()).fillna(0)))
alloc=nums(read('sales_batch_allocations',['sales_order_item_id','batch_id','quantity','unit_cost_kes']),'quantity')
rule('sales_order_items','allocation_quantity',sale.quantity.ne(sale.id.map(alloc.groupby('sales_order_item_id').quantity.sum()).fillna(0)))
rule('sales_order_items','positive_quantity',sale.quantity.le(0))
rule('sales_batch_allocations','positive_quantity',alloc.quantity.le(0))
receipt=nums(read('purchase_order_delivery_items',['id','purchase_order_item_id','quantity_received','quantity_accepted','quantity_rejected','quantity_damaged']),'quantity_received','quantity_accepted','quantity_rejected','quantity_damaged')
rule('purchase_order_delivery_items','inspection_reconciliation',receipt.quantity_received.ne(receipt.quantity_accepted+receipt.quantity_rejected+receipt.quantity_damaged))
rule('purchase_order_delivery_items','nonnegative_quantities',(receipt.filter(like='quantity_')<0).any(axis=1))
pi=nums(read('purchase_order_items',['id','purchase_order_id','quantity','total_price']),'quantity')
rule('purchase_order_items','received_not_above_ordered',pi.id.map(receipt.groupby('purchase_order_item_id').quantity_received.sum()).fillna(0).gt(pi.quantity))
batch=nums(read('product_batches',['id','delivery_item_id','quantity_accepted','landed_unit_cost_kes']),'quantity_accepted')
rule('purchase_order_delivery_items','accepted_vs_batches',receipt.quantity_accepted.ne(receipt.id.map(batch.groupby('delivery_item_id').quantity_accepted.sum()).fillna(0)))
rule('product_batches','positive_quantity',batch.quantity_accepted.le(0))
keys=['company_id','item_id','warehouse_id','batch_id']
mov=nums(read('stock_movements',keys+['quantity_base','movement_type','source_transaction_type','source_line_id','posted_at','id']),'quantity_base')
bal=nums(read('stock_balances',keys+['quantity_on_hand']),'quantity_on_hand')
ledger=mov.groupby(keys).quantity_base.sum().rename('ledger')
closing=bal.groupby(keys).quantity_on_hand.sum().rename('reported')
comp=pd.concat([ledger,closing],axis=1)
rule('stock_balances','ledger_vs_closing',comp.ledger.isna()|comp.reported.isna()|comp.ledger.ne(comp.reported))
rule('stock_balances','nonnegative_closing',bal.quantity_on_hand.lt(0))
rule('stock_movements','movement_sign',~((mov.movement_type.eq('SALE')&mov.quantity_base.lt(0))|(mov.movement_type.isin(['GOODS_RECEIPT','CUSTOMER_RETURN'])&mov.quantity_base.gt(0))))
for typ,parent in [('PURCHASE_ORDER_DELIVERY_ITEM','purchase_order_delivery_items'),('SALES_ORDER_ITEM','sales_order_items'),('PRODUCT_RETURN','product_returns')]:
    m=mov.source_transaction_type.eq(typ)
    p=parent_keys.get((parent,'id'))
    if p is None: p=set(read(parent,['id']).id)
    rule('stock_movements','polymorphic_source:'+typ,~mov.loc[m,'source_line_id'].isin(p))
rule('stock_movements','known_source_type',~mov.source_transaction_type.isin(['PURCHASE_ORDER_DELIVERY_ITEM','SALES_ORDER_ITEM','PRODUCT_RETURN']))
# Stable ordering of simultaneous postings: receipt and return precede sale.
chron=mov.sort_values(['posted_at','id'])
running=chron.groupby(keys).quantity_base.cumsum()
rule('stock_movements','negative_running_batch_stock',running.lt(0),'Uses timestamp and ID tie break; investigate simultaneous postings if flagged.')
# Exact monetary totals using Decimal, not binary floating point.
def sumproduct(df,q,p):
    return sum((Decimal(str(a))*Decimal(str(b)) for a,b in zip(df[q],df[p])),Decimal(0))
po=read('purchase_orders',['id','status','purchase_reason','total_amount'])
po_line_total=pi.assign(value=pi.total_price.map(Decimal)).groupby('purchase_order_id').value.sum()
rule('purchase_orders','header_vs_line_value',po.total_amount.map(Decimal).ne(po.id.map(po_line_total)))
openids=set(read('open_supplier_deliveries',['purchase_order_id']).purchase_order_id)
rule('purchase_orders','open_order_register',po.status.eq('OPEN').ne(po.id.isin(openids)))
log=read('purchase_order_logistics',['purchase_order_id','shipping_method','on_time_dispatch','on_time_delivery','actual_dispatch_date','expected_dispatch_date','actual_receipt_date','expected_receipt_date','customs_delay_days','receipt_status'])
operational=set(po.loc[po.purchase_reason.ne('OPENING_STOCK'),'id'])
record('purchase_order_logistics','coverage_operational_po',len(operational^set(log.purchase_order_id)),len(operational))
for label,actual,expected in [('dispatch','actual_dispatch_date','expected_dispatch_date'),('delivery','actual_receipt_date','expected_receipt_date')]:
    observed=log[actual].ne(''); flag=log['on_time_'+label].str.lower()
    rule('purchase_order_logistics',label+'_flag_vs_dates', (observed & flag.ne((log[actual]<=log[expected]).map({True:'true',False:'false'})))|(~observed&flag.ne('')))
rule('purchase_order_logistics','actual_milestones_after_cutoff',log.actual_dispatch_date.gt('2025-12-31')|log.actual_receipt_date.gt('2025-12-31'))
ret=nums(read('product_returns',['id','return_type','quantity','refund_or_credit_kes','inventory_effect_units','batch_id','sales_order_item_id','delivery_item_id']),'quantity','inventory_effect_units')
customer=ret.return_type.eq('CUSTOMER_RETURN'); supplier=ret.return_type.eq('SUPPLIER_REJECTION')
rule('product_returns','conditional_links_and_stock_effect',~(customer|supplier)|(customer&(ret.batch_id.eq('')|ret.sales_order_item_id.eq('')|ret.inventory_effect_units.ne(ret.quantity)))|(supplier&(ret.delivery_item_id.eq('')|ret.inventory_effect_units.ne(0))))
rule('purchase_order_delivery_items','supplier_returns_vs_rejections',receipt.quantity_rejected.ne(receipt.id.map(ret.loc[supplier].groupby('delivery_item_id').quantity.sum()).fillna(0)))
rule('sales_order_items','returns_not_above_sales',sale.id.map(ret.loc[customer].groupby('sales_order_item_id').quantity.sum()).fillna(0).gt(sale.quantity))
# Check selected option once per successful decision, and never select infeasible option.
ev=read('supplier_evaluations',['decision_id','purchase_order_id','decision_status','is_selected','is_feasible'])
selected=ev.is_selected.str.lower().eq('true'); feasible=ev.is_feasible.str.lower().eq('true')
rule('supplier_evaluations','selected_feasible',selected&~feasible)
counts=selected.groupby(ev.decision_id).sum(); successful=ev.groupby('decision_id').decision_status.first().eq('SUPPLIER_SELECTED')
rule('supplier_evaluations','one_winner_per_successful_decision',counts.ne(successful.astype(int)))
record('supplier_evaluations','selected_po_coverage',len(operational^set(ev.loc[selected,'purchase_order_id'])),len(operational))
# Gross and net financial reconciliation from the exported ledger.
batch_cost=batch.set_index('id').landed_unit_cost_kes
bal['cost']=bal.batch_id.map(batch_cost)
ret_customer=ret.loc[customer].copy(); ret_customer['cost']=ret_customer.batch_id.map(batch_cost)
acquisitions=sumproduct(batch,'quantity_accepted','landed_unit_cost_kes')
gross_cogs=sumproduct(alloc,'quantity','unit_cost_kes')
return_cost=sumproduct(ret_customer,'quantity','cost')
closing_value=sumproduct(bal,'quantity_on_hand','cost')
gross_revenue=sumproduct(sale,'quantity','unit_price_kes')
refunds=sum(ret_customer.refund_or_credit_kes.map(Decimal),Decimal(0))
net_cogs=gross_cogs-return_cost
record('financials','inventory_value_reconciliation',int(acquisitions-closing_value!=net_cogs),1,f'Difference KES {acquisitions-closing_value-net_cogs}')
metrics={'requested_units':int(req.quantity_requested.sum()),'fulfilled_units':int(req.quantity_fulfilled.sum()),'lost_units':int(req.quantity_lost.sum()),'pending_units':int(remaining.sum()),'closing_units':int(bal.quantity_on_hand.sum()),'gross_revenue_kes':gross_revenue,'refunds_kes':refunds,'net_revenue_kes':gross_revenue-refunds,'net_cogs_kes':net_cogs,'gross_profit_kes':gross_revenue-refunds-net_cogs,'closing_inventory_kes':closing_value}
for k,v in log.shipping_method.value_counts().items(): metrics['shipments_'+k]=int(v)
metrics['customs_delayed_shipments']=int(pd.to_numeric(log.customs_delay_days,errors='coerce').gt(0).sum())
result=pd.DataFrame(checks); result.to_csv(OUT/'quality_checks.csv',index=False)
pd.DataFrame(columns).to_csv(OUT/'column_quality.csv',index=False)
pd.DataFrame(metrics.items(),columns=['metric','value']).to_csv(OUT/'audit_metrics.csv',index=False)
print('\nAUDIT SUMMARY'); print(result.status.value_counts().to_string())
print('\nFAILED / WARNING CHECKS'); print(result.loc[result.status.ne('PASS')].to_string(index=False))
print('\nKEY METRICS'); print(pd.Series(metrics).to_string())
print('\nReports written to',OUT)
print('Raw data unchanged. Investigate flagged checks before cleaning; proposed constraints may need correction.')

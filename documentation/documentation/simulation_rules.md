# Simulation business rules

Version 1 — proposed, synthetic ERP dataset. All numerical targets and distributions are modelling assumptions, not historical Bernold records or industry averages.

## Scope and scale

- One fictional Kenyan spare parts distributor, three warehouses/sales sites, 1 January 2023–31 December 2025 inclusive, KES reporting currency, Africa/Nairobi business dates.
- Targets: 3,000 distinct SKUs, 150 fictional suppliers, approximately 20,000 purchase orders and at least 500,000 combined records. Actual volumes depend on feasible demand and replenishment; report actual counts and do not pad data.
- Generate with Python using a fixed seed (42), deterministic UUIDs, configuration parameters and chronological events. Keep raw CSV exports immutable; record seed, parameters, version and cutoff in the generation manifest. No real customer or supplier data.
- Use a single base unit per SKU (piece, bottle, pack, etc.). No live Tendaflow connection, no copied proprietary code. Start with zero stock and seed initial inventory using simulated purchase orders and receipts, not unexplained balances.

## 1. Master data and demand

- Product families: vehicle and motorcycle electrical parts, brakes, filters, belts, bearings, tyres/tubes, fasteners, adhesives, lubricants and heavy equipment sensors, filters, bucket pins and tooth adapters. Expand SKU count through plausible size, packaging and compatibility variants; do not imply manufacturer certification.
- Frequent demand for bolts, washers, bulbs, indicators and selected motorcycle parts; irregular specialist excavator demand; selected oils sourced on request. These are experience-informed starting hypotheses, not predetermined analytical classifications.
- Proposed initial demand mix: 25% frequent, 50% intermittent, 25% rare SKUs; adjust event rates in a pilot. Model heterogeneous quantities and customer types, moderate weekday effects and random demand variation. Do not infer seasonal effects as real-world facts.
- Include an early speculative purchasing episode for specialist parts, followed by a policy shift toward recurring demand and buy-to-order. Timing and magnitudes are simulation parameters; avoid making every supplier or SKU follow an identical pattern.
- Supplier-product options must exist before orders are issued. Model alternative sources, MOQ, prices, lead times and currency. Prefer local sourcing for common parts and occasional China sourcing for specialist components. Supplier names are fictional. Master quotes are current at cutoff; purchase line prices preserve actual historical transactions.

## 2. Procurement and receipts

- One PO per supplier, destination and currency; multiple SKU lines and partial receipts allowed. Purchase quantities meet MOQ unless deliberately modelled as a documented exception. Use positive quantities/prices and round line totals consistently. PO total equals sum of lines; exchange rate is KES per foreign currency unit, 1 for KES.
- Local sourcing: generally same day, with occasional 1–2 day delay. International sourcing: normal 30–45 days; delayed scenarios 45–75 days, including customs. These ranges are proposed assumptions based on the user's experience, not measured distributions. Generate ready, dispatch, customs (imports only) and arrival milestones in order; same-day collection may have identical timestamps. Record transport responsibility; distinguish supplier readiness from buyer/transport/customs delays.
- Preserve original requested and agreed delivery dates; agreed date must be established before delivery. Never revise the baseline retrospectively to improve performance. Receipt quantity is split into mutually exclusive accepted, rejected and damaged units; sum must equal received quantity. No overreceipt in version 1. Accepted quantities create lots and positive stock movements; rejected/damaged-at-receipt stock never enters sellable inventory.
- Partial or late receipts are valid. Complete means cumulative accepted quantity meets every ordered line (unless explicitly cancelled); receipt of rejected units alone is not completion. At cutoff, leave outstanding POs open/partial; do not fabricate future receipts. A replacement receipt may be permitted only if cumulative physical receipt cap is relaxed and documented; version 1 instead leaves short acceptance open or cancels remainder by cancelling the order. Avoid cancelling fully accepted orders.

## 3. Inventory and replenishment

- Policies are effective-dated per SKU/site, with no overlaps. ROP: trigger when sellable on-hand plus outstanding accepted-quantity expectation minus reserved demand is at or below threshold; order at least desired quantity and MOQ. Derive thresholds using demand estimates, expected lead time and safety stock. Depletion: trigger at zero inventory position; buy-to-order: trigger on accepted customer request, not automatic stock replenishment. Prevent repeated orders for the same unmet need; reserve received buy-to-order quantities for intended customer until fulfilled/cancelled.
- Include some delayed reordering and speculative purchases as controlled exceptions; log purchase reason. Do not assume all simulated decisions are optimal.
- Maintain lot-level FIFO by receipt time. Stock movements use signed base units: GOODS_RECEIPT positive, SALE negative, CUSTOMER_RETURN positive only for restockable units, SUPPLIER_RETURN negative only if units were in sellable stock. Version 1 omits transfers and arbitrary adjustments to simplify reconciliation. Damaged customer returns remain outside sellable stock; supplier return of such units has no further sellable decrement.
- Every accepted receipt lot has an internal unique batch reference even when commercial batch tracking is not required. Allocate landed cost per accepted lot using historical PO exchange rate and documented inbound cost assumptions. If rejected goods are credited, allocate costs consistently; version 1 uses purchase unit price converted to KES plus a simulated per-unit inbound cost (local 0–3%, import 5–20% of converted purchase price). Do not represent these rates as actual tariffs. Round costs consistently.
- Derive stock balances from the signed ledger. No negative lot/site balances at any event. Calculate historical daily or monthly balances by rolling forward the ledger, including zero-stock periods for active stocked SKUs. Closing inventory value is sum of remaining lot quantity × landed unit cost.

## 4. Sales and demand

- Create observed requests before fulfilment. Capture requested quantity, available unreserved quantity and quoted price. Fulfil from stock immediately where possible; otherwise customer may wait, accept partial fulfilment or abandon the request. Local buy-to-order can be collected same day; imported orders take longer and require willingness to wait.
- Split fulfilment into sale lines linked to request; immediate fulfilment uses the same request event/time (or explicitly same-day if timestamp precision changes and is documented). Record outstanding and lost quantities separately. At cutoff: requested = fulfilled original sale quantity + lost + pending. Free replacements do not count as demand or revenue. No fictitious pre-opening lost-sales records; unobserved demand remains unknown.
- Sale quantities must equal batch allocation quantities. Allocations use FIFO available lots at the sales site; cost is the lot's historical unit cost. Selling price varies by SKU and time; use nonnegative prices and plausible markup ranges as configurable assumptions, not claimed historical margins.

## 5. Quality and returns

- Inspect receipt quantities, packaging, physical condition and specification. Simulate occasional quantity discrepancies, wrong specifications, damage and latent quality defects. Proposed pilot parameters: ordinary supplier receipt defect probability 0.5–2%, elevated-risk suppliers 3–8%; post-sale defect returns generated from sold units with batch-level variation and realistic reporting delays. Calibrate during pilot, not as real supplier statistics.
- Returns reference actual sales allocations; cumulative returned units cannot exceed allocation quantity. Record confirmed defect separately from other return reasons. Refund or free replacement, not both for the same returned units in version 1. Pending resolution allowed at cutoff. Replacement lines have zero price and must allocate real stock; replacement quantities reconcile to the corresponding return.
- Supplier returns reference source delivery line, and accepted lot/customer return where relevant. Prevent double returns and double stock deductions. Returns from rejected stock cannot exceed rejected/damaged quantity; accepted-lot supplier returns cannot exceed eligible remaining or customer-returned units. Record actual recovery at cutoff, transport and handling costs; no assumed full recovery.
- Trace supplier through sale allocation → batch → receipt line → PO line/header → supplier. A source link is not proof of who caused a defect. Reputational damage is qualitative only.

## 6. Analysis definitions

| Metric | Definition |
|---|---|
| Procurement lead time | Calendar days from issue to first receipt or full accepted completion, reported separately |
| Delivery delay | Actual receipt date minus agreed date; positive values indicate lateness |
| On-time delivery | Completed POs fully accepted by agreed date / completed POs with agreed dates; separately report overdue open orders |
| Receipt rejection rate | (Rejected + damaged units) / received units; report damage separately too |
| Immediate fill rate | Original demand units fulfilled at request time / requested units |
| Overall fulfilment rate | Original demand units fulfilled by cutoff / requested units |
| Lost sales rate | Confirmed lost units / requested units; pending is not lost |
| Potential lost revenue | Lost units × quoted KES unit price; not lost profit |
| Post-sale defect return rate | Confirmed defective returned units / sold units for the same sales cohort and supplier, observing returns through cutoff; disclose right-censoring |
| Inventory turnover | Cost of original goods sold net of relevant returns / average inventory value over the same period; document treatment of replacements separately |
| Inventory ageing | Closing stock quantity and value grouped by days since source receipt |
| Movement classification | Propose fast/slow/non-moving using observed sales frequency and recency; set thresholds after inspecting demand; non-moving does not prove obsolete |
| Supplier return recovery | Actual recovery / eligible returned acquisition value; separate transport and handling |

Use consistent time windows, SKU/site grains and denominator rules; undefined rates are null, not zero. Avoid joining header totals across multiple lines without aggregation. Calculate financial measures in KES. Report quality costs by component (refunds, replacement acquisition cost, incremental handling, transport, supplier credits); avoid double-counting refunds, COGS and write-offs. Do not infer actual company profitability, causal effects or reputation losses from synthetic records.

## 7. Validation before analysis

- Validate primary keys, all foreign keys, composite uniqueness and same-company consistency against the dictionary. Match product/site/order IDs along each chain and validate polymorphic movement sources.
- Check chronological order, cutoff, receipt quantity reconciliation, PO total reconciliation, lot acceptance sums, sale allocation sums, return/replacement limits and demand reconciliation. No negative inventory at any point; ledger sums match closing balances exactly within documented rounding tolerance.
- Validate policy dates, MOQ, active sourcing at order time, cost/currency values and no duplicate postings. Preserve missing optional fields as null, not arbitrary zeros.
- Run a small pilot first; inspect event distributions and a complete trace from one request to procurement, receipt, sale and return. Only then scale up. Record failed tests, fix generation logic and rerun with the same seed. Publish a validation summary and actual table row counts.
- No deliberate data corruption in raw version 1. Realistic operational exceptions (late receipts, defects, lost requests) are distinct from invalid records. If a later cleaning exercise is desired, make a separate labelled copy.

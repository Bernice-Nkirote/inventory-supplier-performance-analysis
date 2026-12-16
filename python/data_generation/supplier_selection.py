"""Rule-based supplier selection for the synthetic inventory simulation."""
import math
import random

from config import RANDOM_SEED
from replenishment import money
from landed_cost import calculate_landed_cost
from logistics import calculate_planned_stages, LOGISTICS_PROFILES, CUSTOMS_PROFILE

rng = random.Random(RANDOM_SEED + 10)
REFERENCE_USD_RATE = 130
ANNUAL_HOLDING_COST_RATE = 0.20
EXCESS_INVENTORY_RISK_RATE = 0.10


def calculate_quantity_discount(quantity, country_code):
    tiers = [(500, 8), (100, 5), (20, 2)] if country_code == 'CN' else [(500, 5), (100, 3), (20, 1)]
    return next((discount for threshold, discount in tiers if quantity >= threshold), 0)


def estimate_delivery_risk(planned, supplier_profile, country_code):
    transport = LOGISTICS_PROFILES[planned['shipping_method']]
    lead = sum(planned[k] for k in ('preparation_days', 'freight_days', 'customs_days', 'domestic_transport_days'))
    supplier_delay = (1 - float(supplier_profile['on_time_dispatch_probability'])) * (1 + int(supplier_profile['max_dispatch_delay_days'])) / 2
    transport_delay = transport['transport_delay_probability'] * (1 + transport['max_transport_delay_days']) / 2
    customs_delay = 0
    if country_code == 'CN':
        customs_delay = CUSTOMS_PROFILE['delay_probability'] * (CUSTOMS_PROFILE['minimum_delay_days'] + CUSTOMS_PROFILE['maximum_delay_days']) / 2
    delay = supplier_delay + transport_delay + customs_delay
    return {'planned_lead_time_days': lead, 'expected_delay_days': round(delay, 2), 'risk_adjusted_lead_time_days': lead + math.ceil(delay)}


def evaluate_supplier_option(source, supplier_profile, product_logistics,
                             required_quantity, country_code, shipping_method,
                             purchase_reason, expected_daily_demand,
                             maximum_wait_days=None, selling_price_kes=None,
                             maximum_budget_kes=None, exchange_rate_usd=REFERENCE_USD_RATE):
    order_quantity = max(int(required_quantity), int(source['minimum_order_quantity']))
    excess_quantity = order_quantity - required_quantity
    discount_pct = calculate_quantity_discount(order_quantity, country_code)
    cost = calculate_landed_cost(
        quantity=order_quantity, unit_purchase_price=source['unit_purchase_price'],
        currency_code=source['currency_code'], exchange_rate=exchange_rate_usd if country_code == 'CN' else 1,
        country_code=country_code, shipping_method=shipping_method,
        product_logistics=product_logistics, discount_pct=discount_pct)
    planned = calculate_planned_stages(country_code, source['standard_lead_time_days'], purchase_reason, shipping_method=shipping_method)
    delivery = estimate_delivery_risk(planned, supplier_profile, country_code)
    unit_cost = float(cost['landed_unit_cost_kes'])
    total = float(cost['total_landed_cost_kes'])
    excess_value = excess_quantity * unit_cost
    excess_days = excess_quantity / expected_daily_demand if expected_daily_demand > 0 else (365 if excess_quantity else 0)
    exposure = min(excess_days / 365, 1)
    holding = excess_value * ANNUAL_HOLDING_COST_RATE * exposure
    obsolescence = excess_value * EXCESS_INVENTORY_RISK_RATE * exposure
    defects = total * float(supplier_profile['defect_probability'])
    shortage = total * float(supplier_profile['incomplete_order_probability']) * 0.15
    delay = total * ANNUAL_HOLDING_COST_RATE * delivery['expected_delay_days'] / 365
    reasons = []
    if maximum_wait_days is not None and delivery['risk_adjusted_lead_time_days'] > maximum_wait_days:
        reasons.append('CUSTOMER_DEADLINE')
    if maximum_budget_kes is not None and total > maximum_budget_kes:
        reasons.append('BUDGET_EXCEEDED')
    if purchase_reason == 'BUY_TO_ORDER' and selling_price_kes is not None:
        if unit_cost >= float(selling_price_kes):
            reasons.append('UNPROFITABLE_UNIT')
        if total > required_quantity * float(selling_price_kes):
            reasons.append('EXCESS_PURCHASE_COMMITMENT')
    decision = total + holding + obsolescence + defects + shortage + delay
    return {
        'supplier_id': source['supplier_id'], 'item_id': source['item_id'],
        'country_code': country_code, 'shipping_method': shipping_method,
        'required_quantity': required_quantity, 'order_quantity': order_quantity,
        'minimum_order_quantity': source['minimum_order_quantity'], 'excess_quantity': excess_quantity,
        'discount_pct': discount_pct, 'landed_unit_cost_kes': money(unit_cost),
        'total_landed_cost_kes': money(total, '0.01'), 'inventory_unit_cost_kes': cost['inventory_unit_cost_kes'],
        'excess_inventory_value_kes': money(excess_value, '0.01'),
        'estimated_excess_stock_days': round(excess_days, 2),
        'estimated_holding_cost_kes': money(holding, '0.01'),
        'estimated_obsolescence_cost_kes': money(obsolescence, '0.01'),
        'expected_defect_cost_kes': money(defects, '0.01'),
        'expected_shortage_cost_kes': money(shortage, '0.01'),
        'expected_delay_cost_kes': money(delay, '0.01'),
        'decision_cost_kes': money(decision, '0.01'),
        'decision_cost_per_required_unit_kes': money(decision / required_quantity),
        **delivery, 'is_feasible': not reasons, 'rejection_reason': '|'.join(reasons) if reasons else None,
        'source': source.copy(), 'cost_breakdown': cost,
    }


def select_supplier(sources, supplier_profiles, supplier_countries, product_logistics,
                    required_quantity, purchase_reason, expected_daily_demand,
                    maximum_wait_days=None, selling_price_kes=None,
                    maximum_budget_kes=None, exchange_rate_usd=REFERENCE_USD_RATE):
    assert required_quantity > 0 and int(required_quantity) == required_quantity
    assert expected_daily_demand >= 0
    candidates = []
    for source in sources:
        if not source.get('is_active', True):
            continue
        sid = source['supplier_id']
        profile = supplier_profiles[sid]
        country = supplier_countries[sid]
        # Draw availability once per supplier, not per shipping method.
        if rng.random() >= float(profile['availability_probability']):
            candidates.append({'supplier_id': sid, 'item_id': source['item_id'], 'country_code': country,
                               'shipping_method': None, 'required_quantity': required_quantity,
                               'is_feasible': False, 'rejection_reason': 'SUPPLIER_UNAVAILABLE'})
            continue
        methods = ['LOCAL'] if country == 'KE' else ['EXPRESS_COURIER', 'AIR_FREIGHT', 'SEA_FREIGHT']
        for method in methods:
            candidates.append(evaluate_supplier_option(source, profile, product_logistics,
                required_quantity, country, method, purchase_reason, expected_daily_demand,
                maximum_wait_days, selling_price_kes, maximum_budget_kes, exchange_rate_usd))
    feasible = [c for c in candidates if c['is_feasible']]
    selected = min(feasible, key=lambda c: (c['decision_cost_kes'], c['risk_adjusted_lead_time_days'], c['supplier_id'])) if feasible else None
    return {'status': 'SUPPLIER_SELECTED' if selected is not None else 'NO_FEASIBLE_SUPPLIER', 'selected': selected, 'candidates': candidates}


if __name__ == '__main__':
    product = {'gross_weight_kg': 0.25, 'package_volume_m3': 0.000576}
    local = dict(supplier_id='LOCAL-001', item_id='TEST-SENSOR', unit_purchase_price=8500,
                 currency_code='KES', minimum_order_quantity=1, standard_lead_time_days=0, is_active=True)
    china = dict(supplier_id='CHINA-001', item_id='TEST-SENSOR', unit_purchase_price=35,
                 currency_code='USD', minimum_order_quantity=5, standard_lead_time_days=35, is_active=True)
    profile = dict(availability_probability=1.0, on_time_dispatch_probability=0.98,
                   early_dispatch_probability=0.30, defect_probability=0.005,
                   incomplete_order_probability=0.02, max_dispatch_delay_days=3, max_early_dispatch_days=5)
    profiles = {s['supplier_id']: profile.copy() for s in (local, china)}
    countries = {'LOCAL-001': 'KE', 'CHINA-001': 'CN'}

    def run_test(name, quantity, reason, expected_supplier=None, wait=None,
                 available_sources=None, selling_price=None, budget=None, daily_demand=5):
        result = select_supplier([local, china] if available_sources is None else available_sources,
                                 profiles, countries, product, quantity, reason, daily_demand,
                                 wait, selling_price, budget)
        selected = result['selected']
        print('\n' + name)
        print('Status:', result['status'])
        assert (selected['supplier_id'] if selected else None) == expected_supplier, result
        if selected:
            for field in ('supplier_id', 'shipping_method', 'order_quantity', 'total_landed_cost_kes',
                          'planned_lead_time_days', 'risk_adjusted_lead_time_days'):
                print(f'{field}: {selected[field]}')
        print('Test passed.')
        return result

    run_test('TEST 1 - Urgent local purchase', 1, 'BUY_TO_ORDER', 'LOCAL-001', wait=2, selling_price=15000)
    run_test('TEST 2 - Economical bulk import', 100, 'REPLENISHMENT', 'CHINA-001')
    result = run_test('TEST 3 - Specialist import', 5, 'BUY_TO_ORDER', 'CHINA-001', wait=30,
                      available_sources=[china], selling_price=15000, daily_demand=0.05)
    assert result['selected']['shipping_method'] != 'SEA_FREIGHT'
    run_test('TEST 4 - Unachievable customer deadline', 1, 'BUY_TO_ORDER', wait=2, available_sources=[china], selling_price=15000)
    run_test('TEST 5 - Excessive specialist MOQ', 1, 'BUY_TO_ORDER', wait=60, available_sources=[china], selling_price=15000, daily_demand=0.05)
    run_test('TEST 6 - Insufficient purchasing budget', 100, 'REPLENISHMENT', budget=5000)
    for p in profiles.values():
        p['availability_probability'] = 0
    run_test('TEST 7 - Suppliers unavailable', 10, 'REPLENISHMENT')
    print('\nAll supplier selection validation checks passed.')

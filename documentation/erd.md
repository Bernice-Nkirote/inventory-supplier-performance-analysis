# Consolidated ERD — final synthetic dataset

Version 2 — observed CSV structure with proposed analytical database types and constraints. Not a production Tendaflow schema or migration.

200 SKUs · 30 suppliers · 1,000 customers · 3 warehouses · 2023–2025. 25 operational tables and 9 simulation support datasets.

The schema report verifies column names, not full-column types, nullability or uniqueness. Proposed constraints must be confirmed in the subsequent audit.

## Master data and sourcing

```mermaid
erDiagram
    companies {
        uuid id PK
    }
    inventory_categories {
        uuid id PK
        uuid company_id FK
    }
    units_of_measure {
        uuid id PK
        uuid company_id FK
    }
    warehouses {
        uuid id PK
        uuid company_id FK
    }
    catalogue_items {
        uuid id PK
        uuid company_id FK
        uuid category_id FK
        uuid base_uom_id FK
        uuid preferred_supplier_id FK
    }
    suppliers {
        uuid id PK
        uuid company_id FK
    }
    customers {
        uuid id PK
        uuid company_id FK
    }
    supplier_products {
        uuid supplier_id PK,FK
        uuid item_id PK,FK
    }
    item_procurement_policies {
        uuid id PK
        uuid item_id FK
        uuid warehouse_id FK
    }
    inventory_reorder_settings {
        uuid id PK
        uuid policy_id FK
        uuid company_id FK
        uuid item_id FK
        uuid warehouse_id FK
    }
    companies ||--o{ inventory_categories : "company_id"
    companies ||--o{ units_of_measure : "company_id"
    companies ||--o{ warehouses : "company_id"
    companies ||--o{ catalogue_items : "company_id"
    inventory_categories ||--o{ catalogue_items : "category_id"
    units_of_measure ||--o{ catalogue_items : "base_uom_id"
    suppliers o|--o{ catalogue_items : "preferred_supplier_id"
    companies ||--o{ suppliers : "company_id"
    companies ||--o{ customers : "company_id"
    suppliers ||--o{ supplier_products : "supplier_id"
    catalogue_items ||--o{ supplier_products : "item_id"
    catalogue_items ||--o{ item_procurement_policies : "item_id"
    warehouses ||--o{ item_procurement_policies : "warehouse_id"
    item_procurement_policies ||--o| inventory_reorder_settings : "policy_id"
    companies ||--o{ inventory_reorder_settings : "company_id"
    catalogue_items ||--o{ inventory_reorder_settings : "item_id"
    warehouses ||--o{ inventory_reorder_settings : "warehouse_id"
```

## Procurement and logistics

```mermaid
erDiagram
    suppliers {
        uuid id PK
        uuid company_id FK
    }
    catalogue_items {
        uuid id PK
        uuid company_id FK
        uuid category_id FK
        uuid base_uom_id FK
        uuid preferred_supplier_id FK
    }
    warehouses {
        uuid id PK
        uuid company_id FK
    }
    purchase_orders {
        uuid id PK
        uuid company_id FK
        uuid supplier_id FK
        uuid warehouse_id FK
    }
    purchase_order_items {
        uuid id PK
        uuid company_id FK
        uuid purchase_order_id FK
        uuid catalogue_item_id FK
        uuid request_id FK
    }
    purchase_order_deliveries {
        uuid id PK
        uuid company_id FK
        uuid purchase_order_id FK
        uuid warehouse_id FK
    }
    purchase_order_delivery_items {
        uuid id PK
        uuid company_id FK
        uuid delivery_id FK
        uuid purchase_order_item_id FK
        uuid catalogue_item_id FK
    }
    purchase_order_logistics {
        uuid purchase_order_id PK,FK
        uuid supplier_id FK
    }
    purchase_order_costs {
        uuid purchase_order_id PK,FK
    }
    supplier_evaluations {
        uuid id PK
        uuid warehouse_id FK
        uuid purchase_order_id FK
        uuid supplier_id FK
        uuid item_id FK
    }
    customer_requests {
        uuid id PK
        uuid customer_id FK
        uuid item_id FK
        uuid warehouse_id FK
    }
    suppliers o|--o{ catalogue_items : "preferred_supplier_id"
    suppliers ||--o{ purchase_orders : "supplier_id"
    warehouses ||--o{ purchase_orders : "warehouse_id"
    purchase_orders ||--o{ purchase_order_items : "purchase_order_id"
    catalogue_items ||--o{ purchase_order_items : "catalogue_item_id"
    customer_requests o|--o{ purchase_order_items : "request_id"
    purchase_orders ||--o{ purchase_order_deliveries : "purchase_order_id"
    warehouses ||--o{ purchase_order_deliveries : "warehouse_id"
    purchase_order_deliveries ||--o{ purchase_order_delivery_items : "delivery_id"
    purchase_order_items ||--o{ purchase_order_delivery_items : "purchase_order_item_id"
    catalogue_items ||--o{ purchase_order_delivery_items : "catalogue_item_id"
    purchase_orders ||--o| purchase_order_logistics : "purchase_order_id"
    suppliers ||--o{ purchase_order_logistics : "supplier_id"
    purchase_orders ||--o| purchase_order_costs : "purchase_order_id"
    warehouses ||--o{ supplier_evaluations : "warehouse_id"
    purchase_orders o|--o{ supplier_evaluations : "purchase_order_id"
    suppliers ||--o{ supplier_evaluations : "supplier_id"
    catalogue_items ||--o{ supplier_evaluations : "item_id"
    catalogue_items ||--o{ customer_requests : "item_id"
    warehouses ||--o{ customer_requests : "warehouse_id"
```

## Inventory, sales and returns

```mermaid
erDiagram
    customers {
        uuid id PK
        uuid company_id FK
    }
    catalogue_items {
        uuid id PK
        uuid company_id FK
        uuid category_id FK
        uuid base_uom_id FK
        uuid preferred_supplier_id FK
    }
    warehouses {
        uuid id PK
        uuid company_id FK
    }
    customer_requests {
        uuid id PK
        uuid customer_id FK
        uuid item_id FK
        uuid warehouse_id FK
    }
    sales_orders {
        uuid id PK
        uuid customer_id FK
        uuid warehouse_id FK
    }
    sales_order_items {
        uuid id PK
        uuid sales_order_id FK
        uuid item_id FK
        uuid request_id FK
    }
    sales_batch_allocations {
        uuid id PK
        uuid sales_order_item_id FK
        uuid batch_id FK
    }
    product_batches {
        uuid id PK
        uuid item_id FK
        uuid delivery_item_id FK
    }
    purchase_order_delivery_items {
        uuid id PK
        uuid company_id FK
        uuid delivery_id FK
        uuid purchase_order_item_id FK
        uuid catalogue_item_id FK
    }
    purchase_orders {
        uuid id PK
        uuid company_id FK
        uuid supplier_id FK
        uuid warehouse_id FK
    }
    suppliers {
        uuid id PK
        uuid company_id FK
    }
    product_returns {
        uuid id PK
        uuid item_id FK
        uuid warehouse_id FK
        uuid supplier_id FK
        uuid purchase_order_id FK
        uuid delivery_item_id FK
        uuid batch_id FK
        uuid sales_order_item_id FK
    }
    stock_movements {
        uuid id PK
        uuid company_id FK
        uuid item_id FK
        uuid warehouse_id FK
        uuid batch_id FK
    }
    stock_balances {
        uuid company_id FK
        uuid item_id FK
        uuid warehouse_id FK
        uuid batch_id FK
        uuid id PK
    }
    suppliers o|--o{ catalogue_items : "preferred_supplier_id"
    customers ||--o{ customer_requests : "customer_id"
    catalogue_items ||--o{ customer_requests : "item_id"
    warehouses ||--o{ customer_requests : "warehouse_id"
    customers ||--o{ sales_orders : "customer_id"
    warehouses ||--o{ sales_orders : "warehouse_id"
    sales_orders ||--o{ sales_order_items : "sales_order_id"
    catalogue_items ||--o{ sales_order_items : "item_id"
    customer_requests o|--o{ sales_order_items : "request_id"
    sales_order_items ||--o{ sales_batch_allocations : "sales_order_item_id"
    product_batches ||--o{ sales_batch_allocations : "batch_id"
    catalogue_items ||--o{ product_batches : "item_id"
    purchase_order_delivery_items ||--o{ product_batches : "delivery_item_id"
    catalogue_items ||--o{ purchase_order_delivery_items : "catalogue_item_id"
    suppliers ||--o{ purchase_orders : "supplier_id"
    warehouses ||--o{ purchase_orders : "warehouse_id"
    catalogue_items ||--o{ product_returns : "item_id"
    warehouses ||--o{ product_returns : "warehouse_id"
    suppliers o|--o{ product_returns : "supplier_id"
    purchase_orders o|--o{ product_returns : "purchase_order_id"
    purchase_order_delivery_items o|--o{ product_returns : "delivery_item_id"
    product_batches o|--o{ product_returns : "batch_id"
    sales_order_items o|--o{ product_returns : "sales_order_item_id"
    catalogue_items ||--o{ stock_movements : "item_id"
    warehouses ||--o{ stock_movements : "warehouse_id"
    product_batches ||--o{ stock_movements : "batch_id"
    catalogue_items ||--o{ stock_balances : "item_id"
    warehouses ||--o{ stock_balances : "warehouse_id"
    product_batches ||--o{ stock_balances : "batch_id"
```

## Table grain and proposed keys

| Dataset | Classification | Grain | Primary key |
|---|---|---|---|
| `catalogue_items` | MASTER_DATA | One SKU | id |
| `companies` | MASTER_DATA | One fictional business | id |
| `customer_demand_events` | SIMULATION_PARAMETERS | One generated customer demand event | id |
| `customer_requests` | TRANSACTION_DATA | One observed customer request for one SKU | id |
| `customers` | MASTER_DATA | One fictional customer | id |
| `daily_operations_summary` | SIMULATION_PARAMETERS | One simulation day | date |
| `demand_parameters` | SIMULATION_PARAMETERS | One SKU-warehouse demand assumption | item_id, warehouse_id |
| `inventory_categories` | MASTER_DATA | One product category | id |
| `inventory_reorder_settings` | REFERENCE_DATA | One ROP policy version | id |
| `item_procurement_policies` | REFERENCE_DATA | One SKU-warehouse policy version | id |
| `open_supplier_deliveries` | SIMULATION_PARAMETERS | One outstanding PO line at cutoff | purchase_order_item_id |
| `opening_inventory_plan` | SIMULATION_PARAMETERS | One SKU-warehouse opening stock plan | item_id, warehouse_id |
| `pending_requests` | SIMULATION_PARAMETERS | One outstanding customer request at cutoff | request_id |
| `product_batches` | TRANSACTION_DATA | One internal receipt lot | id |
| `product_logistics_parameters` | SIMULATION_PARAMETERS | One SKU physical logistics profile | item_id |
| `product_returns` | TRANSACTION_DATA | One customer return or supplier rejection event | id |
| `product_sourcing_profiles` | SIMULATION_PARAMETERS | One SKU sourcing classification | item_id |
| `purchase_order_costs` | TRANSACTION_DATA | One operational PO cost record (estimated or final) | purchase_order_id |
| `purchase_order_deliveries` | TRANSACTION_DATA | One goods receipt for one PO | id |
| `purchase_order_delivery_items` | TRANSACTION_DATA | One inspected receipt line | id |
| `purchase_order_items` | TRANSACTION_DATA | One purchase order line | id |
| `purchase_order_logistics` | TRANSACTION_DATA | One operational PO logistics record | purchase_order_id |
| `purchase_orders` | TRANSACTION_DATA | One order to one supplier and warehouse | id |
| `sales_batch_allocations` | TRANSACTION_DATA | One sale line allocation to one lot | id |
| `sales_order_items` | TRANSACTION_DATA | One sold SKU line | id |
| `sales_orders` | TRANSACTION_DATA | One recorded customer sale | id |
| `stock_balances` | TRANSACTION_DATA | One lot-site sellable balance at cutoff | id |
| `stock_movements` | TRANSACTION_DATA | One signed stock event for one lot and site | id |
| `supplier_evaluations` | TRANSACTION_DATA | One candidate supplier and shipping option per purchasing decision | id |
| `supplier_performance_profiles` | SIMULATION_PARAMETERS | One supplier simulation behaviour profile | supplier_id |
| `supplier_products` | REFERENCE_DATA | One supplier-SKU sourcing option | supplier_id, item_id |
| `suppliers` | MASTER_DATA | One supplier | id |
| `units_of_measure` | MASTER_DATA | One unit | id |
| `warehouses` | MASTER_DATA | One warehouse | id |

## Complete proposed foreign key register

| Child table | Column | Parent | Nullable |
|---|---|---|---|
| `catalogue_items` | `company_id` | `companies.id` | NO |
| `catalogue_items` | `category_id` | `inventory_categories.id` | NO |
| `catalogue_items` | `base_uom_id` | `units_of_measure.id` | NO |
| `catalogue_items` | `preferred_supplier_id` | `suppliers.id` | YES |
| `customer_requests` | `customer_id` | `customers.id` | NO |
| `customer_requests` | `item_id` | `catalogue_items.id` | NO |
| `customer_requests` | `warehouse_id` | `warehouses.id` | NO |
| `customers` | `company_id` | `companies.id` | NO |
| `inventory_categories` | `company_id` | `companies.id` | NO |
| `inventory_reorder_settings` | `policy_id` | `item_procurement_policies.id` | NO |
| `inventory_reorder_settings` | `company_id` | `companies.id` | NO |
| `inventory_reorder_settings` | `item_id` | `catalogue_items.id` | NO |
| `inventory_reorder_settings` | `warehouse_id` | `warehouses.id` | NO |
| `item_procurement_policies` | `item_id` | `catalogue_items.id` | NO |
| `item_procurement_policies` | `warehouse_id` | `warehouses.id` | NO |
| `product_batches` | `item_id` | `catalogue_items.id` | NO |
| `product_batches` | `delivery_item_id` | `purchase_order_delivery_items.id` | NO |
| `product_returns` | `item_id` | `catalogue_items.id` | NO |
| `product_returns` | `warehouse_id` | `warehouses.id` | NO |
| `product_returns` | `supplier_id` | `suppliers.id` | YES |
| `product_returns` | `purchase_order_id` | `purchase_orders.id` | YES |
| `product_returns` | `delivery_item_id` | `purchase_order_delivery_items.id` | YES |
| `product_returns` | `batch_id` | `product_batches.id` | YES |
| `product_returns` | `sales_order_item_id` | `sales_order_items.id` | YES |
| `purchase_order_costs` | `purchase_order_id` | `purchase_orders.id` | NO |
| `purchase_order_deliveries` | `company_id` | `companies.id` | NO |
| `purchase_order_deliveries` | `purchase_order_id` | `purchase_orders.id` | NO |
| `purchase_order_deliveries` | `warehouse_id` | `warehouses.id` | NO |
| `purchase_order_delivery_items` | `company_id` | `companies.id` | NO |
| `purchase_order_delivery_items` | `delivery_id` | `purchase_order_deliveries.id` | NO |
| `purchase_order_delivery_items` | `purchase_order_item_id` | `purchase_order_items.id` | NO |
| `purchase_order_delivery_items` | `catalogue_item_id` | `catalogue_items.id` | NO |
| `purchase_order_items` | `company_id` | `companies.id` | NO |
| `purchase_order_items` | `purchase_order_id` | `purchase_orders.id` | NO |
| `purchase_order_items` | `catalogue_item_id` | `catalogue_items.id` | NO |
| `purchase_order_items` | `request_id` | `customer_requests.id` | YES |
| `purchase_order_logistics` | `purchase_order_id` | `purchase_orders.id` | NO |
| `purchase_order_logistics` | `supplier_id` | `suppliers.id` | NO |
| `purchase_orders` | `company_id` | `companies.id` | NO |
| `purchase_orders` | `supplier_id` | `suppliers.id` | NO |
| `purchase_orders` | `warehouse_id` | `warehouses.id` | NO |
| `sales_batch_allocations` | `sales_order_item_id` | `sales_order_items.id` | NO |
| `sales_batch_allocations` | `batch_id` | `product_batches.id` | NO |
| `sales_order_items` | `sales_order_id` | `sales_orders.id` | NO |
| `sales_order_items` | `item_id` | `catalogue_items.id` | NO |
| `sales_order_items` | `request_id` | `customer_requests.id` | YES |
| `sales_orders` | `customer_id` | `customers.id` | NO |
| `sales_orders` | `warehouse_id` | `warehouses.id` | NO |
| `customer_demand_events` | `customer_id` | `customers.id` | NO |
| `customer_demand_events` | `item_id` | `catalogue_items.id` | NO |
| `customer_demand_events` | `warehouse_id` | `warehouses.id` | NO |
| `demand_parameters` | `item_id` | `catalogue_items.id` | NO |
| `demand_parameters` | `warehouse_id` | `warehouses.id` | NO |
| `open_supplier_deliveries` | `purchase_order_id` | `purchase_orders.id` | NO |
| `open_supplier_deliveries` | `purchase_order_item_id` | `purchase_order_items.id` | NO |
| `open_supplier_deliveries` | `supplier_id` | `suppliers.id` | NO |
| `open_supplier_deliveries` | `item_id` | `catalogue_items.id` | NO |
| `open_supplier_deliveries` | `warehouse_id` | `warehouses.id` | NO |
| `opening_inventory_plan` | `item_id` | `catalogue_items.id` | NO |
| `opening_inventory_plan` | `warehouse_id` | `warehouses.id` | NO |
| `opening_inventory_plan` | `supplier_id` | `suppliers.id` | NO |
| `pending_requests` | `request_id` | `customer_requests.id` | NO |
| `pending_requests` | `customer_id` | `customers.id` | NO |
| `pending_requests` | `item_id` | `catalogue_items.id` | NO |
| `pending_requests` | `warehouse_id` | `warehouses.id` | NO |
| `product_logistics_parameters` | `item_id` | `catalogue_items.id` | NO |
| `product_sourcing_profiles` | `item_id` | `catalogue_items.id` | NO |
| `supplier_performance_profiles` | `supplier_id` | `suppliers.id` | NO |
| `stock_balances` | `company_id` | `companies.id` | NO |
| `stock_balances` | `item_id` | `catalogue_items.id` | NO |
| `stock_balances` | `warehouse_id` | `warehouses.id` | NO |
| `stock_balances` | `batch_id` | `product_batches.id` | NO |
| `stock_movements` | `company_id` | `companies.id` | NO |
| `stock_movements` | `item_id` | `catalogue_items.id` | NO |
| `stock_movements` | `warehouse_id` | `warehouses.id` | NO |
| `stock_movements` | `batch_id` | `product_batches.id` | NO |
| `supplier_evaluations` | `warehouse_id` | `warehouses.id` | NO |
| `supplier_evaluations` | `purchase_order_id` | `purchase_orders.id` | YES |
| `supplier_evaluations` | `supplier_id` | `suppliers.id` | NO |
| `supplier_evaluations` | `item_id` | `catalogue_items.id` | NO |
| `supplier_products` | `supplier_id` | `suppliers.id` | NO |
| `supplier_products` | `item_id` | `catalogue_items.id` | NO |
| `suppliers` | `company_id` | `companies.id` | NO |
| `units_of_measure` | `company_id` | `companies.id` | NO |
| `warehouses` | `company_id` | `companies.id` | NO |

## Analytical safeguards

- Opening stock POs have no operational logistics or detailed cost records. Use left joins and exclude opening stock from operational supplier KPIs.
- Aggregate supplier evaluations by decision before joining PO expenditure. Candidate costs are estimates, not spend.
- Customer returns and supplier rejections share one table; rejected goods never enter stock. Customer refunds reduce revenue; resalable returns restore inventory.
- Stock balances are derived at the cutoff, not a daily snapshot. Reconstruct historical balances from signed movements.
- Source-line identifiers in stock movements are polymorphic; validate using source transaction type.
- Do not treat simulation probabilities or future scheduled receipt dates as observed outcomes or forecasting inputs.
- The historical design proposed separate logistics-event and return tables; these are replaced by purchase_order_logistics and product_returns in the actual export.
- All quantities are base units. Monetary values in KES are distinct from original order currency; use exact decimal arithmetic.
- The original model is Tendaflow-inspired; no private source code is reproduced and no claim is made that these simulation extensions exist in production.
- Nullability and keys are proposed, pending full-data audit. Same-company and matching SKU/warehouse rules require additional validation.

# Consolidated ERD

Version 1 — proposed analytics database, not a production schema or migration.

Source review: private model declarations in models.zip (company.py, inventory_master.py, supplier.py, inventory_reorder.py, inventory_stock.py, purchase_order.py, purchase_order_item.py, purchase_order_delivery.py) and schemas.zip (po_items_schema.py, po_delivery_schema.py, inventory_stock_schema.py). No private source code is reproduced. The CSV defines the simulation contract; types, nullability and omitted operational columns may differ from Tendaflow.

## Full logical model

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
    purchase_orders {
        uuid id PK
        uuid company_id FK
        uuid supplier_id FK
        uuid warehouse_id FK
    }
    customer_requests {
        uuid id PK
        uuid customer_id FK
        uuid item_id FK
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
    supplier_logistics_events {
        uuid id PK
        uuid delivery_id FK
    }
    product_batches {
        uuid id PK
        uuid item_id FK
        uuid delivery_item_id FK
    }
    customers {
        uuid id PK
        uuid company_id FK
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
    customer_returns {
        uuid id PK
        uuid sales_batch_allocation_id FK
        uuid replacement_sales_item_id FK
    }
    purchase_order_returns {
        uuid id PK
        uuid delivery_item_id FK
        uuid batch_id FK
        uuid customer_return_id FK
    }
    stock_movements {
        uuid id PK
        uuid company_id FK
        uuid item_id FK
        uuid warehouse_id FK
        uuid batch_id FK
    }
    stock_balances {
        uuid id PK
        uuid company_id FK
        uuid item_id FK
        uuid warehouse_id FK
        uuid batch_id FK
    }
    companies ||--o{ inventory_categories : "company_id"
    companies ||--o{ units_of_measure : "company_id"
    companies ||--o{ suppliers : "company_id"
    companies ||--o{ catalogue_items : "company_id"
    inventory_categories ||--o{ catalogue_items : "category_id"
    units_of_measure ||--o{ catalogue_items : "base_uom_id"
    suppliers o|--o{ catalogue_items : "preferred_supplier_id"
    companies ||--o{ warehouses : "company_id"
    suppliers ||--o{ supplier_products : "supplier_id"
    catalogue_items ||--o{ supplier_products : "item_id"
    catalogue_items ||--o{ item_procurement_policies : "item_id"
    warehouses ||--o{ item_procurement_policies : "warehouse_id"
    item_procurement_policies ||--o| inventory_reorder_settings : "policy_id"
    companies ||--o{ inventory_reorder_settings : "company_id"
    catalogue_items ||--o{ inventory_reorder_settings : "item_id"
    warehouses ||--o{ inventory_reorder_settings : "warehouse_id"
    companies ||--o{ purchase_orders : "company_id"
    suppliers ||--o{ purchase_orders : "supplier_id"
    warehouses ||--o{ purchase_orders : "warehouse_id"
    customers ||--o{ customer_requests : "customer_id"
    catalogue_items ||--o{ customer_requests : "item_id"
    warehouses ||--o{ customer_requests : "warehouse_id"
    companies ||--o{ purchase_order_items : "company_id"
    purchase_orders ||--o{ purchase_order_items : "purchase_order_id"
    catalogue_items ||--o{ purchase_order_items : "catalogue_item_id"
    customer_requests o|--o{ purchase_order_items : "request_id"
    companies ||--o{ purchase_order_deliveries : "company_id"
    purchase_orders ||--o{ purchase_order_deliveries : "purchase_order_id"
    warehouses ||--o{ purchase_order_deliveries : "warehouse_id"
    companies ||--o{ purchase_order_delivery_items : "company_id"
    purchase_order_deliveries ||--o{ purchase_order_delivery_items : "delivery_id"
    purchase_order_items ||--o{ purchase_order_delivery_items : "purchase_order_item_id"
    catalogue_items ||--o{ purchase_order_delivery_items : "catalogue_item_id"
    purchase_order_deliveries ||--o{ supplier_logistics_events : "delivery_id"
    catalogue_items ||--o{ product_batches : "item_id"
    purchase_order_delivery_items ||--o{ product_batches : "delivery_item_id"
    companies ||--o{ customers : "company_id"
    customers ||--o{ sales_orders : "customer_id"
    warehouses ||--o{ sales_orders : "warehouse_id"
    sales_orders ||--o{ sales_order_items : "sales_order_id"
    catalogue_items ||--o{ sales_order_items : "item_id"
    customer_requests o|--o{ sales_order_items : "request_id"
    sales_order_items ||--o{ sales_batch_allocations : "sales_order_item_id"
    product_batches ||--o{ sales_batch_allocations : "batch_id"
    sales_batch_allocations ||--o{ customer_returns : "sales_batch_allocation_id"
    sales_order_items o|--o| customer_returns : "replacement_sales_item_id"
    purchase_order_delivery_items ||--o{ purchase_order_returns : "delivery_item_id"
    product_batches o|--o{ purchase_order_returns : "batch_id"
    customer_returns o|--o{ purchase_order_returns : "customer_return_id"
    companies ||--o{ stock_movements : "company_id"
    catalogue_items ||--o{ stock_movements : "item_id"
    warehouses ||--o{ stock_movements : "warehouse_id"
    product_batches ||--o{ stock_movements : "batch_id"
    companies ||--o{ stock_balances : "company_id"
    catalogue_items ||--o{ stock_balances : "item_id"
    warehouses ||--o{ stock_balances : "warehouse_id"
    product_batches ||--o{ stock_balances : "batch_id"
```

## Table groups and row grain

| Table | Origin | Grain |
|---|---|---|
| `companies` | Tendaflow: company.py | One fictional business |
| `inventory_categories` | Tendaflow: inventory_master.py | One product category |
| `units_of_measure` | Tendaflow: inventory_master.py | One unit |
| `suppliers` | Adapted: supplier.py | One supplier |
| `catalogue_items` | Tendaflow: inventory_master.py (subset) | One SKU |
| `warehouses` | Tendaflow: inventory_master.py | One warehouse |
| `supplier_products` | Extension | One supplier-SKU sourcing option |
| `item_procurement_policies` | Extension | One SKU-warehouse policy version |
| `inventory_reorder_settings` | Adapted: inventory_reorder.py | One ROP policy version |
| `purchase_orders` | Adapted: purchase_order.py | One order to one supplier and warehouse |
| `customer_requests` | Extension | One observed customer request for one SKU |
| `purchase_order_items` | Adapted: purchase_order_item.py | One purchase order line |
| `purchase_order_deliveries` | Tendaflow: purchase_order_delivery.py (subset) | One goods receipt for one PO |
| `purchase_order_delivery_items` | Tendaflow: purchase_order_delivery.py (subset) | One inspected receipt line |
| `supplier_logistics_events` | Extension | One logistics milestone for a receipt |
| `product_batches` | Extension; batch_reference inspired by inventory_stock.py | One internal receipt lot |
| `customers` | Extension | One fictional customer |
| `sales_orders` | Extension | One customer sale or replacement |
| `sales_order_items` | Extension | One sold SKU line |
| `sales_batch_allocations` | Extension | One sale line allocation to one lot |
| `customer_returns` | Extension | One return against one sale allocation |
| `purchase_order_returns` | Adapted: purchase_order_delivery.py | One supplier return line |
| `stock_movements` | Adapted: inventory_stock.py | One signed stock event for one lot and site |
| `stock_balances` | Adapted: inventory_stock.py | One lot-site sellable balance at cutoff |

## Design decisions

- One company, three sites; no users, approvals, invoices, serial tracking, storage locations or alternative units in this first simulation. All quantities are in base units; these exclusions keep the analytics scope manageable.
- One receipt belongs to one PO. Multiple receipts and lots are supported. Each PO line has an explicit catalogue SKU, unlike the reviewed PO item model.
- All accepted units have an internal receipt lot even if a manufacturer batch is not recorded. The simulation tracks sale allocations to lots. No claim is made that this is currently implemented in Tendaflow.
- Stock movements use a simplified signed ledger and simulation-specific SALE and CUSTOMER_RETURN codes; the reviewed Tendaflow constraint does not contain these codes. Polymorphic source_line_id is checked by generator/validation rather than a single FK.
- Inventory balances are derived, not independently generated. One balance per item, warehouse and batch. Reorder settings are versioned through the policy extension.
- Use FIFO lot costing and a single currency conversion rate per PO; acquisition costs in KES. No accounting profit or cash-flow statement is implied.
- Supplier recovery, return transport and handling costs are simulation extensions. Customer replacements are zero-price sale lines linked to returns, not new demand.
- Same-company consistency, matching SKU/site across linked records, nonnegative quantities, unique composite keys and date constraints require additional SQL/validation rules.
- The diagram is logical; source code, migrations and service logic were not executed.

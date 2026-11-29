# Native Multi-UoM — Odoo 20 — 2026-11-29

Decision: use native UoM and product packaging, no custom addon at this stage.
Requirements: arbitrary purchase units, product-specific conversion, multiple packaging choices, at least three levels, purchase-unit pricing, base-unit inventory and costing. No hardcoded packaging names.

## Verified functional tests (temporary records, rolled back)
- Native uom.uom relative_factor and relative_uom_id support chained conversion; product template uom_ids associates packaging; supplierinfo.uom_id and purchase line allowed_uom_ids support purchase selection.
- Synthetic tests: same-name units with factors 150 and 250 to grams; bottle 750 to ml and 500 to grams; carton of 12 bottles converts two cartons to 18000 ml. All passed.
- Synthetic PO: two cartons at 450000 each, subtotal 900000, base quantity 18000, base unit price 50. All passed.
- Vendor pricelist automatically supplied price; PO confirmed, receipt done in base ml, on-hand 18000, average cost 50. All passed. Rollback reported for each test.
- Active UoM count 23, archived 16. Expiration module installed.

## Operating rule
Create distinct UoM records for differing conversion factors and associate only applicable units with products. Do not edit factors or reference chains already used in transactions; create new records instead. Historical protection is an operating rule, not yet a verified system guard.

## Pending
Repeated-purchase weighted AVCO, perpetual accounting journal integration, historical conversion protection, GUI usability and detailed imported master reconciliation. Revisit custom addon only if native behavior cannot satisfy business requirements.
Next: warehouse and internal locations, category accounting mapping, product master, integration tests.

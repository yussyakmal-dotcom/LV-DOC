# Mixed UoM Receipt — target 20.0.2.0.0

Status: design; integration not yet implemented or tested.

Native baseline: https://github.com/odoo/odoo/tree/f4c36c3f59a31fa01e6bf6f47e479caec95f13d1

## Requirements
- Manual mixed receipt quantities are nonnegative integers; blank means zero. Reject fractional inputs, never coerce or round. SOP uses smaller units (e.g. grams instead of fractional kg).
- LOCKED: Product Unit precision = 0 across all forms. Never increase it. All quantity input must be whole units; reject rather than silently round. SOP uses smaller units. Internal exact arithmetic may be used to check conversion, but persisted transaction quantities must be integers.
- Per stock move, use product/company-specific active conversion definitions and base unit. Do not pool distinct purchase lines. Preserve historical PO unit factors.
- Keep demand, purchase link, price and native stock/backorder/costing engines unchanged by input helper. Apply actual quantity through native move quantity inverse, not direct quant writes.
- Explicitly distinguish unentered moves from zero confirmed receipt; native pre-validation can auto-pick reserved quantities. Do not auto-validate.
- Native `_prepare_qty_received` rounds done moves into PO UoM. Therefore a large-unit native PO cannot represent arbitrary partial receipts at precision 0. Proposed architecture: preserve commercial packaging quantity, unit and price as metadata; use base UoM and integer quantity for native PO, receipt, backorder and bill. Review price, tax, discount and supplier pricing before enabling; reject unrepresentable values rather than alter amounts. Existing confirmed PO lines require separate transition policy; never rewrite historical transactions automatically.
- Scope initial helper to ordinary supplier incoming PO moves without lot/serial, owner or package allocation; these complex flows retain native detailed operations pending explicit testing. Restrict access to authorized stock users and company; no elevated stock writes.
- Test full, partial, zero, repeated receipt, backorder, multiple PO lines same SKU, archived mapping, invalid input, precision mismatch, permissions, stock and AVCO, vendor bill. No production validation until test DB identified.

Example: 3 boxes of 500 pieces ordered, 3 rolls of 50 plus 7 pieces received = 157 pieces, remaining 1343 pieces. Native transaction quantities should be 1500 ordered, 157 received, 1343 outstanding, all in pieces. No fractional box quantity is persisted. Live Odoo SQL and ORM both confirmed Product Unit = 0. Earlier external psql showed 2; discrepancy unresolved. No database setting change authorized.

## Superseding decision — 20.0.2.3.0
The two-table and replacement-Operations workflows are rejected. Restore native Receipt Operations, native Quantity in the base UoM, and native validation, reservation and backorders. Optional per-row Calculator is informational only: blank inputs are zero, quantities must be nonnegative integers, exact base total is displayed; operator manually enters this total in native Quantity. No calculator write to stock move, no automatic validation, no mandatory calculator use. Retain legacy input rows as inactive historical metadata, never apply or delete them automatically. Preserve PO normalization and commercial print behavior. Product Unit precision remains 0. Test candidate, not yet verified in browser.

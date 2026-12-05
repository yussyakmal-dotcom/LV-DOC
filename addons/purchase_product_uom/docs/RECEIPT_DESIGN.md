# Mixed UoM Receipt — target 20.0.2.0.0

Status: design; integration not yet implemented or tested.

Native baseline: https://github.com/odoo/odoo/tree/f4c36c3f59a31fa01e6bf6f47e479caec95f13d1

## Requirements
- Manual mixed receipt quantities are nonnegative integers; blank means zero. Reject fractional inputs, never coerce or round. SOP uses smaller units (e.g. grams instead of fractional kg).
- Keep internal decimal precision; no global precision change without separate impact review.
- Per stock move, use product/company-specific active conversion definitions and base unit. Do not pool distinct purchase lines. Preserve historical PO unit factors.
- Keep demand, purchase link, price and native stock/backorder/costing engines unchanged by input helper. Apply actual quantity through native move quantity inverse, not direct quant writes.
- Explicitly distinguish unentered moves from zero confirmed receipt; native pre-validation can auto-pick reserved quantities. Do not auto-validate.
- Check exact conversion and representability at configured Product Unit precision before applying, including PO receipt and backorder quantities. Native `_compute_quantity` defaults to rounding, and `_prepare_qty_received` rounds each done move into PO UoM. Test vendor bill quantity precision separately. Never silently round physical quantities.
- Scope initial helper to ordinary supplier incoming PO moves without lot/serial, owner or package allocation; these complex flows retain native detailed operations pending explicit testing. Restrict access to authorized stock users and company; no elevated stock writes.
- Test full, partial, zero, repeated receipt, backorder, multiple PO lines same SKU, archived mapping, invalid input, precision mismatch, permissions, stock and AVCO, vendor bill. No production validation until test DB identified.

Example: 3 boxes of 500 pieces ordered, 3 rolls of 50 plus 7 pieces received = 157 pieces, remaining 1343 pieces. PO equivalent 0.314 box; two decimal places cannot represent it exactly. Read live precision before deciding the implementation policy; no change to global precision is authorized.

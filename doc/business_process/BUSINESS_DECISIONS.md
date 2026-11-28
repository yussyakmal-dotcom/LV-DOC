# Business decisions — Phase 01
2026-11-28. Approved requirements in chat; implementation pending.
- BD-001–003: scalable multi-outlet; new outlets via configuration, no hard-coded outlet IDs.
- BD-004: centralized procurement and supplier receiving at designated hub; distribute internally to satellite outlets.
- BD-005–007: hybrid production, transfers of raw materials and WIP between outlets; production capabilities may change.
- BD-008: finished goods transfers proposed, not explicitly approved.
- BD-009: Sales is core scope for B2B pastry white label.
- BD-010: supplier-owned consignment sales supported; POS ownership and settlement/accounting to be tested.
- BD-011–012: single legal entity and one accounting approved; multi-warehouse per outlet approved. Analytic outlet/channel reporting remains proposed.
- BD-013: hybrid replenishment, manual request plus stock-based suggestion; avoid duplicate demand; approval/merging mechanics pending.
- BD-014–015: purchasing multi-UoM; stock and consumption use smallest practical base unit.
- BD-016: hybrid inventory consumption proposed, awaiting approval.
- BD-017–019: support three purchase unit levels; use concept of existing YA addon as reference, independent Odoo 20 addon named lv_purchase_multi_uom. Other lv_ names are candidates, not development approvals.

Public document deliberately omits actual outlet identities and sensitive operational examples. No actual master data or prices. No database changes made by recording decisions.

2026-11-29 update:
- BD-020–023: one warehouse per outlet, configurable internal locations, intra-warehouse and inter-warehouse transfers approved.
- Product master: sequential five-digit SKU with stable legacy mapping; normalized names without comma separators or double quotes, preserve decimal and inch meanings; hierarchical category including Hot Kitchen finished goods approved. Per-product classification remains draft.
- COA paused for Accounting approval. Current focus master data completeness. Native purchase UoM source audit completed; functional testing and addon development deferred. Proposed lv_product_master backend governance not approved for coding.

Next gate: review private product master and missing product lists; verify independent backup and recovery clone isolation before database modifications.

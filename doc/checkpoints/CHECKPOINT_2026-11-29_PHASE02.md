# Checkpoint 2026-11-29 — Phase 02 Master Data

## Current position
Continue Odoo 20 Community implementation, not installation. Phase 02 master data is the active workstream. Phase 00 residual gates remain open: independent database + filestore backup off VM, isolated restore/clone cron and external integration safety, OCA functional tests and native PDF report test. No database writes were made in this master-data session. Do not import or install addons before applicable backup and approval gates.

## Business decisions
Single legal entity, single accounting, one warehouse per outlet, configurable internal locations and internal/inter-warehouse transfers. Centralized purchasing at designated hub; hybrid production and replenishment (manual request + stock-based proposal, avoid duplicate demand). B2B white label Sales and consignment supported in scope. Hybrid inventory consumption remains proposed, not approved. Analytic outlet/channel reporting is a target, not verified. Exact operational details belong to private LV-DATA.
Purchase multi-UoM, smallest practical stock/consumption unit, three-level conversion requirement. Technical name lv_purchase_multi_uom; old YA concept reference only. Odoo 20 source audit completed (recursive relative UoM factors, supplier unit, native purchase line uom_id). Functional test and implementation deferred by owner until appropriate purchasing phase. No addon coding.
Product master: sequential numeric five-digit SKU, stable legacy mapping, no reallocation; product names normalize comma separators, decimal comma to dot, double quotes (inch only where meaningful), whitespace. Backend create/write governance proposed as lv_product_master; implementation and extra SKU controls not approved yet. Hierarchical product category approved, including Finished Goods / Hot Kitchen and corresponding raw material/WIP branches. Individual mapping remains draft.

## Private data and workflow
LV-DATA is private, never clone to Odoo VM. Read its README and current draft/mapping CSVs directly through GitHub connector. CSV UTF-8 with standard quoting, JSON structured audit, Markdown documentation. Versioned draft and explicitly approved final separate; no final or import-ready files yet. Original Excel binaries not archived; source COA extracted from workbook source sheet, not independently verified against standalone original. Extracted index column is not Odoo import field. Public LV-DOC must not contain actual master data, prices, private runtime identifiers, outlet identities or audit outputs.
Private registry verified at commit e359c870575f823333bc62502e0a1f8cae268e41 before this checkpoint. See private checkpoint for exact counts and paths.

## COA
Native audit script script/audit/coa_native_readonly.py executed read-only; rollback and no reference scan errors confirmed. Draft mapping completed; owner explicitly paused COA pending Accounting confirmation. Taxes/journals pending accounting; do not reopen without confirmation. Native account references not exhaustively scanned for indirect dependencies. No import.

## Next action
Continue product master completeness review using private product_master_v02 and source, identify missing raw materials and finished menu items, obtain additional lists, preserve existing SKU mapping. Review ambiguous category assignments, inactive/duplicate candidates and base UoM. Do not silently change base UoM or assign new codes to already mapped products. Then prepare approved category/UoM/warehouse master and product fields; accounting-dependent configuration remains pending. No custom module detour.

## Execution standard
Long audit output redirected to private operator folder outside Git working tree, restrictive permissions; share file in chat/private LV-DATA only. Read-only audit before changes. Report evidence, actual commit, limitations. One stage at a time. Maintain checkpoint before session transition.

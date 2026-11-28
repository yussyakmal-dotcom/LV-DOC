# ODOO FOR LV — Project overview
Updated 2026-11-28 | Development, not production

## Scope
Implement Odoo 20 Community for La Visione café & restaurant: Inventory, Purchase, Accounting with compatible OCA addons, Manufacturing and POS (including restaurant workflow where applicable). Sales/Invoicing are supporting modules. Business requirements drive configuration; do not copy bakery workflows from other projects without approval.

## Approved repository separation
- LV-DATA (private, github.com/yussyakmal-dotcom/LV-DATA): sensitive file exchange between owner laptop and consultant. Clone ONLY on laptop, NEVER on Odoo server. No server credentials for this repo.
- LV-DOC (public): generic scripts, non-sensitive designs, checkpoints and custom addon source approved for public disclosure. Clone on Odoo VM. No actual recipes, prices, financial/customer data, credentials, dumps, raw logs, private network details or proprietary business rules without disclosure approval.
- Input files needed on server are transferred separately from laptop to a restricted location; never embed real data in public scripts. Use arguments and placeholders. Do not put credentials in either repository.

## Operating method
Owner approves business design; consultant audits current state, creates generic code in LV-DOC and reports commit/path; operator pulls and runs on VM, returns sanitized output; consultant verifies and records checkpoint. Prefer standard Odoo, then compatible OCA, then isolated custom addons. No core changes. Do not silently change business rules to optimize algorithms. Label scripts READ ONLY / SETUP / WRITE / DESTRUCTIVE / TEST. Back up database and filestore before risky changes; test first, explicitly approve destructive steps, and verify actual results. One controlled step at a time.

## Proposed roadmap (not final business design)
0. Infrastructure, repository delivery, installed-module audit, OCA compatibility and baseline backup.
1. Map actual café/resto workflows and decision rights: procurement, receiving, storage, prep, production, order and payment, waste, closing, reconciliation.
2. Master data and accounting foundation: chart of accounts, localization, tax, product categories, UoM, costing, journals, locations. Obtain approval before import.
3. Inventory/Purchase: internal transfers, replenishment, receiving, supplier data, physical counts and waste.
4. Manufacturing: recipes/BoM, prep and semi-finished items, yields, portion conversion, consumption, production and costing. Decide made-to-order vs batch vs POS consumption; avoid double deduction.
5. POS/Restaurant: menus, modifiers, tables, kitchen routing, payments, refunds, session closing and stock linkage. Validate Community capabilities before custom work.
6. Accounting integration: stock valuation, COGS, POS settlement, purchase bills, reconciliation, financial reporting; verify Indonesian localization and OCA separately.
7. End-to-end testing and reconciliation with actual business scenarios, user training and acceptance.
8. Production readiness: sizing, network/TLS, access control, backup/restore drill, cutover and stabilization.

## Acceptance criteria
No stage is complete solely because code is committed or modules appear in UI. Require terminal output or functional test, reconcile stock/accounting impacts, record known gaps and next action. Production readiness is separate from development success.

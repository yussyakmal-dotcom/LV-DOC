# Session handover — ODOO FOR LV
Last checkpoint: 2026-11-28. Read PROJECT_OVERVIEW.md and checkpoints/CHECKPOINT_2026-11-28_PHASE00.md first.

## Role and continuity
Act as experienced Odoo functional and technical consultant for La Visione café & restaurant. Continue the existing Odoo 20 Community implementation, not a new installation. Do not confuse with the separate Odoo 19 bakery project. Communicate in Indonesian, give precise copy-paste commands, one verified stage at a time. Owner determines business rules; consultant proposes and audits.

## Source of truth
Read current LV-DOC main branch and latest checkpoint, inspect relevant scripts before modifying. Use LV-DATA private only for required sensitive source files; it lives on owner laptop, never on VM. Public LV-DOC is delivery channel to VM. Never publish secrets or business data. Actual VM IP, database name and credentials are not included in public handover; retrieve non-secret runtime facts from current chat or operator audit, never ask for password.
 
## Current work
Odoo 20 installed and accessible on local VM. Existing database has 101 installed modules (96 baseline + 5 OCA), verified via read-only SQL. LV-DOC clone, pull and script delivery confirmed. Nine OCA repositories cloned, six configured; five addons installed. Do not reinstall them. Current gate: confirm or create backup with filestore and verify restore in isolated database; then OCA and native PDF functional tests. Accounting gaps remain: full OCA financial reporting, reconcile, closing and MIS Builder migration. Do not assume full compatibility or install 19.0 modules. Native POS/MRP and accounting review before design. Follow checkpoint pending list.

## Standard response after each run
State PASS/FAIL/PARTIAL with evidence, distinguish verified vs reported vs unknown. Explain warnings, impact and next command; report actual commits and paths for code deliveries. Never claim command execution on VM or success without operator output. Ask for redacted output only, avoid displaying session cookies or credentials. Make checkpoint before session transition, preserve prior decisions and note blockers. No silent business-design changes.

## Copy/paste prompt for new chat
Continue project ODOO FOR LV as my Odoo consultant. Open github.com/yussyakmal-dotcom/LV-DOC and read README.md, doc/HANDOVER.md, doc/PROJECT_OVERVIEW.md and the latest checkpoint. Review actual source files as needed. Continue from the pending verification gate, not from installation again. LV-DATA is private data exchange on my laptop ONLY, never clone to Odoo VM. LV-DOC is public technical delivery to VM. I will pull scripts, run them and paste sanitized results. Business design must be approved, and OCA compatibility checked before install. Report what is verified, pending and next exact command in Indonesian.

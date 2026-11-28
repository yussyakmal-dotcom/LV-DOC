# LV-DOC — ODOO FOR LV

Odoo 20 Community for La Visione café & restaurant: Inventory, Purchase, Accounting (OCA subject to compatibility verification), Manufacturing and POS.

## Start here
- [Session handover](doc/HANDOVER.md)
- [Project overview and proposed roadmap](doc/PROJECT_OVERVIEW.md)
- [Latest checkpoint — 2026-11-28 Phase 00](doc/checkpoints/CHECKPOINT_2026-11-28_PHASE00.md)

## Repository rules (approved)
LV-DOC is public technical delivery: clone on Odoo VM, pull generic scripts, documentation and approved addon code. LV-DATA is private sensitive file exchange: clone ONLY on owner laptop, NEVER on Odoo server. Transfer approved input files separately when needed. Never commit credentials to either repository; never publish sensitive business data, private runtime details, dumps or raw logs to LV-DOC.

Workflow: approve business design, audit, commit script, pull on development server, execute, verify output, record checkpoint. No silent design changes or core modifications.

## Immediate next action
Odoo and five OCA modules are installed; 101 installed modules verified by SQL. Verify or create database + filestore baseline backup and test restore in an isolated database before additional changes. Then functional smoke tests and Phase 00 closure. See latest checkpoint for OCA gaps and source commits.

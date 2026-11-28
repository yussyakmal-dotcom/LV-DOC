# Checkpoint — 2026-11-28 — Phase 00
Status: Odoo operational on local development VM; infrastructure phase remains open.
Evidence: operator terminal outputs and browser screenshot supplied in chat; consultant has not directly accessed VM.

## Verified
- Ubuntu 24.04.5 LTS x86_64 KVM; 2 vCPU, 3.8 GiB RAM, 2.2 GiB swap, 25 GB virtual disk. Root LVM extended from 11.5 to about 23 GiB successfully. Latest disk free ~14 GB; available RAM ~2.7 GiB. Development only.
- OS update and dependency installation reported successful. Reboot not independently confirmed. Timezone Asia/Jakarta, NTP active.
- PostgreSQL 16.15, cluster online, UTF8; Linux and PostgreSQL service role created, peer authentication confirmed, CREATEDB but not superuser.
- Odoo Community branch 20.0, commit f4c36c3f59a31fa01e6bf6f47e479caec95f13d1, release.py FINAL; Python 3.12.3, pip check passed, CLI version 20.0.
- Source /opt/odoo20/odoo; venv /opt/odoo20/venv; config /etc/odoo20.conf (640 root:odoo20); data /var/lib/odoo20; logs /var/log/odoo20; systemd odoo20.service active and enabled. No password recorded.
- wkhtmltopdf/wkhtmltoimage 0.12.6.1 patched Qt, standalone PDF validated one A4 page with expected text; Odoo report rendering still untested. rtlcss 4.4.0, Node 18.19.1.
- pgvector 0.6.0 available on server; extension not enabled in postgres maintenance database, application DB extension status not checked.
- HTTP initially localhost, changed to all interfaces for local VM access; browser screenshot and HTTP 200 logs confirm operation. Cron jobs run. No recent errors in supplied log tail.
- Actual database exists (name supplied in chat; intentionally omitted from public document). Owner service role, UTF8. UI shows Sales, POS, Invoicing, Purchase, Inventory, Manufacturing. SQL audit subsequently completed: 96 installed modules; all nine targeted modules installed; no pending module transitions.
- Startup warnings: db_host/db_port/db_password literal False and empty custom addon path skipped. Cleanup proposed; execution and warning-free startup not explicitly verified.
- LV-DOC public and LV-DATA private, GitHub access verified. LV-DOC README and script created; initial audit script commit 1474f9a9d0ea4cb99ac08985bdde9871d6dbb25d. LV-DATA not changed; never clone it to server.

## Immediate next action
Completed: clone LV-DOC and run script/audit/database_readonly.sh. Next: audit OCA branch availability and native module capabilities. Clone, pull and script execution are now confirmed successful; read-only transaction and rollback verified. Review installed modules, restaurant and localization status. Verify startup cleanup and network isolation. Audit OCA 20.0 branches, manifests, dependencies and availability before installing; no OCA compatibility assumed. Establish backup including filestore and restore test before risky changes. Then close Phase 00 only after evidence and update checkpoint.

## Open risks
Limited VM resources; all-interface HTTP without TLS acceptable only on isolated development network; database manager currently intended for development and must be restricted before production. No production hardening, backup/restore drill, Odoo PDF test, OCA install or business design approval yet. Do not interpret installed apps as validated workflows. No sensitive server address, DB name, credentials or raw logs published.

## Module audit evidence — subsequent update
Git clone and pull succeeded; audit returned read_only=on, 96 installed modules, ROLLBACK, no pending transitions. Core: account 20.0.1.6, stock 20.0.1.1, purchase 20.0.1.2, mrp 20.0.2.0, point_of_sale 20.0.1.0.2, pos_restaurant 20.0.1.0, l10n_id 20.0.1.3. Integration modules installed include pos_mrp, pos_stock, mrp_account, stock_account, purchase_mrp, pos_self_order and l10n_id_pos_self_order_qris. Installed status is not functional validation. No OCA functionality verified. Investigate native POS/MRP behavior before custom development.

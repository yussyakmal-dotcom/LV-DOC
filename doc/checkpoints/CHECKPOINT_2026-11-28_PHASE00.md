# Checkpoint — 2026-11-28 — Phase 00
Status: Odoo and five OCA addons installed on local development VM; infrastructure verification remains open for independent backup/restore and functional testing; local recovery clone verified.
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
- Startup warnings: db_host/db_port/db_password literal False and empty custom addon path skipped. Latest restart log no longer shows these configuration warnings; markdown2 optional rendering warning remains.
- LV-DOC public and LV-DATA private, GitHub access verified. LV-DOC README and script created; initial audit script commit 1474f9a9d0ea4cb99ac08985bdde9871d6dbb25d. LV-DATA not changed; never clone it to server.

## Immediate next action
Preserve verified local post-OCA recovery clone, verify clone isolation and create an independent backup including database and filestore, perform a restore test in an isolated database, then smoke-test OCA reporting and native Odoo PDF output. Audit native POS/MRP behavior and accounting capabilities before business design or further addon installation. Verify network isolation. Close Phase 00 only when remaining gates have evidence.

## Open risks
Limited VM resources; all-interface HTTP without TLS acceptable only on isolated development network; database manager currently intended for development and must be restricted before production. No production hardening, confirmed backup/restore drill, Odoo PDF test, OCA functional test or business design approval yet. Do not interpret installed apps as validated workflows. No sensitive server address, DB name, credentials or raw logs published.

## Module audit evidence — subsequent update
Git clone and pull succeeded; audit returned read_only=on, 96 installed modules, ROLLBACK, no pending transitions. Core: account 20.0.1.6, stock 20.0.1.1, purchase 20.0.1.2, mrp 20.0.2.0, point_of_sale 20.0.1.0.2, pos_restaurant 20.0.1.0, l10n_id 20.0.1.3. Integration modules installed include pos_mrp, pos_stock, mrp_account, stock_account, purchase_mrp, pos_self_order and l10n_id_pos_self_order_qris. Installed status is not functional validation. No OCA functionality verified. Investigate native POS/MRP behavior before custom development.

## OCA installation — verified subsequent update
Nine OCA repositories cloned at branch 20.0; six configured in addons_path: account-financial-reporting, account-financial-tools, account-invoicing, reporting-engine, server-tools, server-ux. Excluded account-reconcile and account-closing (no manifests), mis-builder (three manifests still 19.0). 20 candidate 20.0 manifests across the six configured repositories. Do not assume full accounting coverage.

Source commits:
- account-financial-reporting f8f25b2ad59940ac487eb89869109164e40416ff
- account-financial-tools d696586a726f567f8bbe534df9bb5cd1f45f41ec
- account-reconcile 641c8c8bf451380ee01f2dbeb8d9653d3f36c154
- account-closing 556232310401ad9307dff73cf3f601137c3ad760
- account-invoicing ee77cdd30753b0e495da4c397031027d26a7a927
- mis-builder 70560de5b61f9dd56cf9dc5b64c041c1c117935a
- reporting-engine 1c65d5589628e770f760efa1021b2b7bef166b57
- server-tools 701d46d62cb21798b5a3e37bc7e76e67f374af9b
- server-ux b80f319ba57d82108864431195cef73c67a1a818

Delivery scripts: script/setup/oca20_source_setup.sh (working-directory fix verified), oca20_dependency_source.sh, oca20_configure_paths.sh. Config backup created; restart succeeded. Temporary initial curl connection failure resolved during retry. Frontend TourInteractive JS error resolved per operator after restart and new browser session; root cause unknown, no core patch or asset deletion. Registry loaded normally; optional markdown2 warning remains.

SQL read-only verification: account_tax_balance 20.0.1.0.0, account_usability 20.0.1.0.0, date_range 20.0.1.0.0, report_xlsx 20.0.1.0.1, report_xlsx_helper 20.0.1.0.0 all installed. Total installed 101 (previously 96). Transaction rolled back. No functional validation or pre-install backup evidence supplied. No more module installs until backup status verified. OCA financial reports, reconcile, closing and MIS gaps remain; distinguish native accounting capabilities from OCA gaps. LV-DATA unchanged.

## Post-OCA recovery point
Operator created a local database clone as baseline after OCA installation. SQL confirms both databases exist, owned by the Odoo role, UTF8; clone has 101 installed modules; source and clone filestore directories each report 117 MB. Actual database names omitted from public documentation. This verifies existence, module count and approximate filestore size, not content equality or independent restore. Clone is reserved for recovery, not development. Scheduled actions and external integrations on clone must be checked for isolation; not yet verified. Independent ZIP backup stored off VM and restore drill remain pending. LV-DATA unchanged.

# SOP custom addon installation — LV / Odoo 20 Community
Established 2026-11-29 from successful operator deployment of lv_account_posting_guard (20.0.1.1.0, source commit 4da228e). Installation reported successful; runtime tests still pending.

## One-time infrastructure (already done; do not repeat)
LV-DOC public clone at ~/LV-DOC is source delivery. Private LV-DATA must not be cloned to VM.
Custom addon directory /opt/odoo20/custom-addons is root:root, mode 755. It is already appended to addons_path in /etc/odoo20.conf; preserve all native and OCA paths. Service odoo20 restarted and reported active. Do not append again.
For future fresh hosts only: create directory with sudo install -d -m 755 -o root -g root /opt/odoo20/custom-addons; add path once, restart and verify service. Never expose config secrets.

## Repeatable install of a new addon
Use owner-approved technical name instead of MODULE. Inspect source and dependencies first; no Odoo 19 addon assumptions.
```bash
cd ~/LV-DOC
git pull origin main
MODULE=lv_account_posting_guard
python3 - "$MODULE" <<'PY'
import ast, sys
import xml.etree.ElementTree as ET
from pathlib import Path
root = Path("addons") / sys.argv[1]
assert (root / "__manifest__.py").is_file()
for p in root.rglob("*.py"):
    ast.parse(p.read_text())
    print("PYTHON PASS:", p)
for p in root.rglob("*.xml"):
    ET.parse(p)
    print("XML PASS:", p)
PY
```
Only continue if syntax PASS. For a NEW module (destination must not exist):
```bash
sudo test ! -e "/opt/odoo20/custom-addons/$MODULE" && \
sudo cp -r "addons/$MODULE" /opt/odoo20/custom-addons/ && \
sudo chown -R root:root "/opt/odoo20/custom-addons/$MODULE" && \
sudo chmod -R u=rwX,go=rX "/opt/odoo20/custom-addons/$MODULE"
sudo -u odoo20 ls -lR "/opt/odoo20/custom-addons/$MODULE"
```
For existing modules use a deliberate versioned deployment/upgrade, not this new-install command. Review removed files and migrations. Restart service when required for code changes; verify active. For new installation, open target database in browser, Developer Mode ordinary (?debug=1), Apps > Update Apps List, remove Apps filter, search technical name, Activate/Install. Developer Mode with Assets is unnecessary: encountered native web_tour TourInteractive error; ordinary debug and hard refresh are workaround. No asset deletion needed for that symptom.

## Backup and verification
Development with no business transactions: owner accepted native browser ZIP backup including filestore saved on laptop before change; do not repeatedly demand clone or restore rehearsal for every small step. Backup is not a verified restore. Production or material data changes require risk-appropriate recovery/testing. Browser backup does not include server config or addon source. Keep existing recovery baseline untouched.
Verify installed module state using read-only Odoo shell, target DB explicitly, and verify feature behavior. Syntax PASS and operator-reported installation are not functional PASS.
For posting guard: verify field allow_posting, existing accounts default True, then test blocked/allowed journal posting, import, invoice, POS, inventory and hierarchy. Dropdown filter is still pending. No repeat installation of this module unless audit indicates need.

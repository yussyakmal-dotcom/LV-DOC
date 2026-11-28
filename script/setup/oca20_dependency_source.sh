#!/usr/bin/env bash
set -euo pipefail
root=/opt/odoo20/oca-addons
repo=server-ux
url="https://github.com/OCA/$repo.git"
dest="$root/$repo"
echo "========== OCA DATE_RANGE DEPENDENCY =========="
if ! sudo test -e "$dest"; then
    sudo -u odoo20 -H git -C "$root" ls-remote --exit-code --heads "$url" refs/heads/20.0
    sudo -u odoo20 -H git -C "$root" clone --depth 1 --single-branch --branch 20.0 "$url" "$dest"
fi
[[ "$(sudo -u odoo20 git -C "$dest" branch --show-current)" == 20.0 ]]
[[ "$(sudo -u odoo20 git -C "$dest" remote get-url origin)" == "$url" ]]
sudo -u odoo20 git -C "$dest" rev-parse HEAD
sudo -u odoo20 /opt/odoo20/venv/bin/python - "$dest" <<'PY'
import ast, pathlib, sys
root = pathlib.Path(sys.argv[1])
for p in sorted(root.glob("*/__manifest__.py")):
    try:
        m = ast.literal_eval(p.read_text())
        print(p.parent.name, m.get("version"), "installable=", m.get("installable", True), "depends=", m.get("depends", []), "external=", m.get("external_dependencies", {}))
    except Exception as e:
        print("MANIFEST_ERROR", p.parent.name, str(e))
p = root / "date_range" / "__manifest__.py"
if not p.is_file():
    print("DATE_RANGE_NOT_AVAILABLE")
else:
    m = ast.literal_eval(p.read_text())
    print("DATE_RANGE_CANDIDATE=", str(m.get("version","")).startswith("20.0.") and m.get("installable", True))
PY
echo "No configuration or database changes performed."

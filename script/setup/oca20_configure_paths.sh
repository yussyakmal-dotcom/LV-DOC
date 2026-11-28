#!/usr/bin/env bash
set -euo pipefail
root=/opt/odoo20/oca-addons
conf=/etc/odoo20.conf
repos=(account-financial-reporting account-financial-tools account-invoicing reporting-engine server-tools server-ux)
paths=()
for repo in "${repos[@]}"; do
    dir="$root/$repo"
    sudo -u odoo20 test -r "$dir"
    [[ "$(sudo -u odoo20 git -C "$dir" branch --show-current)" == 20.0 ]]
    paths+=("$dir")
done
sudo -u odoo20 /opt/odoo20/venv/bin/python -c 'import ast,pathlib,sys
for directory in sys.argv[1:]:
    manifests=list(pathlib.Path(directory).glob("*/__manifest__.py"))
    assert manifests, directory
    for p in manifests:
        m=ast.literal_eval(p.read_text())
        assert str(m.get("version","")).startswith("20.0."), str(p)
' "${paths[@]}"
backup="$conf.pre-oca.$(date +%Y%m%d-%H%M%S).$$"
sudo cp -a "$conf" "$backup"
sudo python3 - "$conf" "${paths[@]}" <<'PY'
import pathlib, re, sys
p=pathlib.Path(sys.argv[1])
s=p.read_text()
matches=list(re.finditer(r"(?m)^\s*addons_path\s*=([^\n]*)$",s))
if len(matches)!=1:
    raise SystemExit("Expected exactly one addons_path setting")
m=matches[0]
existing=[x.strip() for x in m.group(1).split(",") if x.strip()]
paths=list(dict.fromkeys(existing+sys.argv[2:]))
p.write_text(s[:m.start()]+"addons_path = "+",".join(paths)+s[m.end():])
PY
rollback() {
    echo "SERVICE CHECK FAILED — restoring prior config"
    sudo cp -a "$backup" "$conf"
    sudo systemctl restart odoo20
}
if ! sudo systemctl restart odoo20; then rollback; exit 1; fi
ok=0
for i in $(seq 1 20); do
    if systemctl is-active --quiet odoo20 && curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:8069/web/login; then
        ok=1; break
    fi
    sleep 2
done
if [[ "$ok" != 1 ]]; then rollback; exit 1; fi
echo "========== CONFIGURED ADDONS PATH =========="
sudo grep '^addons_path' "$conf"
echo "========== SERVICE =========="
systemctl is-active odoo20
echo "========== BACKUP =========="
echo "$backup"
echo "No module installation or explicit database update performed."

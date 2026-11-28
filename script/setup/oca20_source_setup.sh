#!/usr/bin/env bash
set -euo pipefail
root=/opt/odoo20/oca-addons
repos=(account-financial-reporting account-financial-tools account-reconcile account-closing account-invoicing mis-builder reporting-engine server-tools)
sudo install -d -o odoo20 -g odoo20 -m 0750 "$root"
fail=0
for repo in "${repos[@]}"; do
    url="https://github.com/OCA/$repo.git"
    dest="$root/$repo"
    echo "========== $repo =========="
    if sudo test -e "$dest"; then
        branch=$(sudo -u odoo20 git -C "$dest" branch --show-current)
        remote=$(sudo -u odoo20 git -C "$dest" remote get-url origin)
        if [[ "$branch" != 20.0 || "$remote" != "$url" ]]; then
            echo "SKIP_EXISTING_UNEXPECTED_REPO"; fail=1; continue
        fi
        echo "EXISTING: no automatic update"
    else
        if sudo -u odoo20 -H git -C "$root" ls-remote --exit-code --heads "$url" refs/heads/20.0; then
            if ! sudo -u odoo20 -H git -C "$root" clone --depth 1 --single-branch --branch 20.0 "$url" "$dest"; then
                echo "CLONE_FAILED"; fail=1; continue
            fi
        else
            rc=$?
            if [[ $rc -eq 2 ]]; then echo "BRANCH_20_NOT_FOUND"; else echo "REMOTE_CHECK_FAILED"; fi
            fail=1; continue
        fi
    fi
    sudo -u odoo20 git -C "$dest" rev-parse HEAD
    sudo -u odoo20 /opt/odoo20/venv/bin/python - "$dest" <<'PY'
import ast, pathlib, sys
root = pathlib.Path(sys.argv[1])
count = 0
for p in sorted(root.glob("*/__manifest__.py")):
    try:
        m = ast.literal_eval(p.read_text())
        version = str(m.get("version", ""))
        status = "CANDIDATE" if version.startswith("20.0.") and m.get("installable", True) else "REVIEW"
        print(f"{status} | {p.parent.name} | {version} | depends={m.get('depends', [])} | external={m.get('external_dependencies', {})}")
        count += 1
    except Exception as e:
        print(f"MANIFEST_ERROR | {p.parent.name} | {e}")
print(f"MANIFEST_COUNT={count}")
PY
done
echo "========== DISK =========="
df -h /
echo "SOURCE_STAGE_ISSUES=$fail"
echo "No Odoo config, Python packages or database changes performed."
exit "$fail"

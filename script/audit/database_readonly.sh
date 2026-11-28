#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 1 || ! "$1" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    echo "Usage: bash $0 DATABASE_NAME" >&2
    exit 2
fi
sudo -u postgres psql -X -v ON_ERROR_STOP=1 -P pager=off -d "$1" <<'SQL'
BEGIN READ ONLY;
SELECT current_database() AS database, current_setting('transaction_read_only') AS read_only;
SELECT name, latest_version, state FROM ir_module_module WHERE state IN ('installed','to install','to upgrade','to remove') ORDER BY name;
SELECT name, state FROM ir_module_module WHERE name IN ('base','stock','purchase','purchase_stock','account','mrp','point_of_sale','pos_restaurant','l10n_id') ORDER BY name;
SELECT count(*) AS installed_module_count FROM ir_module_module WHERE state = 'installed';
ROLLBACK;
SQL

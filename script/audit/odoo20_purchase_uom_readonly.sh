#!/usr/bin/env bash
set -euo pipefail
root=/opt/odoo20/odoo
echo "========== SOURCE COMMIT =========="
sudo -u odoo20 git -C "$root" rev-parse HEAD
echo "========== PURCHASE / UOM MODEL SOURCE =========="
sudo python3 - "$root" <<'PY'
import ast, pathlib, sys
root=pathlib.Path(sys.argv[1])
targets={"product_uom_id","product_uom","product_qty","price_unit","uom_id","uom_ids","factor","relative_factor","relative_uom_id","product_uom_qty","product_uom_po_id","min_qty","price","product_packaging_id"}
methods={"_compute_price_unit_and_date_planned_and_name","_prepare_stock_moves","_prepare_stock_move_vals","_prepare_account_move_line","_compute_quantity","_compute_price","_select_seller","_compute_product_qty","_compute_product_uom_id"}
for addon in ("uom","product","purchase","purchase_stock","stock","account"):
    for p in sorted((root/"addons"/addon/"models").glob("*.py")):
        if not any(k in p.name for k in ("uom","purchase","supplierinfo","product","stock_move","account_move_line")): continue
        try: tree=ast.parse(p.read_text())
        except SyntaxError: continue
        hits=[]
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign,ast.AnnAssign)):
                ts=node.targets if isinstance(node,ast.Assign) else [node.target]
                if any(isinstance(t,ast.Name) and t.id in targets for t in ts):
                    hits.append((node.lineno,ast.unparse(node)[:500]))
            elif isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in methods:
                hits.append((node.lineno,"METHOD "+node.name+"("+ast.unparse(node.args)+")"))
        if hits:
            print(p.relative_to(root))
            for line, value in sorted(hits): print(f"  {line}: {value}")
PY
echo "========== PURCHASE ORDER VIEW =========="
sudo grep -nE 'name="(order_line|product_qty|product_uom_id|product_uom|price_unit)"' "$root/addons/purchase/views/purchase_views.xml" || true
echo "READ_ONLY: source inspection only; no database or configuration changes."

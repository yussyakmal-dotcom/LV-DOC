"""Read-only reconciliation of all CSV BoM UoMs against live product master."""
import csv, os
from collections import defaultdict
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    if env.cr.dbname != "lv-odoo-db":
        raise RuntimeError("Wrong database")
    with open(os.environ["LV_BOM_CSV"], encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or not {"parent_sku","parent_name","output_qty","output_uom","component_sku","component_name","component_qty","component_uom"}.issubset(rows[0]):
        raise RuntimeError("Invalid CSV schema")
    codes = {r[k] for r in rows for k in ("parent_sku","component_sku")}
    P = env["product.product"].sudo().with_context(active_test=False)
    products = defaultdict(list)
    for p in P.search([("default_code","in",sorted(codes))]):
        products[p.default_code].append(p)
    issues = {}
    for sku in sorted(codes):
        pp = products[sku]
        if len(pp)!=1 or not pp[0].active:
            print("SKU ISSUE:",sku,"COUNT:",len(pp),"ACTIVE:",[p.active for p in pp])
    for r in rows:
        for role, sk, nm, qt, um in [
            ("OUTPUT","parent_sku","parent_name","output_qty","output_uom"),
            ("COMPONENT","component_sku","component_name","component_qty","component_uom")]:
            sku=r[sk]
            pp=products[sku]
            if len(pp)!=1: continue
            p=pp[0]
            if p.uom_id.name != r[um]:
                key=(sku,role,r[um],p.uom_id.name)
                entry=issues.setdefault(key,{"name":p.name,"refs":set()})
                entry["refs"].add((r["parent_sku"],r[qt],r.get("review_status","")))
    for (sku,role,source,actual),d in sorted(issues.items()):
        print("MISMATCH:",sku,"|",d["name"],"|",role,"| CSV:",source,"| DB:",actual,"| PARENTS:",len(d["refs"]))
        for parent,qty,status in sorted(d["refs"]):
            print("  PARENT:",parent,"| QTY:",qty,"| REVIEW:",status or "-")
    print("SUMMARY: BOM",len({r["parent_sku"] for r in rows}),"| ROWS",len(rows),"| SKU",len(codes),"| UOM ISSUE GROUPS",len(issues),"| AFFECTED SKU",len({k[0] for k in issues}))
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

"""LV Phase 04: CSV -> native BoM, dry-run by default; no product writes."""
import os, csv, math, hashlib
from collections import defaultdict
from decimal import Decimal

def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    mode = os.environ.get("LV_BOM_MODE", "dry-run")
    check(mode in ("dry-run", "apply"), "Invalid mode")
    path = os.environ.get("LV_BOM_CSV", "/var/tmp/lv_import/LV_BOM_FINAL_331_v04_candidate.csv")
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print("MODE:", mode, "| SHA256:", digest)
    if mode == "apply":
        check(os.environ.get("LV_BOM_SHA256") == digest, "Reviewed dry-run SHA required")
    check(env.cr.dbname == "lv-odoo-db", "Wrong DB")
    company = env["res.company"].sudo().search([])
    check(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    P, B = model("product.product"), model("mrp.bom")
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    check(bool(rows), "Empty CSV")
    groups = defaultdict(list)
    for r in rows:
        groups[r["parent_sku"]].append(r)
    check(len(groups) == 331 and len(rows)==1868, "Unexpected scope")
    review = {r["parent_sku"] for r in rows if r["review_status"].strip()}
    check(not review, "Unresolved recipe review: " + str(sorted(review)))
    for sku, rr in groups.items():
        check(rr[0]["bom_type"] in ("normal", "phantom"), "Invalid BoM type: " + sku)
        check(all(r["bom_type"] == rr[0]["bom_type"] for r in rr), "Inconsistent BoM type: " + sku)
    kits = {sku for sku, rr in groups.items() if rr[0]["bom_type"] == "phantom"}
    check(len(kits) == 260, "Unexpected Kit scope")
    check(len(groups) - len(kits) == 71, "Unexpected Manufacture scope")
    codes = set(groups) | {r["component_sku"] for r in rows}
    check(len(codes) == 613, "Unexpected SKU scope")
    products = {}
    for p in P.search([("default_code", "in", sorted(codes))]):
        check(p.default_code not in products, "Duplicate SKU: " + p.default_code)
        products[p.default_code] = p
    check(set(products) == codes, "Missing SKU: " + str(sorted(codes - set(products))))
    for sku,p in products.items():
        check(p.active and p.product_tmpl_id.active and (not p.company_id or p.company_id == company),
              "Inactive or wrong company: " + sku)
        check(P.search_count([("product_tmpl_id", "=", p.product_tmpl_id.id)]) == 1,
              "Multiple variants: " + sku)
    def qty(s):
        d = Decimal(s)
        check(d.is_finite() and d > 0 and math.isfinite(float(d)) and float(d)>0, "Invalid qty: " + s)
        return float(d)
    graph = defaultdict(set)
    existing = B.search([("active", "=", True), ("company_id", "in", [False, company.id])])
    for b in existing:
        parents = b.product_id or b.product_tmpl_id.product_variant_ids
        for p in parents:
            graph[p.id].update(b.bom_line_ids.product_id.ids)
    plans = []
    warnings = []
    bundle_count = 0
    for sku, rr in groups.items():
        p = products[sku]
        r = rr[0]
        check(p.type == "consu", "Non-goods parent: " + sku)
        check(not B.search_count([("product_tmpl_id", "=", p.product_tmpl_id.id)]),
              "Existing BoM (including archived): " + sku)
        check(p.name == r["parent_name"], "Parent name mismatch: " + sku)
        check(p.uom_id.name == r["output_uom"], "Output UoM mismatch: " + sku + " DB=" + p.uom_id.name)
        if sku in kits:
            bundle_count += 1
        else:
            check(p.is_storable, "Manufacture parent not storable: " + sku)
        lines = []
        for i,x in enumerate(rr,1):
            check((x["output_qty"],x["output_uom"],x["parent_name"]) ==
                  (r["output_qty"],r["output_uom"],r["parent_name"]), "Inconsistent output: " + sku)
            c = products[x["component_sku"]]
            check(c.name == x["component_name"], "Component name mismatch: " + c.default_code)
            check(c.uom_id.name == x["component_uom"],
                  "Component UoM mismatch: " + sku + "/" + c.default_code + " DB=" + c.uom_id.name)
            q = qty(x["component_qty"])
            if (c.default_code == "50426" and c.uom_id.name == "Kg" and q >= 100) or (c.default_code == "50432" and c.uom_id.name == "Pack" and q >= 10):
                warnings.append((sku,c.default_code,q,c.uom_id.name))
            graph[p.id].add(c.id)
            lines.append((0,0,{"product_id":c.id,"product_qty":q,"uom_id":c.uom_id.id,"sequence":i*10}))
        if sku == "50303" and os.environ.get("LV_BOM_CONFIRM_50303") != "YES" and not any("coffee" in products[x["component_sku"]].name.lower() or "espresso" in products[x["component_sku"]].name.lower() or "beans" in products[x["component_sku"]].name.lower() for x in rr):
            warnings.append((sku,"REVIEW_COFFEE",0,""))
        plans.append({"product_tmpl_id":p.product_tmpl_id.id,"product_id":p.id,
                      "product_qty":qty(r["output_qty"]),"uom_id":p.uom_id.id,
                      "type":r["bom_type"],"company_id":company.id,"bom_line_ids":lines,"code":"LV-"+sku})
    visited, visiting = set(), set()
    def visit(node):
        check(node not in visiting, "Circular BoM at product.product ID " + str(node))
        if node in visited:return
        visiting.add(node)
        for child in graph.get(node, ()):visit(child)
        visiting.remove(node)
        visited.add(node)
    for node in list(graph):visit(node)
    for w in warnings:print("REVIEW:", *w)
    print("MAPPED:", len(products), "| BOM:",len(plans),"| LINES:",len(rows),
          "| KIT:",bundle_count,"| REVIEW:",len(warnings))
    if mode == "apply":
        check(not warnings, "Recipe review unresolved; correct CSV first")
        check(len(plans)==331 and bundle_count==260, "Full scope required")
        check(os.environ.get("LV_BOM_SHA256") == digest, "Use reviewed dry-run CSV SHA256")
    check(bundle_count==len(kits-set(review)), "Kit count mismatch")
    created = B.create(plans)
    env.flush_all()
    check(len(created)==len(plans) and len(created.bom_line_ids)==len(rows), "Count verification failed")
    for b,v in zip(created,plans):
        check(b.product_id.id==v["product_id"] and b.product_tmpl_id.id==v["product_tmpl_id"]
              and b.uom_id.id==v["uom_id"] and math.isclose(b.product_qty,v["product_qty"],rel_tol=1e-9)
              and b.type==v["type"], "BoM output verification failed")
        actual = b.bom_line_ids.sorted("sequence")
        expected = [l for _, _, l in v["bom_line_ids"]]
        check(len(actual) == len(expected), "Component count verification failed")
        for a, l in zip(actual, expected):
            check(a.sequence == l["sequence"] and a.product_id.id == l["product_id"]
                  and a.uom_id.id == l["uom_id"]
                  and math.isclose(a.product_qty, l["product_qty"], rel_tol=1e-9),
                  "Component verification failed: " + b.code)
    print("ORM CREATE + VERIFY: PASS")
    if mode=="apply":
        env.cr.commit()
        print("COMMIT: SUCCESS")
    else:
        env.cr.rollback()
        print("DRY-RUN: ROLLBACK SUCCESS", "| SKIPPED:", sorted(review))
except Exception:
    env.cr.rollback()
    print("ERROR: ROLLBACK SUCCESS")
    raise

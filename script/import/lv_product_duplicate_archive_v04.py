"""Archive approved duplicate SKUs after reviewed BoM CSV excludes them.
Odoo shell; default test rolls back. Never deletes or rewrites references.
"""
import csv, hashlib, io, os

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    mode = os.environ.get("LV_ARCHIVE_MODE", "test")
    need(mode in ("test", "apply"), "Invalid mode")
    path = os.environ.get("LV_BOM_CSV", "/var/tmp/lv_import/LV_BOM_FINAL_331_v04_candidate.csv")
    with open(path, "rb") as f:
        raw = f.read()
    digest = hashlib.sha256(raw).hexdigest()
    print("MODE:", mode, "| SHA256:", digest)
    need(digest == os.environ.get("LV_BOM_SHA256"), "Reviewed BoM SHA required")
    need(env.cr.dbname == "lv-odoo-db", "Wrong DB")
    company = env["res.company"].sudo().search([])
    need(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    def model(n):
        return env[n].sudo().with_company(company).with_context(active_test=False)
    P = model("product.product")
    codes = os.environ["LV_ARCHIVE_SKUS"].split()
    keep_code = os.environ["LV_KEEP_SKU"].strip()
    need(len(codes) == 2 and len(set(codes)) == 2 and keep_code not in codes, "Invalid archive scope")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    need(len(rows) == 1868 and len({r["parent_sku"] for r in rows}) == 331, "Unexpected BoM scope")
    refs = {r[k] for r in rows for k in ("parent_sku", "component_sku")}
    need(not refs.intersection(codes) and keep_code in refs, "CSV reference mismatch")
    keep = P.search([("default_code", "=", keep_code)])
    need(len(keep) == 1 and keep.active and keep.product_tmpl_id.active, "Invalid retained SKU")
    need(keep.uom_id.name == "Gram" and set(keep.product_tmpl_id.uom_ids.mapped("name")) == {"Kg", "Pack 20 Kg"}, "Retained SKU UoM mismatch")
    for u in keep.product_tmpl_id.uom_ids:
        expected = {"Kg":1000, "Pack 20 Kg":20000}[u.name]
        need(u.active and abs(u._compute_quantity(1, keep.uom_id, round=False) - expected) < 0.000001, "Retained conversion mismatch")
    targets = []
    for sku in codes:
        p = P.search([("default_code", "=", sku)])
        need(len(p) == 1 and p.active and p.product_tmpl_id.active, "Invalid archive SKU: " + sku)
        t = p.product_tmpl_id
        need(not p.company_id or p.company_id == company, "Wrong product company")
        need(P.search_count([("product_tmpl_id", "=", t.id)]) == 1, "Multiple variants: " + sku)
        need(p.categ_id == keep.categ_id and p.uom_id == keep.uom_id, "Category or UoM mismatch: " + sku)
        need(p.qty_available == 0 and p.standard_price == 0, "Stock or cost exists: " + sku)
        checks = [
            ("stock.move", "product_id", p.id), ("stock.move.line", "product_id", p.id),
            ("stock.quant", "product_id", p.id), ("purchase.order.line", "product_id", p.id),
            ("sale.order.line", "product_id", p.id), ("pos.order.line", "product_id", p.id),
            ("account.move.line", "product_id", p.id), ("mrp.production", "product_id", p.id),
            ("mrp.bom.line", "product_id", p.id), ("mrp.bom.byproduct", "product_id", p.id),
            ("mrp.bom", "product_tmpl_id", t.id), ("product.supplierinfo", "product_tmpl_id", t.id),
            ("stock.warehouse.orderpoint", "product_id", p.id),
            ("product.pricelist.item", "product_tmpl_id", t.id), ("product.pricelist.item", "product_id", p.id),
        ]
        for n, field, value in checks:
            if n in env.registry.models:
                need(not model(n).search_count([(field, "=", value)]), "Reference exists: " + sku + " " + n)
        targets.append((p, t))
    for p, t in targets:
        t.write({"active": False})
    env.flush_all()
    env.invalidate_all()
    for p, t in targets:
        need(not p.active and not t.active, "Archive verification failed")
        print("ARCHIVED:", p.default_code, "|", p.name)
    need(keep.active and keep.product_tmpl_id.active, "Retained SKU changed")
    print("KEEP:", keep.default_code, "|", keep.name, "|", keep.uom_id.name)
    print("VERIFIED:", len(targets))
    if mode == "test":
        env.cr.rollback()
        print("TEST ARCHIVE: PASS")
        print("ROLLBACK: SUCCESS")
    else:
        env.cr.commit()
        print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ERROR: ROLLBACK SUCCESS")
    raise

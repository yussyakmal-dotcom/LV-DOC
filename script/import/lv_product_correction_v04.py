"""Generic LV product correction runner. Business plan is a private JSON file.
Run in Odoo shell; test mode rolls back, apply requires reviewed plan SHA.
"""
import os
import json
import hashlib

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    mode = os.environ.get("LV_CORRECTION_MODE", "test")
    need(mode in ("test", "apply"), "Invalid mode")
    plan_path = os.environ.get("LV_CORRECTION_PLAN", "/var/tmp/lv_import/LV_PRODUCT_CORRECTION_V04_PLAN.json")
    need(os.path.isfile(plan_path), "Missing staged plan: " + plan_path + " (upload private JSON to server and stage it first)")
    with open(plan_path, "rb") as f:
        raw = f.read()
    digest = hashlib.sha256(raw).hexdigest()
    print("MODE:", mode, "| SHA256:", digest)
    if mode == "apply":
        need(os.environ.get("LV_CORRECTION_SHA256") == digest, "Reviewed SHA required")
    plan = json.loads(raw)
    need(env.cr.dbname == plan["database"], "Wrong database")
    company = env["res.company"].sudo().search([])
    need(len(company) == 1 and company.name == plan["company"], "Wrong company")

    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)

    P, U, C = map(model, ("product.product", "uom.uom", "product.category"))
    def norm_path(name):
        return " / ".join(" ".join(part.split()).casefold() for part in name.split("/"))

    # Compatibility for already staged V04 plans. These are category
    # master external identifiers, not database integer IDs.
    category_xmlids = {
        "all / produk jadi / minuman / coffee": "lv_inventory.category_26",
        "all / produk jadi / minuman / non coffee": "lv_inventory.category_27",
    }

    def resolve_category(path):
        xmlid = category_xmlids.get(norm_path(path))
        need(xmlid, "No approved category external ID: " + path)
        c = env.ref(xmlid, raise_if_not_found=False)
        need(c and c.exists() and c._name == "product.category", "Invalid category external ID: " + xmlid)
        c = C.browse(c.id)
        need(norm_path(c.complete_name) == norm_path(path), "External ID hierarchy mismatch: " + xmlid + " | " + c.complete_name)
        print("CATEGORY XMLID:", xmlid, "|", c.id, "|", c.complete_name)
        for field in ("property_cost_method", "property_valuation", "property_stock_valuation_account_id", "property_account_income_categ_id", "property_account_expense_categ_id", "property_stock_variation_account_id"):
            if field in c._fields:
                value = c[field]
                if c._fields[field].type == "many2one":
                    value = (value.code if value and "code" in value._fields else value.display_name) if value else "-"
                print("CATEGORY ACCOUNTING:", xmlid, "|", field, "|", value)
        return c

    rows = plan["products"]
    need(rows and len({r["sku"] for r in rows}) == len(rows), "Duplicate or empty scope")
    changes = []
    for r in rows:
        sku = r["sku"]
        p = P.search([("default_code", "=", sku)])
        need(len(p) == 1 and p.active, "Invalid SKU: " + sku)
        t = p.product_tmpl_id
        need(t.active and p.name == r["name"] and (not p.company_id or p.company_id == company), "Identity mismatch: " + sku)
        need(P.search_count([("product_tmpl_id", "=", t.id)]) == 1, "Multiple variants: " + sku)
        need(p.uom_id.name == r["old_uom"], "UoM baseline mismatch: " + sku)
        need(norm_path(t.categ_id.complete_name) == norm_path(r["old_category"]), "Category baseline mismatch: " + sku)
        need(not t.uom_ids and p.qty_available == 0, "Existing alternative UoM or stock: " + sku)
        need(p.standard_price == 0 and t.list_price == 1, "Price review: " + sku)
        checks = [
            ("stock.move", "product_id", p.id),
            ("stock.move.line", "product_id", p.id),
            ("stock.quant", "product_id", p.id),
            ("purchase.order.line", "product_id", p.id),
            ("sale.order.line", "product_id", p.id),
            ("pos.order.line", "product_id", p.id),
            ("account.move.line", "product_id", p.id),
            ("mrp.production", "product_id", p.id),
            ("mrp.bom.line", "product_id", p.id),
            ("mrp.bom.byproduct", "product_id", p.id),
            ("mrp.bom", "product_tmpl_id", t.id),
            ("product.supplierinfo", "product_tmpl_id", t.id),
            ("stock.warehouse.orderpoint", "product_id", p.id),
            ("product.pricelist.item", "product_tmpl_id", t.id),
            ("product.pricelist.item", "product_id", p.id),
        ]
        for n, field, value in checks:
            if n in env.registry.models:
                need(not model(n).search_count([(field, "=", value)]), "Reference exists: " + sku + " " + n)
        u = U.search([("name", "=", r["new_uom"]), ("active", "=", True)])
        need(len(u) == 1, "Invalid target UoM: " + sku)
        vals = {"uom_id": u.id}
        if r.get("new_category"):
            c = resolve_category(r["new_category"])
            print("CATEGORY RESOLVED:", sku, "|", c.id, "|", repr(c.complete_name))
            vals["categ_id"] = c.id
        keep = {k: t[k] for k in ("sale_ok", "purchase_ok", "is_storable", "available_in_pos", "taxes_id", "supplier_taxes_id", "list_price") if k in t._fields}
        changes.append((r, p, t, vals, keep))

    def unit(name):
        u = U.search([("name", "=", name)])
        need(len(u) == 1 and u.active, "Invalid existing UoM: " + name)
        return u

    def conversion(u, base, factor):
        need(abs(u._compute_quantity(1, base, round=False) - factor) < 0.000001, "Conversion mismatch: " + u.name)

    for r, p, t, vals, keep in changes:
        alt_ids = []
        for a in r.get("alternatives", []):
            base = U.browse(vals["uom_id"])
            if "relative_to" in a:
                ref = unit(a["relative_to"])
                u = U.search([("name", "=", a["name"])])
                need(len(u) <= 1, "Duplicate UoM: " + a["name"])
                if not u:
                    u = U.create({"name": a["name"], "relative_uom_id": ref.id, "relative_factor": a["relative_factor"]})
                    print("CREATED UOM:", u.name)
                need(u.active and u.relative_uom_id == ref and abs(u.relative_factor - a["relative_factor"]) < 0.000001, "UoM definition mismatch: " + u.name)
            else:
                u = unit(a["name"])
            conversion(u, base, a["base_factor"])
            alt_ids.append(u.id)
        if alt_ids:
            vals["uom_ids"] = [(6, 0, alt_ids)]
        t.write(vals)

    env.flush_all()
    env.invalidate_all()
    for r, p, t, vals, keep in changes:
        need(p.uom_id.id == vals["uom_id"], "UoM verification: " + r["sku"])
        expected_cat = r.get("new_category") or r["old_category"]
        need(norm_path(t.categ_id.complete_name) == norm_path(expected_cat), "Category verification: " + r["sku"])
        if "categ_id" in vals:
            need(t.categ_id.id == vals["categ_id"], "Category ID verification: " + r["sku"])
        expected_alt = {a["name"] for a in r.get("alternatives", [])}
        need(set(t.uom_ids.mapped("name")) == expected_alt, "Alternative verification: " + r["sku"])
        for a in r.get("alternatives", []):
            conversion(unit(a["name"]), p.uom_id, a["base_factor"])
        need(p.standard_price == 0 and all(t[k] == v for k, v in keep.items()), "Preserved field changed: " + r["sku"])
        print("VERIFIED:", r["sku"], "|", p.uom_id.name, "|", t.categ_id.complete_name, "| ALT:", t.uom_ids.mapped("name"))
    print("VERIFIED:", len(changes))
    if mode == "test":
        env.cr.rollback()
        print("TEST WRITE: PASS")
        print("ROLLBACK: SUCCESS")
    else:
        env.cr.commit()
        print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ERROR: ROLLBACK SUCCESS")
    raise

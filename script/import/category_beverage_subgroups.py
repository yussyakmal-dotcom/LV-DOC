"""Create the two beverage subcategories, copying native accounting defaults.
Run via Odoo shell. Idempotent; conflicting existing records abort atomically.
"""
def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1, "Expected one company")
    C = env["product.category"].sudo().with_company(company)
    D = env["ir.model.data"].sudo()
    parent = C.browse(env.ref("lv_inventory.category_17").id)
    require(parent.complete_name == "All / Produk Jadi / Minuman", "Wrong parent")
    fields = ["property_cost_method", "property_valuation",
              "property_stock_valuation_account_id",
              "property_account_income_categ_id",
              "property_account_expense_categ_id"]
    vals = {f: parent[f].id if C._fields[f].type == "many2one" else parent[f]
            for f in fields}
    require(vals["property_cost_method"] == "average" and vals["property_valuation"] == "real_time", "Unexpected parent costing")
    for f, code in [("property_stock_valuation_account_id", "110402"),
                    ("property_account_income_categ_id", "400002"),
                    ("property_account_expense_categ_id", "5101"),
                    ("account_stock_variation_id", "66110130")]:
        require(parent[f].code == code, "Unexpected parent account: " + f)
    for name, xid in [("Coffee", "category_26"), ("Non Coffee", "category_27")]:
        existing = C.search([("parent_id", "=", parent.id), ("name", "=", name)])
        require(len(existing) <= 1, "Duplicate category: " + name)
        ref = D.search([("module", "=", "lv_inventory"), ("name", "=", xid)])
        if ref:
            require(ref.model == C._name and existing and ref.res_id == existing.id, "XMLID conflict: " + xid)
        rec = existing or C.create(dict(vals, name=name, parent_id=parent.id))
        if existing:
            require(all((rec[f].id if C._fields[f].type == "many2one" else rec[f]) == v for f, v in vals.items()), "Existing configuration differs: " + name)
        if not ref:
            D.create({"module": "lv_inventory", "name": xid, "model": C._name, "res_id": rec.id, "noupdate": True})
        env.flush_all()
        require(env.ref("lv_inventory." + xid).id == rec.id, "XMLID verification failed")
        require(rec.account_stock_variation_id == parent.account_stock_variation_id, "Variation mismatch")
        require(all((rec[f].id if C._fields[f].type == "many2one" else rec[f]) == v for f, v in vals.items()), "Accounting verification failed")
        print("VERIFIED:", rec.id, "| lv_inventory." + xid, "|", rec.complete_name)
    require(C.search_count([]) == 32, "Unexpected category count")
    print("TOTAL:", C.search_count([]))
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

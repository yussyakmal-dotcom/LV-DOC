"""Configure directional two-step internal transfers; no stock transactions."""
def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    W, L, P, R, S = map(model, ["stock.warehouse", "stock.location", "stock.picking.type", "stock.route", "stock.rule"])
    D = model("ir.model.data")
    def ensure(M, key, domain, vals):
        records = M.search(domain)
        require(len(records) <= 1, "Duplicate: " + key)
        ref = D.search([("module", "=", "lv_inventory"), ("name", "=", key)])
        if ref:
            require(ref.model == M._name and records and ref.res_id == records.id, "XMLID conflict: " + key)
        rec = records or M.create(vals)
        for f, v in vals.items():
            actual = rec[f].id if M._fields[f].type == "many2one" else rec[f]
            require((actual or False) == (v or False), "Configuration differs: " + key + " " + f)
        if not ref:
            D.create({"module": "lv_inventory", "name": key, "model": M._name, "res_id": rec.id, "noupdate": True})
        return rec
    wh = {code: W.search([("code", "=", code), ("company_id", "=", company.id)]) for code in ("DLA", "RSAM")}
    require(all(len(w) == 1 and w.active for w in wh.values()), "Warehouse mismatch")
    parent = ensure(L, "cafe_transit_root", [("name", "=", "LV Inter-Cafe Transit"), ("location_id", "=", False)],
                    {"name": "LV Inter-Cafe Transit", "usage": "view", "company_id": company.id, "location_id": False, "active": True})
    route = ensure(R, "cafe_transfer_route", [("name", "=", "LV Inter-Cafe Transfer")],
                   {"name": "LV Inter-Cafe Transfer", "company_id": company.id, "active": True,
                    "product_selectable": False, "product_categ_selectable": False, "warehouse_selectable": False})
    for a, b in [("DLA", "RSAM"), ("RSAM", "DLA")]:
        key = a.lower() + "_to_" + b.lower()
        transit = ensure(L, "transit_" + key, [("location_id", "=", parent.id), ("name", "=", a + " to " + b)],
                         {"name": a + " to " + b, "location_id": parent.id, "usage": "transit", "company_id": company.id, "active": True})
        require(not transit.warehouse_id, "Transit must be outside warehouses")
        def operation(w, label, seq, src, dst, xid):
            return ensure(P, xid, [("warehouse_id", "=", w.id), ("sequence_code", "=", seq)],
                          {"name": label, "warehouse_id": w.id, "code": "internal", "sequence_code": seq,
                           "default_location_src_id": src.id, "default_location_dest_id": dst.id,
                           "use_existing_lots": True, "use_create_lots": False, "active": True})
        out = operation(wh[a], "Transfer Out to " + b, "TO" + b, wh[a].lot_stock_id, transit, "dispatch_" + key)
        inc = operation(wh[b], "Transfer In from " + a, "FROM" + a, transit, wh[b].lot_stock_id, "receipt_" + key)
        rule = ensure(S, "push_" + key, [("location_src_id", "=", transit.id), ("action", "in", ["push", "pull_push"])],
                      {"name": a + " to " + b + " - Receipt", "route_id": route.id, "company_id": company.id,
                       "action": "push", "auto": "manual", "location_src_id": transit.id,
                       "location_dest_id": wh[b].lot_stock_id.id, "picking_type_id": inc.id,
                       "warehouse_id": False, "propagate_cancel": True, "active": True})
        print("VERIFIED:", a, "->", transit.complete_name, "->", b, "| OPERATIONS:", out.id, inc.id, "| PUSH:", rule.id)
    company.write({"po_double_validation": "one_step"})
    env.flush_all()
    require(company.po_double_validation == "one_step", "Approval mismatch")
    print("PO APPROVAL:", company.po_double_validation)
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

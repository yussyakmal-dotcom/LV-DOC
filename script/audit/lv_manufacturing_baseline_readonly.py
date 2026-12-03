"""READ ONLY: manufacturing warehouse, operation types, locations and route baseline."""
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    if env.cr.dbname != "lv-odoo-db":
        raise RuntimeError("Wrong database")
    company = env["res.company"].sudo().search([])
    if len(company) != 1 or company.name != "LA VISIONE":
        raise RuntimeError("Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    def show(rec, fields):
        parts = []
        for name in fields:
            if name not in rec._fields:
                parts.append(name + "=FIELD_ABSENT")
                continue
            val = rec[name]
            if rec._fields[name].type in ("many2one", "one2many", "many2many"):
                val = [(x.id, x.display_name) for x in val]
            parts.append(name + "=" + str(val))
        print(rec.id, "|", " | ".join(parts))
    print("WAREHOUSES")
    for w in model("stock.warehouse").search([("company_id","=",company.id)], order="id"):
        show(w, ["name","code","active","manufacture_steps","manufacture_to_resupply","lot_stock_id","view_location_id","manu_type_id","pbm_type_id","sam_type_id","pbm_loc_id","sam_loc_id","manufacture_pull_id"])
    print("OPERATION TYPES")
    for p in model("stock.picking.type").search([("company_id","=",company.id)],order="id"):
        show(p, ["name","code","active","warehouse_id","default_location_src_id","default_location_dest_id","sequence_code","reservation_method"])
    print("LOCATIONS")
    for l in model("stock.location").search([("company_id","in",[False,company.id]),("usage","in",["internal","production","transit","view"])],order="id"):
        show(l,["complete_name","usage","active","company_id","location_id"])
    print("ROUTES AND RULES")
    for r in model("stock.route").search([("company_id","in",[False,company.id])],order="id"):
        show(r,["name","active","warehouse_selectable","product_selectable","product_categ_selectable","warehouse_ids"])
        for rule in r.rule_ids:
            show(rule,["name","active","action","warehouse_id","picking_type_id","location_src_id","location_dest_id","procure_method"])
    print("MANUFACTURING PRODUCT ROUTE DISTRIBUTION")
    from collections import Counter
    boms = model("mrp.bom").search([("active","=",True),("company_id","=",company.id),("type","=","normal")])
    dist=Counter()
    for b in boms:
        p=b.product_id or b.product_tmpl_id.product_variant_id
        dist[(tuple(p.route_ids.mapped("display_name")),tuple(p.categ_id.route_ids.mapped("display_name")),p.is_storable)] += 1
    for key,count in sorted(dist.items(), key=lambda x:str(x[0])):
        print("COUNT:",count,"| PRODUCT ROUTES:",key[0],"| CATEGORY ROUTES:",key[1],"| STORABLE:",key[2])
    print("NORMAL BOMS:",len(boms))
    print("AUDIT COMPLETED")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

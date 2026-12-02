"""Apply approved Green Day changes only. Never create missing BoMs or archive SKU."""
def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def inspect():
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    P, B, L = map(model, ["product.product", "mrp.bom", "mrp.bom.line"])
    products = {}
    for sku in ("50272", "50553", "50360"):
        p = P.search([("default_code", "=", sku)])
        require(len(p) == 1 and p.active, "Missing/ambiguous/archived SKU: " + sku)
        require(P.search_count([("product_tmpl_id", "=", p.product_tmpl_id.id)]) == 1,
                "Multiple variants: " + sku)
        products[sku] = p
        print("PRODUCT:", sku, "|", p.id, "|", p.display_name, "| UOM:", p.uom_id.name)
    wip, old, menu = (products[k] for k in ("50272", "50553", "50360"))
    cup = env.ref("lv_inventory.uom_cup")
    require(cup.active and cup.name == "Cup", "Invalid Cup UoM")
    def boms(p):
        return B.search([("product_tmpl_id", "=", p.product_tmpl_id.id)])
    wb, mb, ob = boms(wip), boms(menu), boms(old)
    for b in wb | mb | ob:
        print("BOM:", b.id, "| SKU:", b.product_tmpl_id.default_code,
              "| ACTIVE:", b.active, "| TYPE:", b.type, "| OUTPUT:", b.product_qty, b.uom_id.name)
    refs = L.search([("product_id", "in", [wip.id, old.id])])
    for l in refs:
        print("COMPONENT:", l.id, "| PARENT:", l.bom_id.product_tmpl_id.default_code,
              "| SKU:", l.product_id.default_code, "| QTY:", l.product_qty, l.uom_id.name)
    history = {}
    for sku in ("50272", "50553"):
        p = products[sku]
        checks = [("stock.move", "product_id"), ("stock.quant", "product_id"),
                  ("purchase.order.line", "product_id"), ("sale.order.line", "product_id"),
                  ("pos.order.line", "product_id"), ("account.move.line", "product_id"),
                  ("mrp.production", "product_id")]
        history[sku] = {}
        for name, field in checks:
            if name in env.registry.models:
                count = model(name).search_count([(field, "=", p.id)])
                history[sku][name] = count
        print("HISTORY:", sku, history[sku])
    print("BOM COUNTS: WIP", len(wb), "| MENU", len(mb), "| OLD", len(ob))
    print("WIP ALTERNATIVE UOMS:", wip.product_tmpl_id.uom_ids.mapped("name"))
    return model, wip, old, menu, cup, wb, mb, ob, refs, history

try:
    model, wip, old, menu, cup, wb, mb, ob, refs, history = inspect()
    require(len(wb) <= 1 and len(mb) <= 1, "Multiple BoMs: review")
    require(not wb or (wb.active and wb.type == "normal"), "Unexpected WIP BoM")
    require(not mb or mb.active, "Menu BoM archived")
    target = refs.filtered(lambda l: l.bom_id in mb)
    require(not mb or len(target) == 1, "Expected exactly one Green Day WIP component")
    require(not target or target.product_qty == 1, "Unexpected menu consumption")
    require(not wb or wb.product_qty == 10, "Unexpected WIP yield")
    require(not (refs.filtered(lambda l: l.product_id == wip and l not in target and l.uom_id != cup)),
            "Other WIP component references need UoM review")
    byproducts = model("mrp.bom.byproduct").search([("product_id", "=", wip.id)])
    require(not byproducts.filtered(lambda l: l.uom_id != cup), "WIP byproduct UoM needs review")
    change_base = wip.uom_id != cup
    if change_base:
        require(not any(history["50272"].values()), "WIP transaction or quant exists")
        require(not wip.product_tmpl_id.uom_ids, "Alternative UoMs need review")
        require(not model("stock.warehouse.orderpoint").search_count([("product_id", "=", wip.id)]),
                "WIP replenishment rules exist")
        require(not model("product.supplierinfo").search_count([("product_tmpl_id", "=", wip.product_tmpl_id.id)]),
                "WIP supplier data exists")
    change_wb = bool(wb and wb.uom_id != cup)
    change_line = bool(target and (target.product_id != wip or target.uom_id != cup))
    changed_boms = (wb if change_wb else wb.browse()) | (mb if change_line else mb.browse())
    if changed_boms:
        require(not model("mrp.production").search_count([("bom_id", "in", changed_boms.ids)]),
                "Manufacturing history uses target BoM")
    if change_base:
        wip.product_tmpl_id.write({"uom_id": cup.id})
    if change_wb:
        wb.write({"uom_id": cup.id})
    if change_line:
        target.write({"product_id": wip.id, "uom_id": cup.id})
    env.flush_all()
    env.invalidate_all()
    require(wip.uom_id == cup, "Base UoM verification failed")
    require(not wb or (wb.product_qty == 10 and wb.uom_id == cup), "WIP BoM verification failed")
    require(not target or (target.product_id == wip and target.product_qty == 1 and target.uom_id == cup),
            "Menu component verification failed")
    print("BASE UOM: 50272 Cup", "| UPDATED:", change_base)
    print("WIP BOM:", "10 Cup VERIFIED" if wb else "NOT IMPORTED - use corrected CSV")
    print("MENU BOM:", "50272 1 Cup VERIFIED" if mb else "NOT IMPORTED - use corrected CSV")
    print("50553: PRESERVED")
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

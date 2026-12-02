"""Read-only audit of approved Green Day SKU consolidation."""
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
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    inspect()
    print("AUDIT: PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

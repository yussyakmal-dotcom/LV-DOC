"""Read-only audit of rice and ice base UoM."""
def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def inspect():
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    P = model("product.product")
    gram = env.ref("uom.product_uom_gram")
    kg = env.ref("uom.product_uom_kgm")
    require(gram.active and kg.active, "Inactive target UoM")
    require(abs(kg._compute_quantity(1, gram, round=False)-1000)<0.000001, "Kg/Gram conversion invalid")
    plans = []
    for sku, name, expected in [("50426","Beras","Cup"),("50432","Es Batu","Cup")]:
        p = P.search([("default_code","=",sku)])
        require(len(p)==1 and p.active and p.name==name, "Unexpected SKU: "+sku)
        t = p.product_tmpl_id
        require(P.search_count([("product_tmpl_id","=",t.id)])==1, "Multiple variants: "+sku)
        require(not p.company_id or p.company_id==company, "Wrong product company")
        print("PRODUCT:",sku,"| VARIANT:",p.id,"| TEMPLATE:",t.id,"| UOM:",p.uom_id.name,
              "| ALTERNATIVES:",t.uom_ids.mapped("name"))
        counts = {}
        for m, domain in [
            ("stock.move",[("product_id","=",p.id)]),
            ("stock.move.line",[("product_id","=",p.id)]),
            ("stock.quant",[("product_id","=",p.id)]),
            ("purchase.order.line",[("product_id","=",p.id)]),
            ("sale.order.line",[("product_id","=",p.id)]),
            ("pos.order.line",[("product_id","=",p.id)]),
            ("account.move.line",[("product_id","=",p.id)]),
            ("mrp.production",[("product_id","=",p.id)]),
            ("mrp.bom",[("product_tmpl_id","=",t.id)]),
            ("mrp.bom.line",[("product_id","=",p.id)]),
            ("mrp.bom.byproduct",[("product_id","=",p.id)]),
            ("stock.warehouse.orderpoint",[("product_id","=",p.id)]),
            ("product.supplierinfo",[("product_tmpl_id","=",t.id)])]:
            if m in env.registry.models:
                counts[m]=model(m).search_count(domain)
        print("REFERENCES:",sku,counts)
        # Standard cost is expressed per base UoM; never reinterpret nonzero values.
        print("STANDARD PRICE:",sku,p.standard_price)
        print("SALE PRICE:",sku,t.list_price)
        blockers=[]
        if p.uom_id != gram:
            if p.uom_id.name != expected: blockers.append("unexpected old UoM")
            if any(counts.values()): blockers.append("transaction or reference exists")
            if p.standard_price != 0 or t.list_price != 1: blockers.append("unit price review required")
            if t.uom_ids - (kg if sku=="50426" else gram.browse()): blockers.append("alternative UoM review required")
        elif sku=="50426" and kg not in t.uom_ids and counts.get("product.supplierinfo",0):
            blockers.append("supplier UoM review required")
        if p.standard_price != 0 or t.list_price != 1:
            blockers.append("approved prices differ")
        if t.uom_ids - (kg if sku=="50426" else gram.browse()):
            blockers.append("unexpected alternative UoM")
        print("BLOCKERS:",sku,blockers)
        plans.append((sku,p,t,blockers))
    return gram,kg,plans

try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    gram,kg,plans=inspect()
    print("AUDIT:", "REVIEW REQUIRED" if any(x[3] for x in plans) else "PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

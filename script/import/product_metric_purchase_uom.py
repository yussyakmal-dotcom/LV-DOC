"""Add standard metric alternatives to purchasable products only.
Run in Odoo shell. Preserve base UoM and existing alternatives.
"""
from odoo import Command

try:
    if env.cr.dbname != "lv-odoo-db":
        raise RuntimeError("Wrong database")
    P = env["product.template"].sudo()
    U = env["uom.uom"].sudo()
    field = P._fields["uom_ids"]
    if field.type != "many2many" or field.comodel_name != "uom.uom":
        raise RuntimeError("Unexpected uom_ids schema")
    gram = env.ref("uom.product_uom_gram")
    kg = env.ref("uom.product_uom_kgm")
    ml = env.ref("uom.product_uom_milliliter")
    liter = env.ref("uom.product_uom_litre")
    units = gram | kg | ml | liter
    if not all(u.active for u in units):
        raise RuntimeError("Inactive metric unit")
    for source, target in [(kg, gram), (liter, ml)]:
        qty = source._compute_quantity(1.0, target, round=False)
        if abs(qty - 1000.0) > 0.000001:
            raise RuntimeError("Unexpected metric conversion: " + source.name)
    pairs = {gram.id: kg.id, kg.id: gram.id, ml.id: liter.id, liter.id: ml.id}
    products = P.search([("purchase_ok", "=", True), ("uom_id", "in", list(pairs))])
    if not products:
        raise RuntimeError("No eligible products")
    before = {p.id: (p.uom_id.id, set(p.uom_ids.ids)) for p in products}
    changed = 0
    for p in products:
        alt = pairs[p.uom_id.id]
        if alt not in p.uom_ids.ids:
            p.write({"uom_ids": [Command.link(alt)]})
            changed += 1
    env.flush_all()
    env.invalidate_all()
    for p in products:
        base, old = before[p.id]
        if p.uom_id.id != base or set(p.uom_ids.ids) != old | {pairs[base]}:
            raise RuntimeError("Verification failed: " + p.display_name)
    for base, alt in pairs.items():
        count = sum(1 for p in products if p.uom_id.id == base)
        print("VERIFIED:", U.browse(base).name, "->", U.browse(alt).name, "| PRODUCTS:", count)
    print("TARGETS:", len(products))
    print("UPDATED:", changed)
    print("UNCHANGED:", len(products) - changed)
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

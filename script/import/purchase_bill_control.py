"""Set received-quantity purchase billing for existing purchasable products.
Set native ir.default for future products. No transaction creation.
"""
import json

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

try:
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    P = env["product.template"].sudo().with_company(company)
    D = env["ir.default"].sudo().with_company(company)
    field = "purchase_method"
    require("receive" in dict(P.fields_get([field])[field]["selection"]),
            "Received quantities not available")
    field_id = env["ir.model.fields"]._get("product.template", field).id
    overrides = D.search([("field_id", "=", field_id),
                          ("company_id", "in", [False, company.id]),
                          ("user_id", "!=", False), ("condition", "=", False)])
    require(all(json.loads(r.json_value) == "receive" for r in overrides),
            "Conflicting user-specific defaults; review before applying")
    products = P.search([("purchase_ok", "=", True)])
    require(bool(products), "No purchasable products")
    changed = products.filtered(lambda p: p.purchase_method != "receive")
    if changed:
        changed.write({field: "receive"})
    D.set("product.template", field, "receive", company_id=company.id)
    env.flush_all()
    env.invalidate_all()
    require(all(p.purchase_method == "receive" for p in products),
            "Product verification failed")
    require(P.default_get([field]).get(field) == "receive",
            "Default verification failed")
    print("PURCHASABLE PRODUCTS:", len(products))
    print("UPDATED:", len(changed))
    print("RECEIVED QUANTITIES:", len(products))
    print("DEFAULT NEW PRODUCTS:", P.default_get([field])[field])
    print("NOTE: native service type computation may default to ordered quantities")
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

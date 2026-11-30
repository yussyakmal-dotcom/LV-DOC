"""Configure LV restaurant sales tax; preserve localization taxes."""
from odoo import Command

def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    companies = env["res.company"].sudo().search([])
    require(len(companies) == 1, "Expected one company")
    company = companies
    A = env["account.account"].sudo().with_company(company)
    account = A.search([("code", "=", "210205")])
    require(len(account) == 1 and account.account_type == "liability_current"
            and account.allow_posting, "Invalid regional tax account")
    T = env["account.tax"].sudo().with_company(company).with_context(active_test=False)
    G = env["account.tax.group"].sudo().with_company(company)
    P = env["product.template"].sudo().with_company(company)
    require(not env["account.move"].sudo().search_count([("state", "=", "posted")]),
            "Posted accounting entries exist; review before changing defaults")
    group = G.search([("name", "=", "PBJT"), ("company_id", "=", company.id)])
    require(len(group) <= 1, "Duplicate PBJT group")
    if not group:
        group = G.create({"name": "PBJT", "company_id": company.id})
    tax = T.search([("name", "=", "PBJT 10%"), ("company_id", "=", company.id)])
    require(len(tax) <= 1, "Duplicate PBJT tax")
    vals = {"name": "PBJT 10%", "company_id": company.id, "type_tax_use": "sale",
            "amount_type": "percent", "amount": 10.0, "tax_group_id": group.id,
            "description": "PBJT 10%"}
    require("price_include_override" in T._fields, "Unexpected price inclusion schema")
    vals["price_include_override"] = "tax_excluded"
    if not tax:
        tax = T.create(vals)
    else:
        require(tax.active and tax.type_tax_use == "sale" and tax.amount_type == "percent"
                and tax.amount == 10 and not tax.price_include and tax.tax_group_id == group,
                "Existing PBJT configuration differs")
    require(not tax.price_include, "Tax must be price excluded")
    for lines in [tax.invoice_repartition_line_ids, tax.refund_repartition_line_ids]:
        taxlines = lines.filtered(lambda l: l.repartition_type == "tax")
        require(len(taxlines) == 1 and taxlines.factor_percent == 100, "Unexpected repartition")
        taxlines.write({"account_id": account.id, "tag_ids": [Command.clear()]})
        require(taxlines.account_id == account, "Tax account verification failed")
    ids = [14,15,16,18,19,25,26,27]
    categories = [env.ref("lv_inventory.category_" + str(i)).id for i in ids]
    # Restrict cleanup to imported LV category hierarchy, not native demo products.
    products = P.search([("categ_id", "child_of", env.ref("lv_inventory.category_0").id)])
    require(len(products) == 393, "Unexpected product master count")
    taxable = products.filtered(lambda p: p.categ_id.id in categories and p.sale_ok)
    others = products - taxable
    require(not env["account.move.line"].sudo().search_count([("product_id", "in", products.product_variant_ids.ids)]),
            "Product accounting history exists; review before bulk update")
    taxable.write({"taxes_id": [Command.set(tax.ids)], "supplier_taxes_id": [Command.clear()]})
    others.write({"taxes_id": [Command.clear()], "supplier_taxes_id": [Command.clear()]})
    company.write({"account_sale_tax_id": False, "account_purchase_tax_id": False})
    env.flush_all()
    env.invalidate_all()
    require(all(p.taxes_id == tax and not p.supplier_taxes_id for p in taxable), "Taxable verification failed")
    require(all(not p.taxes_id and not p.supplier_taxes_id for p in others), "Other product verification failed")
    print("TAX:", tax.name, "| RATE:", tax.amount, "| PRICE INCLUDED:", tax.price_include)
    print("ACCOUNT:", account.code, account.name)
    print("PRODUCTS:", len(products), "| PBJT:", len(taxable), "| NO SALES TAX:", len(others))
    print("DEFAULT SALES/PURCHASE TAX: CLEARED")
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

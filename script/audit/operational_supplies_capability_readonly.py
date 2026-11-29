"""Inspect native tracked goods, billing and closing capabilities before supplies test.
Read-only; no business data embedded.
"""
import os
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    assert env.cr.dbname == os.environ["LV_CATEGORY_DB"]
    company = env["res.company"].sudo().search([])
    assert len(company) == 1 and company.name == os.environ["LV_CATEGORY_COMPANY"]
    P = env["product.template"].sudo().with_company(company)
    C = env["product.category"].sudo().with_company(company)
    A = env["account.account"].sudo().with_company(company).with_context(active_test=False)
    print("DATABASE:", env.cr.dbname, "COMPANY:", company.name)
    accounts = A.search([("active", "=", True)])
    print("COA_ACTIVE:", len(accounts), "POSTING_ALLOWED:", len(accounts.filtered("allow_posting")),
          "POSTING_BLOCKED:", len(accounts.filtered(lambda a: not a.allow_posting)))
    for model, fields in [(P, ["type", "is_storable", "valuation", "cost_method", "purchase_method",
                               "property_account_expense_id", "standard_price", "uom_id", "uom_ids"]),
                          (C, ["property_valuation", "property_cost_method", "property_stock_valuation_account_id",
                               "property_account_expense_categ_id"])]:
        for name in fields:
            f = model._fields.get(name)
            if not f:
                print("FIELD:", model._name, name, "MISSING")
                continue
            info = model.fields_get([name])[name]
            print("FIELD:", model._name, name, f.type, "selection=", info.get("selection"),
                  "related=", f.related, "readonly=", f.readonly)
    for name in ["purchase.order", "stock.picking", "account.move", "stock.quant"]:
        print("MODEL:", name, name in env)
    for name in dir(company):
        if any(word in name for word in ("inventory_valuation", "stock_valuation", "inventory_closing")):
            if not name.startswith("__"):
                print("COMPANY_CAPABILITY:", name)
    print("AUDIT: PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

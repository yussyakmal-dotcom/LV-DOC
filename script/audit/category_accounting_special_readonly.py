"""Read-only focused category/account audit. No private identifiers embedded.
Run in Odoo shell with LV_CATEGORY_CSV pointing to the completed stage CSV.
"""
import csv
import os
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    assert env.cr.dbname == os.environ["LV_CATEGORY_DB"]
    company = env["res.company"].sudo().search([])
    assert len(company) == 1 and company.name == os.environ["LV_CATEGORY_COMPANY"]
    C = env["product.category"].sudo().with_company(company)
    A = env["account.account"].sudo().with_company(company)
    with open(os.environ["LV_CATEGORY_CSV"], encoding="utf-8-sig") as f:
        ids = [env.ref(r["category_external_id"]).id for r in csv.DictReader(f)]
    excluded = C.search([("id", "not in", ids)])
    assert len(excluded) == int(os.environ["LV_CATEGORY_EXCLUDED"])
    fields = ["property_cost_method", "property_valuation", "property_stock_valuation_account_id",
              "property_account_income_categ_id", "property_account_expense_categ_id",
              "account_stock_variation_id", "property_price_difference_account_id"]
    def fmt(rec, field):
        if field not in rec._fields:
            return "MISSING"
        v = rec[field]
        if rec._fields[field].type == "many2one":
            return v.code if v and v._name == "account.account" else (v.display_name if v else "-")
        return str(v)
    print("DATABASE:", env.cr.dbname, "COMPANY:", company.name)
    for c in excluded:
        print("EXCLUDED:", c.id, c.get_external_id().get(c.id), c.complete_name,
              " | ".join(f"{f}={fmt(c,f)}" for f in fields))
    stocks = C.browse(ids).mapped("property_stock_valuation_account_id")
    for a in stocks:
        print("STOCK:", a.code, "variation=", fmt(a,"account_stock_variation_id"),
              "closing_expense=", fmt(a,"account_stock_expense_id"))
    print("COMPANY:", " | ".join(f"{f}={fmt(company,f)}" for f in
          ["account_stock_valuation_id", "account_stock_journal_id", "cost_method", "inventory_valuation"]))
    print("EXCLUDED_COUNT:", len(excluded))
    print("AUDIT: PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

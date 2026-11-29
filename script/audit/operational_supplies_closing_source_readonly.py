"""Inspect installed native valuation and closing implementation without writes."""
import inspect
import os
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    assert env.cr.dbname == os.environ["LV_CATEGORY_DB"]
    company = env["res.company"].sudo().search([])
    assert len(company) == 1 and company.name == os.environ["LV_CATEGORY_COMPANY"]
    for model, names in [
        (company, ["_get_inventory_valuation_products_domain", "_get_inventory_valuation_products",
                   "_get_stock_valuation_account_vals", "_action_close_stock_valuation"]),
        (env["product.template"], ["_compute_valuation", "_compute_cost_method"]),
        (env["product.product"], ["_get_product_accounts"]),
    ]:
        for name in names:
            method = getattr(model, name, None)
            print("SOURCE:", model._name, name)
            if method is None:
                print("MISSING")
                continue
            seen = set()
            for cls in type(model).__mro__:
                fn = cls.__dict__.get(name)
                if fn is None:
                    continue
                try:
                    fn = inspect.unwrap(fn)
                    src = inspect.getsource(fn)
                    if src not in seen:
                        seen.add(src)
                        print("FILE:", inspect.getsourcefile(fn))
                        print(src)
                except (TypeError, OSError) as exc:
                    print("UNAVAILABLE:", exc)
    print("AUDIT: PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

"""Verify additional COA CSV against live single-company database, read-only.
LV_COA_CSV is a private input. Missing accounts are CREATE candidates only.
"""
import csv
import os

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    require(env.cr.dbname == os.environ["LV_COA_DB"], "Database mismatch")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1 and company.name == os.environ["LV_COA_COMPANY"], "Company mismatch")
    A = env["account.account"].sudo().with_company(company).with_context(active_test=False)
    types = {"Income": "income", "Current Liabilities": "liability_current", "Expenses": "expense"}
    with open(os.environ["LV_COA_CSV"], encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == int(os.environ["LV_COA_COUNT"]), "Row count mismatch")
    require(len({r["code"] for r in rows}) == len(rows), "Duplicate CSV code")
    require(len({r["id"] for r in rows}) == len(rows), "Duplicate CSV external ID")
    require(all(k in A._fields for k in ("company_ids", "allow_posting", "parent_id")), "Unexpected model schema")
    create, keep = 0, 0
    for r in rows:
        require(r["reconcile"] in ("True", "False") and r["allow_posting"] == "True", "Invalid flags")
        typ = types[r["account_type"]]
        parent = env.ref(r["parent_id/id"], raise_if_not_found=False)
        require(parent and parent._name == A._name, "Invalid parent")
        parent = A.browse(parent.id)
        require(company.id in parent.company_ids.ids and not parent.allow_posting
                and r["code"].startswith(parent.code) and r["code"] != parent.code, "Invalid parent hierarchy")
        found = A.search([("code", "=", r["code"]), ("company_ids", "in", [company.id])])
        ext = env.ref(r["id"], raise_if_not_found=False)
        require(len(found) <= 1, "Duplicate live code")
        if not found:
            require(not ext, "External ID collision")
            create += 1
            print("CREATE:", r["code"], r["name"], "PARENT:", parent.code)
        else:
            require(ext and ext._name == A._name and ext.id == found.id, "Code/XMLID collision")
            require(found.name == r["name"] and found.account_type == typ
                    and found.reconcile == (r["reconcile"] == "True") and found.allow_posting
                    and found.parent_id.id == parent.id and found.active, "Existing account differs")
            keep += 1
            print("KEEP:", found.code, found.name)
    print("CREATE:", create, "KEEP:", keep)
    print("AUDIT: PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

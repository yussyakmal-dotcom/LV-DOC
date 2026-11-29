"""Generic guarded category accounting importer; run using Odoo shell.
Private CSV input must be supplied separately. DRY_RUN is default.
No account/category creation. Native stock account variation links are explicitly
planned and verified; category expense and closing expense remain distinct.
"""
import csv
import hashlib
import io
import json
import os
from pathlib import Path

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                      separators=(",", ":")).encode()).hexdigest()

def run():
    mode = os.environ.get("LV_CATEGORY_MODE", "DRY_RUN")
    require(mode in ("DRY_RUN", "TEST_WRITE", "APPLY"), "Invalid mode")
    require(env.cr.dbname == os.environ["LV_CATEGORY_DB"], "Wrong database")
    companies = env["res.company"].sudo().search([])
    require(len(companies) == 1 and companies.name == os.environ["LV_CATEGORY_COMPANY"],
            "Company mismatch")
    company = companies
    C = env["product.category"].sudo().with_company(company).with_context(
        allowed_company_ids=[company.id], active_test=False)
    A = env["account.account"].sudo().with_company(company).with_context(
        allowed_company_ids=[company.id], active_test=False)
    raw = Path(os.environ["LV_CATEGORY_CSV"]).read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    columns = ["category_external_id", "cost_method", "valuation",
               "stock_account_code", "income_account_code",
               "expense_account_code", "variation_account_code"]
    require(reader.fieldnames == columns, "Unexpected CSV columns")
    rows = list(reader)
    require(len(rows) == int(os.environ["LV_CATEGORY_COUNT"]), "Row count mismatch")
    require(all(None not in r and None not in r.values() for r in rows), "Malformed CSV")
    require(len({r["category_external_id"] for r in rows}) == len(rows), "Duplicate XMLID")

    def resolve(candidates):
        found = [f for f in candidates if f in C._fields
                 and C._fields[f].type == "many2one"
                 and C._fields[f].comodel_name == "account.account"]
        require(len(found) == 1, "Missing/ambiguous category field: " + str(candidates))
        return found[0]

    fields = {
        "stock_account_code": resolve(["property_stock_valuation_account_id", "account_stock_valuation_id"]),
        "variation_account_code": resolve(["account_stock_variation_id", "property_stock_variation_account_id"]),
        "income_account_code": resolve(["property_account_income_categ_id"]),
        "expense_account_code": resolve(["property_account_expense_categ_id"]),
    }
    selections = {"cost_method": "property_cost_method", "valuation": "property_valuation"}
    for field in selections.values():
        require(field in C._fields and C._fields[field].type == "selection", "Missing field " + field)
    print("FIELDS:", fields)
    for field in list(fields.values()) + list(selections.values()):
        f = C._fields[field]
        print("FIELD_META:", field, "compute=", f.compute, "inverse=", f.inverse,
              "related=", f.related, "stored=", f.store, "company_dependent=", f.company_dependent)
    require("allow_posting" in A._fields, "Posting guard missing")
    def account(code):
        require(bool(code), "Missing required account code")
        domain = [("code", "=", code)]
        if "company_ids" in A._fields:
            domain.append(("company_ids", "in", [company.id]))
        elif "company_id" in A._fields:
            domain.append(("company_id", "=", company.id))
        else:
            raise RuntimeError("Unknown account company schema")
        rec = A.search(domain)
        require(len(rec) == 1, "Missing/duplicate account: " + code)
        require(rec.allow_posting and ("active" not in A._fields or rec.active)
                and ("deprecated" not in A._fields or not rec.deprecated),
                "Inactive/blocked account: " + code)
        return rec.id

    def value(rec, field):
        v = rec[field]
        return v.id if rec._fields[field].type == "many2one" else v

    all_fields = list(selections.values()) + list(fields.values())
    stock_field = fields["stock_account_code"]
    variation_field = fields["variation_account_code"]
    require(C._fields[variation_field].related == (stock_field, "account_stock_variation_id")
            or C._fields[variation_field].related == stock_field + ".account_stock_variation_id",
            "Unexpected native variation relation")
    link_field = "account_stock_variation_id"
    require(link_field in A._fields and A._fields[link_field].type == "many2one"
            and A._fields[link_field].comodel_name == "account.account"
            and not A._fields[link_field].related, "Unsupported account variation field")
    links = {}
    plan, seen = [], set()
    for r in rows:
        rec = env.ref(r["category_external_id"], raise_if_not_found=False)
        require(rec and rec._name == C._name and rec.exists(), "Invalid XMLID: " + r["category_external_id"])
        rec = C.browse(rec.id)
        require(rec.id not in seen, "Duplicate category record")
        seen.add(rec.id)
        vals = {}
        for col, field in selections.items():
            require(r[col] in dict(C.fields_get([field])[field]["selection"]), "Invalid selection: " + col)
            vals[field] = r[col]
        for col, field in fields.items():
            if col == "income_account_code" and not r[col]:
                continue
            vals[field] = account(r[col])
        before = {f: value(rec, f) for f in all_fields}
        expected = dict(before, **vals)
        stock_id, variation_id = vals[stock_field], vals[variation_field]
        require(stock_id != variation_id, "Self-referencing stock account")
        require(stock_id not in links or links[stock_id] == variation_id,
                "Conflicting variation mapping for shared stock account")
        links[stock_id] = variation_id
        delta = {f: v for f, v in vals.items() if f != variation_field and before[f] != v}
        plan.append((rec, r["category_external_id"], before, expected, delta))
        print("PLAN:", r["category_external_id"], rec.complete_name, "CHANGE" if delta else "KEEP",
              json.dumps(r, ensure_ascii=False))
    excluded = C.search([("id", "not in", sorted(seen))])
    require(len(excluded) == int(os.environ["LV_CATEGORY_EXCLUDED"]), "Excluded count mismatch")
    def snapshot(records):
        return {r.id: {f: value(r, f) for f in all_fields} for r in records}
    excluded_before = snapshot(excluded)
    account_plan = []
    for stock_id, target_id in sorted(links.items()):
        stock = A.browse(stock_id)
        require(stock.account_type == "asset_current", "Unexpected inventory account type: " + stock.code)
        require(set(stock.company_ids.ids) == {company.id} if "company_ids" in A._fields
                else stock.company_id.id == company.id, "Shared inventory account unsupported")
        old_id = stock[link_field].id
        affected = excluded.filtered(lambda rec: rec[stock_field].id == stock_id)
        require(old_id == target_id or not affected,
                "Excluded categories use stock account " + stock.code)
        if old_id != target_id:
            require(not old_id, "Existing different variation link on " + stock.code)
            require(company.account_stock_valuation_id.id != stock_id,
                    "Company default inventory account would change")
            require(not env["account.move.line"].sudo().search_count([("account_id", "=", stock_id)]),
                    "Inventory account already has journal items: " + stock.code)
            P = env["product.template"].sudo().with_company(company).with_context(active_test=False)
            require(not P.search_count([("categ_id", "in", C.search([("id", "not in", sorted(seen))]).filtered(
                lambda rec: rec[stock_field].id == stock_id).ids)]), "Excluded products affected")
        account_plan.append((stock_id, old_id, target_id))
        print("ACCOUNT_PLAN:", stock.code, "before=", old_id, "target=", target_id,
              "excluded_users=", len(affected))
    fingerprint = digest(["native-variation-v2", env.cr.dbname, company.id, hashlib.sha256(raw).hexdigest(),
                          [(r.id, x, r.complete_name, b, e) for r, x, b, e, d in plan],
                          excluded_before, fields, account_plan])
    print("CSV_SHA256:", hashlib.sha256(raw).hexdigest())
    print("FINGERPRINT:", fingerprint)
    print("TARGETS:", len(plan), "EXCLUDED:", len(excluded))
    print("CHANGES:", sum(bool(d) for r, x, b, e, d in plan))
    print("PREFLIGHT: PASS")
    if mode == "DRY_RUN":
        print("DRY_RUN: PASS")
        return
    require(os.environ.get("LV_CATEGORY_APPROVED_FINGERPRINT") == fingerprint,
            "Approved dry-run fingerprint mismatch")
    if mode == "APPLY":
        require(os.environ.get("LV_CATEGORY_CONFIRM") == "APPLY_APPROVED_MAPPING", "Explicit approval missing")
    else:
        require(os.environ.get("LV_CATEGORY_CONFIRM") == "TEST_ROLLBACK_MAPPING", "Test approval missing")
    for stock_id, old_id, target_id in account_plan:
        if old_id != target_id:
            A.browse(stock_id).write({link_field: target_id})
    for rec, xmlid, before, expected, delta in plan:
        if delta:
            rec.write(delta)
    env.flush_all()
    env.invalidate_all()
    for stock_id, old_id, target_id in account_plan:
        require(A.browse(stock_id)[link_field].id == target_id, "Account link verification failed")
        print("ACCOUNT_VERIFY PASS:", A.browse(stock_id).code)
    mismatches = 0
    for rec, xmlid, before, expected, delta in plan:
        actual = {f: value(rec, f) for f in all_fields}
        differences = {f: {"before": before[f], "expected": expected[f], "actual": actual[f]}
                       for f in all_fields if actual[f] != expected[f]}
        if differences:
            mismatches += 1
            print("VERIFY DIFF:", xmlid, rec.complete_name, json.dumps(differences, ensure_ascii=False))
        else:
            print("VERIFY PASS:", xmlid, rec.complete_name)
    excluded_after = snapshot(excluded)
    for rid in excluded_before:
        if excluded_before[rid] != excluded_after.get(rid):
            print("EXCLUDED DIFF:", rid, excluded_before[rid], excluded_after.get(rid))
    print("MISMATCHED_CATEGORIES:", mismatches)
    if mode == "TEST_WRITE":
        env.cr.rollback()
        print("TEST_WRITE:", "PASS" if not mismatches and excluded_after == excluded_before else "FAIL")
        print("TEST_WRITE_ROLLBACK: SUCCESS")
        return
    require(not mismatches, "Post-write verification failed")
    require(excluded_after == excluded_before, "Excluded category changed")
    print("EXCLUDED_UNCHANGED: PASS")
    print("VERIFIED:", len(plan), "/", len(rows))
    env.cr.commit()
    print("COMMIT: SUCCESS")
    print("CATEGORY_ACCOUNTING: APPLIED")

try:
    env.cr.rollback()
    if os.environ.get("LV_CATEGORY_MODE", "DRY_RUN") == "DRY_RUN":
        env.cr.execute("SET TRANSACTION READ ONLY")
    run()
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise
finally:
    env.cr.rollback()
    print("TRANSACTION_CLOSED")

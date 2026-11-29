"""COA import planner / guarded ORM writer for Odoo 20.
Run via Odoo shell. Default DRY_RUN: database transaction READ ONLY.
Inputs are transferred separately; never store private CSVs in this repository.
APPLY requires approved CSVs, an isolated test DB, verified backup/restore,
a matching dry-run fingerprint and explicit operator acknowledgement.
No deletion, archival, opening balances, journal or tax configuration writes.
"""
import csv
import hashlib
import json
import os
from pathlib import Path

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def read_csv(path):
    raw = Path(path).read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8-sig").splitlines()))
    require(rows and all(None not in r and None not in r.values() for r in rows),
            "Invalid CSV structure")
    return rows, hashlib.sha256(raw).hexdigest()

mode = os.environ.get("LV_COA_MODE", "DRY_RUN")
require(mode in ("DRY_RUN", "APPLY"), "Invalid mode")
env.cr.rollback()
if mode == "DRY_RUN":
    env.cr.execute("SET TRANSACTION READ ONLY")
try:
    db = env.cr.dbname
    require(db == os.environ.get("LV_COA_DB"), "Explicit database mismatch")
    company_id = int(os.environ["LV_COA_COMPANY_ID"])
    Company = env["res.company"].sudo()
    company = Company.browse(company_id).exists()
    require(len(company) == 1 and Company.search_count([]) == 1,
            "Only verified single-company database supported")
    require(company.currency_id.name == "IDR", "Unexpected company currency")
    Account = env["account.account"].sudo().with_company(company).with_context(active_test=False)
    Group = env["account.group"].sudo().with_company(company)
    require("company_ids" in Account._fields and "company_id" in Group._fields,
            "Unsupported account/group company schema; inspect runtime")
    require(all(k in Group._fields for k in ("code_prefix_start", "code_prefix_end", "name")),
            "Unsupported group schema")
    rows, account_hash = read_csv(os.environ["LV_COA_ACCOUNTS"])
    groups, group_hash = read_csv(os.environ["LV_COA_GROUPS"])
    types = set(k for k, label in Account._fields["account_type"]._description_selection(Account.env))
    all_accounts = Account.search([])
    require(all(a.company_ids.ids == [company_id] for a in all_accounts),
            "Shared or foreign company accounts are unsupported")
    existing = {a.code: a for a in all_accounts}
    require(len(existing) == len(all_accounts), "Duplicate existing account codes")
    current_groups = Group.search([("company_id", "=", company_id)])
    require(len(set(r["code"] for r in rows)) == len(rows), "Duplicate input account codes")
    require(len(set(r["source_code"] for r in groups)) == len(groups), "Duplicate group prefixes")
    group_codes = {r["source_code"] for r in groups}
    require(not group_codes.intersection(r["code"] for r in rows), "Group/account code collision")
    blockers, group_plan, account_plan = [], [], []
    used_ids = set()
    for r in sorted(groups, key=lambda x: len(x["source_code"])):
        code = r["source_code"]
        require(code.isascii() and code.isdigit() and r["name"].strip(), "Invalid group")
        parent = r.get("source_parent", "")
        require(not parent or (parent in group_codes and code.startswith(parent) and code != parent),
                "Invalid group hierarchy")
        require(r["prefix_candidate"] == code, "Unexpected prefix")
        exact = current_groups.filtered(lambda g: g.code_prefix_start == code and g.code_prefix_end == code)
        overlapping = current_groups.filtered(lambda g:
            len(g.code_prefix_start or "") == len(code)
            and (g.code_prefix_start or "") <= code <= (g.code_prefix_end or ""))
        if len(exact) > 1 or (overlapping - exact):
            blockers.append("GROUP_PREFIX_CONFLICT:" + code)
        if exact and exact.name != r["name"]:
            blockers.append("GROUP_NAME_CONFLICT:" + code)
        if r.get("status") != "APPROVED":
            blockers.append("GROUP_NOT_APPROVED:" + code)
        group_plan.append(dict(code=code, name=r["name"], action="KEEP" if exact else "CREATE"))
    for r in rows:
        code, name, typ = r["code"], r["name"], r["odoo_type_candidate"]
        require(code.isascii() and code.isdigit() and name.strip(), "Invalid account")
        require(r["currency_source"] == company.currency_id.name, "Unexpected source currency")
        require(typ in types and typ != "equity_unaffected", "Invalid or protected special type")
        parent = r.get("source_parent", "")
        require(not parent or (parent in group_codes and code.startswith(parent)), "Invalid account parent")
        action = r["action_proposed"]
        if r.get("approval") != "APPROVED":
            blockers.append("ACCOUNT_NOT_APPROVED:" + code)
        rec = r["reconcile_candidate"]
        if rec not in ("TRUE", "FALSE"):
            blockers.append("RECONCILE_UNRESOLVED:" + code)
        reconcile = rec == "TRUE"
        if typ in ("asset_receivable", "liability_payable") and not reconcile:
            blockers.append("RECONCILE_REQUIRED:" + code)
        target = r.get("native_target", "")
        if action == "REVIEW_REQUIRED":
            blockers.append("REVIEW_REQUIRED:" + code)
        elif action == "CREATE_PROPOSED":
            if target or r.get("native_id") or code in existing:
                blockers.append("CREATE_COLLISION:" + code)
        elif action == "REUSE_ID_PROPOSED":
            a = existing.get(target)
            require(target and a and str(a.id) == r["native_id"], "Native identity mismatch")
            require(a.id not in used_ids, "Duplicate reuse ID")
            used_ids.add(a.id)
            if code in existing and existing[code].id != a.id:
                blockers.append("REUSE_COLLISION:" + code)
            if a.account_type != typ or a.reconcile != reconcile:
                blockers.append("REUSE_TYPE_OR_RECONCILE_CHANGE:" + code)
            if env["account.move.line"].sudo().search_count([("account_id", "=", a.id)]):
                blockers.append("NATIVE_HAS_JOURNAL_ITEMS:" + code)
            if a.account_type == "equity_unaffected":
                blockers.append("SPECIAL_ACCOUNT:" + code)
        else:
            blockers.append("UNSUPPORTED_ACTION:" + code)
        account_plan.append(dict(code=code, name=name, account_type=typ,
                                 reconcile=reconcile, action=action, native_target=target,
                                 native_id=r.get("native_id", "")))
    snapshot = [(a.id, a.code, a.name, a.account_type, a.reconcile,
                 a.write_date.isoformat() if a.write_date else None) for a in all_accounts.sorted("id")]
    group_snapshot = [(g.id, g.name, g.code_prefix_start, g.code_prefix_end,
                       g.write_date.isoformat() if g.write_date else None) for g in current_groups.sorted("id")]
    fingerprint = hashlib.sha256(json.dumps([db, company_id, account_hash, group_hash,
                      snapshot, group_snapshot], sort_keys=True).encode()).hexdigest()
    report = dict(mode=mode, account_rows=len(rows), group_rows=len(groups),
                  native_before=len(all_accounts), blockers=blockers, fingerprint=fingerprint,
                  account_sha256=account_hash, group_sha256=group_hash)
    print("COA_PLAN_BEGIN")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("COA_PLAN_END")
    if mode == "APPLY":
        require(not blockers, "Unresolved blockers; no writes")
        require(os.environ.get("LV_COA_APPROVED_FINGERPRINT") == fingerprint, "Dry-run fingerprint mismatch")
        require(os.environ.get("LV_COA_ISOLATED_TEST") == "VERIFIED", "Isolated test DB confirmation required")
        require(os.environ.get("LV_COA_BACKUP_RESTORE") == "VERIFIED", "Independent backup/restore required")
        require(os.environ.get("LV_COA_APPLY_CONFIRM") == "APPLY_APPROVED_COA", "Explicit apply confirmation required")
        # Operator must stop concurrent writers and isolate integrations before APPLY.
        for g in group_plan:
            if g["action"] == "CREATE":
                Group.create(dict(name=g["name"], code_prefix_start=g["code"],
                                  code_prefix_end=g["code"], company_id=company_id))
        for p in account_plan:
            vals = dict(code=p["code"], name=p["name"])
            if p["action"] == "REUSE_ID_PROPOSED":
                Account.browse(int(p["native_id"])).write(vals)
            else:
                Account.create(dict(vals, account_type=p["account_type"],
                                    reconcile=p["reconcile"], company_ids=[(6, 0, [company_id])]))
        env.flush_all()
        after = Account.search([])
        require(len(after) == len(all_accounts) + sum(p["action"] == "CREATE_PROPOSED" for p in account_plan),
                "Post-write count mismatch")
        require(set(all_accounts.ids).issubset(after.ids), "Native record lost")
        after_by_code = {a.code:a for a in after}
        for p in account_plan:
            a = after_by_code.get(p["code"])
            require(a and a.name == p["name"] and a.account_type == p["account_type"]
                    and a.reconcile == p["reconcile"], "Post-write field mismatch")
            if p["action"] == "REUSE_ID_PROPOSED":
                require(a.id == int(p["native_id"]), "Post-write ID mismatch")
        env.cr.commit()
        print("APPLY_COMMITTED")
    else:
        print("DRY_RUN_ONLY: no database writes")
finally:
    env.cr.rollback()

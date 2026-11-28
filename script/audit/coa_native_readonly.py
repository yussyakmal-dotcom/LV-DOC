"""Read-only COA audit. Run through Odoo shell on the target database.
No writes, exports to stdout as JSON. Keep output private.
"""
import json
from collections import defaultdict
env.cr.rollback()
env.cr.execute("SET TRANSACTION READ ONLY")
try:
    env.cr.execute("SHOW transaction_read_only")
    assert env.cr.fetchone()[0] == "on"
    Account = env["account.account"].sudo().with_context(active_test=False)
    accounts = Account.search([])
    refs = defaultdict(list)
    errors = []
    # Discover stored direct relational references on relevant configuration models.
    for model in ("res.company", "account.journal", "account.tax", "account.tax.repartition.line", "product.category", "product.template", "res.partner", "account.fiscal.position.account", "account.payment.method.line", "pos.config"):
        if model not in env.registry.models:
            continue
        M = env[model].sudo().with_context(active_test=False)
        for name, field in M._fields.items():
            if field.type != "many2one" or field.comodel_name != "account.account":
                continue
            if not field.store and not getattr(field, "company_dependent", False):
                continue
            for company in env["res.company"].sudo().search([]):
                try:
                    with env.cr.savepoint(flush=False):
                        C = M.with_company(company)
                        domain = []
                        if "company_id" in C._fields and C._fields["company_id"].store:
                            domain = ["|", ("company_id", "=", False), ("company_id", "=", company.id)]
                        records = C.search(domain)
                        counts = defaultdict(int)
                        for rec in records:
                            acc = rec[name]
                            if acc:
                                counts[acc.id] += 1
                        for aid, count in counts.items():
                            refs[aid].append({"model":model,"field":name,"company_id":company.id,"records":count})
                except Exception as exc:
                    errors.append({"model":model,"field":name,"company_id":company.id,"error":str(exc)[:300]})
    env.cr.execute("SELECT account_id, count(*), count(DISTINCT move_id) FROM account_move_line WHERE account_id IS NOT NULL GROUP BY account_id")
    usage = {aid:(lines,moves) for aid,lines,moves in env.cr.fetchall()}
    ids = defaultdict(list)
    for row in env["ir.model.data"].sudo().search_read([("model","=","account.account"),("res_id","in",accounts.ids)],["module","name","res_id"]):
        ids[row["res_id"]].append(row["module"]+"."+row["name"])
    output = []
    for a in accounts:
        row = {"id":a.id,"code":a.code,"name":a.name,"account_type":a.account_type,"reconcile":a.reconcile,"currency":a.currency_id.name or None,
               "external_ids":ids[a.id],"journal_items":usage.get(a.id,(0,0))[0],"journal_entries":usage.get(a.id,(0,0))[1],"configuration_refs":refs[a.id]}
        for f in ("active","deprecated","company_ids","company_id"):
            if f in a._fields:
                value=a[f]
                row[f]=value.ids if a._fields[f].type in ("many2one","many2many") else value
        output.append(row)
    print("COA_AUDIT_BEGIN")
    print(json.dumps({"read_only":True,"account_count":len(output),"accounts":output,"reference_scan_errors":errors},ensure_ascii=False,indent=2))
    print("COA_AUDIT_END")
finally:
    env.cr.rollback()
    print("READ_ONLY: transaction rolled back")

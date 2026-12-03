"""READ ONLY: inspect existing journals, payment-related accounts and native POS payment fields."""
def show(rec,names):
    parts=[]
    for name in names:
        if name not in rec._fields:
            continue
        value=rec[name]
        if rec._fields[name].type in ("many2one","one2many","many2many"):
            value=[(x.id,x.display_name) for x in value]
        parts.append(name+"="+str(value))
    print(rec.id,"|"," | ".join(parts))
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    if env.cr.dbname!="lv-odoo-db":
        raise RuntimeError("Wrong database")
    company=env["res.company"].sudo().search([])
    if len(company)!=1 or company.name!="LA VISIONE":
        raise RuntimeError("Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    A=model("account.account")
    J=model("account.journal")
    P=model("pos.payment.method")
    print("PAYMENT ACCOUNTS")
    codes=["110100","110101","110102","110103","110104","110105","110106","110107","110108","11110001","11120004","11120001","11120002","11120003","11210011","19999991","99900001","99900002"]
    for code in codes:
        accounts=A.search([("code","=",code)])
        if "company_ids" in A._fields:
            accounts=accounts.filtered(lambda a:company in a.company_ids)
        elif "company_id" in A._fields:
            accounts=accounts.filtered(lambda a:a.company_id==company)
        if not accounts:
            print("MISSING ACCOUNT:",code)
        for a in accounts:
            show(a,["code","name","account_type","reconcile","active","deprecated","allow_posting","company_ids"])
    print("JOURNALS")
    journals=J.search([("company_id","=",company.id)],order="id")
    for j in journals:
        show(j,["name","code","type","active","default_account_id","suspense_account_id","profit_account_id","loss_account_id","currency_id","inbound_payment_method_line_ids","outbound_payment_method_line_ids"])
        for field in ("inbound_payment_method_line_ids","outbound_payment_method_line_ids"):
            if field in j._fields:
                for line in j[field]:
                    print("PAYMENT LINE:",field)
                    show(line,["name","payment_method_id","payment_account_id"])
    print("POS PAYMENT METHOD FIELDS")
    for name in ("name","company_id","journal_id","receivable_account_id","outstanding_account_id","is_cash_count","split_transactions","config_ids","type"):
        if name in P._fields:
            f=P._fields[name]
            print(name,f.type,"required=",f.required,"readonly=",f.readonly,"comodel=",getattr(f,"comodel_name",None))
    print("EXISTING POS PAYMENT METHODS")
    for p in P.search([("company_id","=",company.id)]):
        show(p,["name","active","journal_id","receivable_account_id","outstanding_account_id","is_cash_count","split_transactions","config_ids"])
    print("PAYMENT JOURNAL AUDIT: COMPLETED")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

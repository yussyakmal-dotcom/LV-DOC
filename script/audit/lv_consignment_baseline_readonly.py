"""READ ONLY: inspect consignment category, existing products and native stock ownership fields."""
def show(rec,names):
    parts=[]
    for n in names:
        if n not in rec._fields:
            continue
        v=rec[n]
        if rec._fields[n].type in ("many2one","one2many","many2many"):
            v=[(x.id,x.display_name) for x in v]
        parts.append(n+"="+str(v))
    print(rec.id,"|"," | ".join(parts))
try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    company=env["res.company"].sudo().search([])
    assert env.cr.dbname=="lv-odoo-db" and len(company)==1 and company.name=="LA VISIONE"
    def model(n):
        return env[n].sudo().with_company(company).with_context(active_test=False)
    cat=env.ref("lv_inventory.category_22").sudo().with_company(company)
    print("CONSIGNMENT CATEGORY")
    show(cat,["complete_name","property_cost_method","property_valuation","property_stock_valuation_account_id","property_account_income_categ_id","property_account_expense_categ_id"])
    products=model("product.product").search([("categ_id","child_of",cat.id)])
    print("CONSIGNMENT PRODUCT COUNT:",len(products))
    for p in products:
        show(p,["default_code","name","active","categ_id","uom_id","is_storable","tracking","sale_ok","purchase_ok","available_in_pos","list_price","standard_price","cost_method","valuation","taxes_id","seller_ids"])
        for supplier in p.seller_ids:
            show(supplier,["partner_id","product_id","product_tmpl_id","price","currency_id","min_qty","date_start","date_end","product_uom_id","uom_id"])
    print("OWNERSHIP SETTINGS")
    for name in ("stock.picking","stock.move","stock.move.line","stock.quant","res.config.settings","pos.order","pos.order.line"):
        m=model(name)
        print("MODEL:",name)
        for n,f in sorted(m._fields.items()):
            if "owner" in n or "consign" in n or "restrict_partner" in n:
                print(n,f.type,getattr(f,"comodel_name",None),"readonly=",f.readonly)
    group=env.ref("stock.group_tracking_owner",raise_if_not_found=False)
    if group:
        print("OWNER GROUP:",group.id,group.display_name)
    print("EXISTING THIRD PARTY QUANTS:",model("stock.quant").search_count([("owner_id","!=",False),("quantity","!=",0)]))
    print("CONSIGNMENT ACCOUNTS")
    for code in ("400005","210228"):
        for a in model("account.account").search([("code","=",code)]):
            show(a,["code","name","account_type","reconcile","allow_posting","active","company_ids"])
    print("CONSIGNMENT BASELINE: COMPLETE")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

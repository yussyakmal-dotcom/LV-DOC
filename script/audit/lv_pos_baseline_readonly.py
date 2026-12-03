"""READ ONLY: POS configuration and product readiness baseline. No writes."""
from collections import Counter

def show(rec, names):
    result=[]
    for name in names:
        if name not in rec._fields:
            continue
        f=rec._fields[name]
        val=rec[name]
        if f.type in ("many2one","one2many","many2many"):
            val=[(x.id,x.display_name) for x in val]
        result.append(name+"="+str(val))
    print(rec.id,"|"," | ".join(result))

try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    if env.cr.dbname!="lv-odoo-db":
        raise RuntimeError("Wrong database")
    company=env["res.company"].sudo().search([])
    if len(company)!=1 or company.name!="LA VISIONE":
        raise RuntimeError("Wrong company")
    def model(n):
        return env[n].sudo().with_company(company).with_context(active_test=False)
    print("POS MODULES")
    for m in model("ir.module.module").search([("name","in",["point_of_sale","pos_restaurant","pos_mrp","pos_sale","pos_online_payment","pos_self_order","pos_hr","pos_preparation_display","mrp","stock_account","account"])]):
        show(m,["name","state","installed_version"])
    C=model("pos.config")
    print("POS CONFIG FIELDS:",", ".join(sorted(C._fields)))
    configs=C.search([("company_id","=",company.id)],order="id")
    print("POS CONFIG COUNT:",len(configs))
    for c in configs:
        show(c,["name","active","company_id","warehouse_id","picking_type_id","journal_id","invoice_journal_id","payment_method_ids","current_session_id","cash_control","is_restaurant","module_pos_restaurant","floor_ids","iface_splitbill","iface_printbill","is_order_printer","printer_ids","preparation_display_ids","limit_categories","iface_available_categ_ids","available_categ_ids","pricelist_id","available_pricelist_ids","use_pricelist","tax_regime","fiscal_position_ids","default_fiscal_position_id","ship_later","update_stock_quantities","pos_stock_location_id","restrict_price_control"])
        if "picking_type_id" in c._fields and c.picking_type_id:
            print("POS STOCK OPERATION")
            show(c.picking_type_id,["name","active","code","warehouse_id","default_location_src_id","default_location_dest_id","sequence_code"])
    print("POS COMPANY SETTINGS")
    show(company,["name","point_of_sale_update_stock_quantities","anglo_saxon_accounting","currency_id","account_default_pos_receivable_account_id"])
    print("POS PAYMENT METHODS")
    pay=model("pos.payment.method")
    for p in pay.search([("company_id","=",company.id)]):
        show(p,["name","active","journal_id","receivable_account_id","outstanding_account_id","is_cash_count","split_transactions","use_payment_terminal","config_ids"])
    print("POS SESSIONS")
    sessions=model("pos.session").search([("config_id","in",configs.ids)])
    print("SESSION STATES:",dict(Counter(sessions.mapped("state"))))
    for session in sessions.filtered(lambda s:s.state!="closed"):
        show(session,["name","state","config_id","start_at","stop_at"])
    print("POS ORDERS:",model("pos.order").search_count([("company_id","=",company.id)]))
    for n in ("restaurant.floor","restaurant.table","pos.printer","pos.category"):
        if n not in env.registry.models:
            print("MODEL ABSENT:",n)
            continue
        print("MODEL:",n)
        mm=model(n)
        domain=[("company_id","in",[False,company.id])] if "company_id" in mm._fields else []
        for r in mm.search(domain,order="id"):
            show(r,["name","active","pos_config_ids","floor_id","seats","parent_id","category_ids","printer_type"])
    print("PRODUCT AND BOM READINESS")
    P=model("product.product")
    products=P.search([("active","=",True),("company_id","in",[False,company.id])])
    dist=Counter()
    for p in products:
        dist[(bool(p.default_code),bool(p.available_in_pos),bool(p.sale_ok),bool(p.is_storable))]+=1
    for key,num in sorted(dist.items()):
        print("COUNT:",num,"| CODED/POS/SALE/STORABLE:",key)
    B=model("mrp.bom")
    boms=B.search([("active","=",True),("company_id","=",company.id)])
    d=Counter()
    for b in boms:
        p=b.product_id or b.product_tmpl_id.product_variant_id
        if not p:
            print("BOM WITHOUT SINGLE VARIANT:",b.id)
            continue
        d[(b.type,bool(p.active),bool(p.available_in_pos),bool(p.sale_ok),bool(p.is_storable))]+=1
    for key,num in sorted(d.items()):
        print("BOM COUNT:",num,"| TYPE/ACTIVE/POS/SALE/STORABLE:",key)
    print("POS CATEGORY DISTRIBUTION")
    catdist=Counter()
    for p in products.filtered("available_in_pos"):
        cats=p.pos_categ_ids if "pos_categ_ids" in p._fields else p.pos_categ_id if "pos_categ_id" in p._fields else []
        catdist[tuple(sorted(c.display_name for c in cats))]+=1
    for k,v in sorted(catdist.items()):
        print("POS PRODUCTS:",v,"| CATEGORIES:",k)
    print("POS BASELINE AUDIT: COMPLETED")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

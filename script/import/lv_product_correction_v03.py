"""LV V03 approved corrections: 31 product targets, 13 bundle categories."""
import os,csv,hashlib
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
try:
    mode=os.environ.get("LV_UOM_MODE","audit")
    need(mode in ("audit","apply"),"Invalid mode")
    path=os.environ["LV_UOM_CSV"]
    with open(path,"rb") as f: digest=hashlib.sha256(f.read()).hexdigest()
    print("SHA256:",digest)
    need(digest=="8a6802740c62cd7867a316024983f6988613948ed80dbdcf5fe2294b6e756dbf","Wrong V03 CSV")
    if mode=="audit":
        env.cr.rollback()
        env.cr.execute("SET TRANSACTION READ ONLY")
    else: need(os.environ.get("LV_UOM_SHA256")==digest,"Audit SHA required")
    need(env.cr.dbname=="lv-odoo-db","Wrong database")
    company=env["res.company"].sudo().search([])
    need(len(company)==1 and company.name=="LA VISIONE","Wrong company")
    def model(n):return env[n].sudo().with_company(company).with_context(active_test=False)
    with open(path,encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    need(len(rows)==31 and len({r["sku"] for r in rows})==31 and sum(bool(r["target_category"]) for r in rows)==13,"Unexpected scope")
    P,U,C=map(model,["product.product","uom.uom","product.category"])
    norm=lambda x:" ".join(x.split()).casefold()
    cat=C.search([]).filtered(lambda c:norm(c.complete_name)==norm("All / Produk Jadi / Paket - Bundling"))
    need(len(cat)==1,"Missing or ambiguous bundle category")
    plans=[]; blocked=[]
    for r in rows:
        sku=r["sku"]; reasons=[]
        p=P.search([("default_code","=",sku)])
        u=U.search([("name","=",r["target_uom"]),("active","=",True)])
        if len(p)!=1 or len(u)!=1:
            blocked.append((sku,"missing/ambiguous product or UoM"));continue
        t=p.product_tmpl_id
        if p.name!=r["name"] or not p.active or not t.active or (p.company_id and p.company_id!=company):
            reasons.append("identity mismatch")
        if P.search_count([("product_tmpl_id","=",t.id)])!=1:reasons.append("multiple variants")
        if p.uom_id.name not in (r["expected_uom"],r["target_uom"]):reasons.append("baseline mismatch")
        target_cat=cat if r["target_category"] else t.categ_id
        vals={}
        if p.uom_id!=u:vals["uom_id"]=u.id
        if t.categ_id!=target_cat:vals["categ_id"]=target_cat.id
        if vals:
            for n,field,value in [
                ("stock.move","product_id",p.id),("stock.move.line","product_id",p.id),
                ("stock.quant","product_id",p.id),("purchase.order.line","product_id",p.id),
                ("sale.order.line","product_id",p.id),("pos.order.line","product_id",p.id),
                ("account.move.line","product_id",p.id),("mrp.production","product_id",p.id),
                ("mrp.bom","product_tmpl_id",t.id),("mrp.bom.line","product_id",p.id),
                ("mrp.bom.byproduct","product_id",p.id),("stock.warehouse.orderpoint","product_id",p.id),
                ("product.supplierinfo","product_tmpl_id",t.id),("product.pricelist.item","product_tmpl_id",t.id),
                ("product.pricelist.item","product_id",p.id)]:
                if n in env.registry.models and model(n).search_count([(field,"=",value)]):reasons.append(n+"."+field)
            if "uom_id" in vals and t.uom_ids:reasons.append("alternative UoM review required")
            if p.standard_price!=0 or ("uom_id" in vals and t.list_price not in (0,1)):reasons.append("unit price review required")
        if r["target_category"] and p.type!="consu":reasons.append("bundle must be goods")
        preserved={k:t[k] for k in ("sale_ok","purchase_ok","is_storable","available_in_pos","taxes_id","supplier_taxes_id","uom_ids") if k in t._fields}
        if reasons:blocked.append((sku,", ".join(reasons)))
        else:
            plans.append((p,t,u,target_cat,vals,p.standard_price,t.list_price,preserved))
            print("READY:",sku,"| UOM:",p.uom_id.name,"->",u.name,"| CATEGORY:",t.categ_id.complete_name,"->",target_cat.complete_name)
    for sku,msg in blocked:print("BLOCKED:",sku,msg)
    print("SUMMARY: TARGET",len(rows),"READY",len(plans),"BLOCKED",len(blocked),"UOM CHANGES",sum("uom_id" in x[4] for x in plans),"CATEGORY CHANGES",sum("categ_id" in x[4] for x in plans))
    if mode=="audit":
        print("AUDIT:", "PASS" if not blocked else "REVIEW REQUIRED")
        env.cr.rollback()
        print("READ_ONLY: ROLLBACK")
    else:
        need(not blocked and len(plans)==31,"Blocked rows exist")
        for p,t,u,c,vals,cost,price,keep in plans:
            if vals:t.write(vals)
        env.flush_all()
        env.invalidate_all()
        for p,t,u,c,vals,cost,price,keep in plans:
            need(p.uom_id==u and t.categ_id==c and p.standard_price==cost and t.list_price==price and all(t[k]==v for k,v in keep.items()),"Verification failed: "+p.default_code)
        print("VERIFIED:",len(plans),"UPDATED:",sum(bool(x[4]) for x in plans))
        env.cr.commit()
        print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ERROR: ROLLBACK SUCCESS")
    raise

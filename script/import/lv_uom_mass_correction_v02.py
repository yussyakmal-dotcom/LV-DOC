"""Approved LV UoM correction, audit or apply, atomic, no price changes."""
import os,csv,hashlib
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
try:
    mode=os.environ.get("LV_UOM_MODE","audit")
    need(mode in ("audit","apply"),"Invalid mode")
    path=os.environ["LV_UOM_CSV"]
    with open(path,"rb") as f: digest=hashlib.sha256(f.read()).hexdigest()
    print("SHA256:",digest)
    if mode=="audit":
        env.cr.rollback()
        env.cr.execute("SET TRANSACTION READ ONLY")
    else:
        need(os.environ.get("LV_UOM_SHA256")==digest,"Review audit SHA first")
    need(env.cr.dbname=="lv-odoo-db","Wrong database")
    company=env["res.company"].sudo().search([])
    need(len(company)==1 and company.name=="LA VISIONE","Wrong company")
    def model(n): return env[n].sudo().with_company(company).with_context(active_test=False)
    with open(path,encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
    selected=[r for r in rows if r["status"]=="CANDIDATE_PENDING_HISTORY"]
    need(len(rows)==435 and len(selected)==402 and len({r["sku"] for r in rows})==435,"Unexpected scope")
    P=model("product.product")
    U=model("uom.uom")
    plans=[]; blocked=[]; deferred_alt=[]
    for r in selected:
        sku=r["sku"]; reasons=[]
        p=P.search([("default_code","=",sku)])
        u=U.search([("name","=",r["proposed_uom"]),("active","=",True)])
        if len(p)!=1 or len(u)!=1:
            blocked.append((sku,"ambiguous or missing product/UoM")); continue
        t=p.product_tmpl_id
        if not p.active or not t.active or p.name!=r["name"] or (p.company_id and p.company_id!=company):
            reasons.append("identity/company mismatch")
        if P.search_count([("product_tmpl_id","=",t.id)])!=1: reasons.append("multiple variants")
        if not (r["source_uom"]==r["bom_uoms"]==r["proposed_uom"]): reasons.append("source mismatch")
        if p.uom_id.name not in (r["db_uom"],r["proposed_uom"]): reasons.append("baseline changed")
        if p.uom_id!=u:
            for n,field,value in [
                ("stock.move","product_id",p.id),("stock.move.line","product_id",p.id),
                ("stock.quant","product_id",p.id),("purchase.order.line","product_id",p.id),
                ("sale.order.line","product_id",p.id),("pos.order.line","product_id",p.id),
                ("account.move.line","product_id",p.id),("mrp.production","product_id",p.id),
                ("mrp.bom","product_tmpl_id",t.id),("mrp.bom.line","product_id",p.id),
                ("mrp.bom.byproduct","product_id",p.id),("stock.warehouse.orderpoint","product_id",p.id),
                ("product.supplierinfo","product_tmpl_id",t.id),
                ("product.pricelist.item","product_tmpl_id",t.id),("product.pricelist.item","product_id",p.id)]:
                if n in env.registry.models and model(n).search_count([(field,"=",value)]):
                    reasons.append(n+"."+field)
            if t.uom_ids:
                print("ALT REVIEW:",sku,"| OLD:",p.uom_id.name,"| TARGET:",u.name,"| ALT:",[(a.id,a.name) for a in t.uom_ids])
                if not reasons:
                    deferred_alt.append(sku)
                    continue
                reasons.append("alternative UoM exists")
            if p.standard_price!=0 or t.list_price not in (0,1): reasons.append("price review")
        if reasons: blocked.append((sku,", ".join(reasons)))
        else: plans.append((p,t,u,p.standard_price,t.list_price))
    for sku,msg in blocked: print("BLOCKED:",sku,msg)
    print("SUMMARY: TARGET",len(selected),"READY",len(plans),"BLOCKED",len(blocked),"ALT DEFERRED",len(deferred_alt),"OTHER DEFERRED",len(rows)-len(selected))
    need(len(plans)==352 and len(deferred_alt)==50 and not blocked,"Unexpected audit scope; review before apply")
    if mode=="audit":
        print("AUDIT:", "PASS" if not blocked else "REVIEW REQUIRED")
        env.cr.rollback()
        print("READ_ONLY: ROLLBACK")
    else:
        need(not blocked,"Blocked rows exist; no changes applied")
        changed=0
        for p,t,u,cost,price in plans:
            if p.uom_id!=u:
                t.write({"uom_id":u.id})
                changed+=1
        env.flush_all()
        env.invalidate_all()
        for p,t,u,cost,price in plans:
            need(p.uom_id==u and p.standard_price==cost and t.list_price==price,"Verification failed: "+p.default_code)
        print("VERIFIED:",len(plans),"UPDATED:",changed,"ALT DEFERRED:",len(deferred_alt))
        env.cr.commit()
        print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ERROR: ROLLBACK SUCCESS")
    raise

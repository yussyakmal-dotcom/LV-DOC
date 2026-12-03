"""TEST ONLY: manufacturing material costing using valued temporary inventory adjustments in an empty development DB.
Always rollback. No opening stock, costing policy or master-data changes are committed.
"""
import os, math, inspect
from collections import defaultdict

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def tracking(product):
    # Odoo 20 may return False for products without tracking.
    return product.tracking or "none"

def close(a,b):
    return math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-8)

try:
    need(env.cr.dbname=="lv-odoo-db","Wrong database")
    company=env["res.company"].sudo().search([])
    need(len(company)==1 and company.name=="LA VISIONE","Wrong company")
    def model(n):
        return env[n].sudo().with_company(company)
    P,B,M,W,Q,L=map(model,("product.product","mrp.bom","mrp.production","stock.warehouse","stock.quant","stock.location"))
    sku=os.environ["LV_TEST_COST_SKU"]
    p=P.search([("default_code","=",sku)])
    need(len(p)==1 and p.is_storable,"Invalid finished product")
    print("TRACKING:",p.default_code,p.tracking)
    need(tracking(p) in ("none","lot"),"Unsupported finished product tracking: "+str(p.tracking))
    b=B.search([("product_tmpl_id","=",p.product_tmpl_id.id),("type","=","normal"),("company_id","=",company.id)])
    need(len(b)==1 and b.product_id==p and b.uom_id==p.uom_id and b.product_qty>0,"Invalid BoM")
    need(not b.operation_ids and not b.byproduct_ids,"Test requires simple recipe")
    expected=defaultdict(float)
    for line in b.bom_line_ids:
        c=line.product_id
        print("TRACKING:",c.default_code,c.tracking)
        need(c.is_storable and tracking(c) in ("none","lot") and line.uom_id==c.uom_id and line.product_qty>0,"Invalid component: "+c.default_code)
        expected[c.id]+=line.product_qty
    need(bool(expected) and p.id not in expected,"Invalid recipe components")
    need(len(expected)==int(os.environ["LV_TEST_COMPONENT_COUNT"]),"Unexpected component count")
    need(b.uom_id.name==os.environ["LV_TEST_OUTPUT_UOM"],"Unexpected output UoM")
    need(close(b.product_qty,float(os.environ["LV_TEST_OUTPUT_QTY"])),"Unexpected output quantity")
    ids=list(expected)+[p.id]
    need(not Q.search_count([("product_id","in",ids),("location_id.usage","=","internal"),"|",("quantity","!=",0),("reserved_quantity","!=",0)]),"Existing physical stock or reservation; stop")
    need(not model("stock.move").search_count([("product_id","in",ids),("state","=","done")]),"Existing completed stock history; stop")
    for product in P.browse(ids):
        need(tracking(product)=="none","Cost test requires untracked products")
        print("ACCOUNTING:",product.default_code,"|",product.cost_method,"|",product.valuation,"|",product.standard_price)
        need(product.cost_method=="average" and product.valuation=="real_time","Unexpected accounting configuration")
    need(not M.search_count([("product_id","in",ids),("state","not in",["done","cancel"])]),"Open MO exists; stop")
    w=W.search([("code","=",os.environ.get("LV_TEST_WAREHOUSE","DLA")),("company_id","=",company.id)])
    need(len(w)==1 and w.manufacture_steps=="mrp_one_step","Invalid warehouse")
    root=w.lot_stock_id
    pt=w.manu_type_id
    need(pt.active and pt.default_location_src_id==root and pt.default_location_dest_id==root,"Operation baseline mismatch")
    need(root.active and root.usage=="internal","Invalid stock location")
    print("WAREHOUSE:",w.code,"|",root.complete_name)
    need("quantity" in model("stock.move.line")._fields and "picked" in model("stock.move")._fields and "qty_producing" in M._fields,"Unsupported consumption fields")
    print("QUANT API:",inspect.signature(Q._update_available_quantity))
    print("MO COMPLETE API:",inspect.signature(M.button_mark_done))
    def internal_quantities():
        result=defaultdict(float)
        for q in Q.search([("product_id","in",ids),("location_id.usage","=","internal")]):
            result[(q.product_id.id,q.location_id.id)]+=q.quantity
        return result
    baseline=internal_quantities()
    source={}
    lots={}
    A=model("account.move")
    S=model("stock.move")
    def journal_ids():
        return set(A.search([("company_id","=",company.id)]).ids)
    def report_journals(label,before):
        records=A.browse(sorted(journal_ids()-before))
        print("JOURNAL COUNT:",label,len(records))
        for journal in records:
            print("JOURNAL:",label,journal.name,journal.state,journal.ref)
            for line in journal.line_ids:
                print("GL:",line.account_id.code,"|",line.debit,"|",line.credit)
            need(company.currency_id.is_zero(sum(journal.line_ids.mapped("balance"))),"Unbalanced journal")
    def report_moves(label,records):
        for move in records:
            vals={n:move[n] for n in ("value","price_unit","is_in","is_out","is_valued") if n in move._fields and move._fields[n].type in ("float","monetary","boolean")}
            print("VALUATION:",label,move.product_id.default_code,move.state,vals)
        if "stock.valuation.layer" in env.registry.models:
            V=model("stock.valuation.layer")
            if "stock_move_id" in V._fields:
                for v in V.search([("stock_move_id","in",records.ids)]):
                    print("SVL:",label,v.product_id.default_code,v.quantity,v.value)
    import json
    rates=json.loads(os.environ["LV_TEST_UNIT_COSTS"])
    need(set(rates)=={P.browse(cid).default_code for cid in expected},"Cost map must match actual components")
    j0=journal_ids()
    m0=set(S.search([("product_id","in",ids)]).ids)
    total=0.0
    for cid,qty in expected.items():
        c=P.browse(cid)
        rate=float(rates[c.default_code])
        need(math.isfinite(rate) and rate>0,"Invalid test cost")
        c.standard_price=rate
        need(close(c.standard_price,rate),"Temporary cost write mismatch")
        quant=Q.search([("product_id","=",cid),("location_id","=",root.id),("lot_id","=",False),("package_id","=",False),("owner_id","=",False)])
        need(len(quant)<=1,"Ambiguous quant")
        if not quant:
            quant=Q.with_context(inventory_mode=True).create({"product_id":cid,"location_id":root.id,"inventory_quantity":qty})
        else:
            quant.with_context(inventory_mode=True).write({"inventory_quantity":qty})
        quant.with_context(inventory_mode=True).action_apply_inventory()
        source[cid]=root
        lots[cid]=model("stock.lot").browse()
        total+=qty*rate
        print("TEST MATERIAL COST:",c.default_code,qty,rate,qty*rate)
    env.flush_all()
    for cid in expected:
        c=P.browse(cid)
        need(close(c.standard_price,float(rates[c.default_code])),"Input AVCO differs after inventory adjustment")
    report_moves("SEED",S.browse(sorted(set(S.search([("product_id","in",ids)]).ids)-m0)))
    report_journals("SEED",j0)
    j1=journal_ids()
    print("EXPECTED TOTAL:",total,"| UNIT:",total/b.product_qty)
    env.flush_all()
    seeded=internal_quantities()
    for cid,qty in expected.items():
        need(close(seeded[(cid,source[cid].id)]-baseline[(cid,source[cid].id)],qty),"Seed mismatch")
    before=set(M.search([]).ids)
    mo=M.create({"product_id":p.id,"bom_id":b.id,"product_qty":b.product_qty,"uom_id":b.uom_id.id,"picking_type_id":pt.id,"company_id":company.id,"location_src_id":root.id,"location_dest_id":root.id})
    mo.action_confirm()
    mo.action_assign()
    reserved=defaultdict(float)
    for move in mo.move_raw_ids.filtered(lambda m:m.state!="cancel"):
        need(move.state=="assigned" and move.uom_id==move.product_id.uom_id,"Raw move not fully reserved")
        for line in move.move_line_ids:
            need(line.location_id==source[move.product_id.id],"Reserved from unexpected location")
            need(line.lot_id==lots[move.product_id.id],"Reserved lot mismatch")
            reserved[move.product_id.id]+=line.quantity
            print("RESERVED:",move.product_id.default_code,"|",line.quantity,"|",line.location_id.complete_name)
    need(set(reserved)==set(expected) and all(close(reserved[k],v) for k,v in expected.items()),"Reservation quantity mismatch")
    print("STOCK RESERVATION: PASS")
    mo.qty_producing=b.product_qty
    for move in mo.move_raw_ids.filtered(lambda m:m.state!="cancel"):
        need(close(sum(move.move_line_ids.mapped("quantity")),move.product_uom_qty),"Consumption differs from demand")
        move.picked=True
    result=mo.button_mark_done()
    env.flush_all()
    need(mo.state=="done","Completion did not finish; result: "+str(result))
    actual=internal_quantities()
    for cid,qty in expected.items():
        need(close(seeded[(cid,source[cid].id)]-actual[(cid,source[cid].id)],qty),"Consumption mismatch")
        print("CONSUMED:",P.browse(cid).default_code,"|",qty,"|",source[cid].complete_name)
    need(close(actual[(p.id,root.id)]-seeded[(p.id,root.id)],b.product_qty),"Output stock mismatch")
    for key in set(baseline)|set(actual):
        want=baseline[key]+(b.product_qty if key==(p.id,root.id) else 0)
        need(close(actual[key],want),"Unexpected internal stock delta: "+str(key))
    need(all(m.state=="done" for m in mo.move_raw_ids if m.state!="cancel"),"Raw move incomplete")
    need(set(M.search([]).ids)-before=={mo.id},"Unexpected additional MO")
    print("PRODUCED:",p.default_code,"|",b.product_qty,b.uom_id.name,"|",root.complete_name)
    report_moves("MO RAW",mo.move_raw_ids)
    report_moves("MO FINISHED",mo.move_finished_ids)
    report_journals("MO",j1)
    print("ACTUAL OUTPUT AVCO:",p.standard_price)
    need(abs(p.standard_price-total/b.product_qty)<=max(0.01,company.currency_id.rounding/b.product_qty),"Output AVCO mismatch")
    print("MATERIAL COST RECONCILIATION: PASS")
    print("STOCK DELTA / NO DOUBLE DEDUCTION: PASS")
    print("MO COMPLETION: PASS")
finally:
    env.cr.rollback()
    print("TEST: ROLLBACK SUCCESS")

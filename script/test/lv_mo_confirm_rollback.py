"""TEST ONLY: confirm an existing WIP recipe MO per warehouse; always rollback.
No opening stock, no done moves, no valuation posting, no permanent records.
"""
import os, math
from collections import defaultdict

def need(ok,msg):
    if not ok:
        raise RuntimeError(msg)

try:
    need(env.cr.dbname=="lv-odoo-db","Wrong database")
    company=env["res.company"].sudo().search([])
    need(len(company)==1 and company.name=="LA VISIONE","Wrong company")
    def model(n):
        return env[n].sudo().with_company(company)
    P,B,M,W=map(model,("product.product","mrp.bom","mrp.production","stock.warehouse"))
    def unit_field(record, candidates):
        fields = [n for n in candidates if n in record._fields
                  and record._fields[n].type == "many2one"
                  and record._fields[n].comodel_name == "uom.uom"]
        need(bool(fields), "No UoM field on " + record._name)
        print("UOM FIELD:", record._name, fields[0])
        return fields[0]
    mo_unit = unit_field(M, ("uom_id", "product_uom_id"))
    move_unit = unit_field(model("stock.move"), ("uom_id", "product_uom", "product_uom_id"))
    sku=os.environ["LV_TEST_WIP_SKU"]
    p=P.search([("default_code","=",sku)])
    need(len(p)==1 and p.is_storable,"Invalid WIP product")
    b=B.search([("product_tmpl_id","=",p.product_tmpl_id.id),("type","=","normal"),("company_id","=",company.id)])
    need(len(b)==1 and b.product_id==p,"Invalid WIP BoM")
    need(b.product_qty>0 and b.uom_id==p.uom_id,"Invalid output")
    expected=defaultdict(float)
    for line in b.bom_line_ids:
        need(line.uom_id==line.product_id.uom_id,"Component unit differs from stock unit")
        expected[line.product_id.id]+=line.product_qty
    before=set(M.search([]).ids)
    created=[]
    for code in os.environ.get("LV_TEST_WAREHOUSES","DLA RSAM").split():
        w=W.search([("code","=",code),("company_id","=",company.id)])
        need(len(w)==1 and w.manufacture_steps=="mrp_one_step","Invalid warehouse")
        pt=w.manu_type_id
        need(pt.active and pt.default_location_src_id==w.lot_stock_id and pt.default_location_dest_id==w.lot_stock_id,"Operation baseline mismatch")
        mo=M.create({"product_id":p.id,"bom_id":b.id,"product_qty":b.product_qty,mo_unit:b.uom_id.id,"picking_type_id":pt.id,"company_id":company.id,"location_src_id":w.lot_stock_id.id,"location_dest_id":w.lot_stock_id.id})
        mo.action_confirm()
        created.append(mo.id)
        need(mo.state in ("confirmed","progress","to_close"),"Unexpected MO state: "+mo.state)
        need(mo.location_src_id==w.lot_stock_id and mo.location_dest_id==w.lot_stock_id,"MO location mismatch")
        actual=defaultdict(float)
        for m in mo.move_raw_ids.filtered(lambda x:x.state!="cancel"):
            need(m.location_id==w.lot_stock_id and m.location_dest_id.usage=="production","Raw move location mismatch")
            need(m[move_unit]==m.product_id.uom_id,"Raw move UoM mismatch")
            actual[m.product_id.id]+=m.product_uom_qty
            print("RAW:",code,m.product_id.default_code,m.product_uom_qty,m[move_unit].name,m.state)
        need(set(actual)==set(expected) and all(math.isclose(actual[k],v,rel_tol=1e-8,abs_tol=1e-8) for k,v in expected.items()),"Raw demand mismatch")
        finished=mo.move_finished_ids.filtered(lambda x:x.state!="cancel" and x.product_id==p)
        need(len(finished)==1 and finished.location_id.usage=="production" and finished.location_dest_id==w.lot_stock_id,"Finished move mismatch")
        need(finished[move_unit]==b.uom_id and math.isclose(finished.product_uom_qty,b.product_qty,rel_tol=1e-8),"Finished quantity mismatch")
        print("MO VERIFIED:",code,"|",sku,"|",mo.state,"| RAW LINES:",len(mo.move_raw_ids),"| OUTPUT:",b.product_qty,b.uom_id.name)
    env.flush_all()
    need(set(M.search([]).ids)-before==set(created),"Unexpected extra manufacturing orders")
    print("NO CASCADING MO: PASS")
    print("MO CONFIRM TEST: PASS")
finally:
    env.cr.rollback()
    print("TEST: ROLLBACK SUCCESS")

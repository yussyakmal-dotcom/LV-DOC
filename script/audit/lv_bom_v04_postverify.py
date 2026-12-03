"""Post-commit verification of V04 BoM master. Read-only, no writes."""
import os, csv, hashlib, io, math
from collections import defaultdict, Counter

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    env.cr.rollback()
    env.cr.execute("SET TRANSACTION READ ONLY")
    need(env.cr.dbname == "lv-odoo-db", "Wrong DB")
    company = env["res.company"].sudo().search([])
    need(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    def model(name):
        return env[name].sudo().with_company(company).with_context(active_test=False)
    P, B = model("product.product"), model("mrp.bom")
    path = os.environ.get("LV_BOM_CSV", "/var/tmp/lv_import/LV_BOM_FINAL_331_v04_candidate.csv")
    with open(path, "rb") as f:
        raw = f.read()
    digest = hashlib.sha256(raw).hexdigest()
    print("SHA256:", digest)
    need(digest == os.environ.get("LV_BOM_SHA256"), "Reviewed SHA mismatch")
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
    groups = defaultdict(list)
    for r in rows:
        groups[r["parent_sku"]].append(r)
    need(len(groups)==331 and len(rows)==1868, "CSV scope mismatch")
    need(not any(r["review_status"].strip() for r in rows), "Review unresolved")
    codes = set(groups) | {r["component_sku"] for r in rows}
    need(len(codes)==613, "SKU scope mismatch")
    products = {}
    for p in P.search([("default_code", "in", sorted(codes))]):
        need(p.default_code not in products, "Duplicate SKU: " + p.default_code)
        need(p.active and p.product_tmpl_id.active and (not p.company_id or p.company_id==company), "Invalid SKU: " + p.default_code)
        products[p.default_code] = p
    need(set(products)==codes, "Missing SKU")
    counts = Counter()
    nlines = 0
    for sku, rr in groups.items():
        p = products[sku]
        r = rr[0]
        bs = B.search([("product_tmpl_id","=",p.product_tmpl_id.id)])
        need(len(bs)==1, "Missing or duplicate BoM: " + sku)
        b = bs
        need(b.active and b.company_id==company and b.product_id==p and b.code=="LV-"+sku, "BoM identity mismatch: " + sku)
        need(p.name==r["parent_name"] and p.uom_id==b.uom_id and b.uom_id.name==r["output_uom"] and b.type==r["bom_type"] and math.isclose(b.product_qty,float(r["output_qty"]),rel_tol=1e-9), "Output mismatch: " + sku)
        actual = b.bom_line_ids.sorted("sequence")
        need(len(actual)==len(rr), "Line count mismatch: " + sku)
        for i,(line,x) in enumerate(zip(actual,rr),1):
            c = products[x["component_sku"]]
            need(line.sequence==i*10 and line.product_id==c and c.name==x["component_name"] and line.uom_id==c.uom_id and line.uom_id.name==x["component_uom"] and math.isclose(line.product_qty,float(x["component_qty"]),rel_tol=1e-9), "Component mismatch: " + sku + "/" + c.default_code)
        counts[b.type]+=1
        nlines+=len(actual)
    need(counts=={"normal":71,"phantom":260} and nlines==1868, "Total mismatch")
    for sku in os.environ["LV_ARCHIVED_SKUS"].split():
        p = P.search([("default_code","=",sku)])
        need(len(p)==1 and not p.active and not p.product_tmpl_id.active and sku not in codes, "Archived SKU mismatch: " + sku)
        print("ARCHIVE VERIFIED:",sku)
    keep_code=os.environ["LV_KEEP_SKU"]
    p=products[keep_code]
    need(p.uom_id.name=="Gram" and set(p.product_tmpl_id.uom_ids.mapped("name"))=={"Kg","Pack 20 Kg"}, "Retained UoM mismatch")
    for u in p.product_tmpl_id.uom_ids:
        need(u.active and abs(u._compute_quantity(1,p.uom_id,round=False)-{"Kg":1000,"Pack 20 Kg":20000}[u.name])<1e-6,"Conversion mismatch")
    print("KEEP VERIFIED:",keep_code)
    print("VERIFIED BOM:",sum(counts.values()),"| NORMAL:",counts["normal"],"| KIT:",counts["phantom"],"| LINES:",nlines)
    print("POST-IMPORT: PASS")
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

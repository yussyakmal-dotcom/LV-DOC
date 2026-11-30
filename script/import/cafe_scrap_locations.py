"""Create outlet-specific inventory loss locations for native Odoo 20 scrap."""
def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)

try:
    require(env.cr.dbname == "lv-odoo-db", "Wrong database")
    company = env["res.company"].sudo().search([])
    require(len(company) == 1 and company.name == "LA VISIONE", "Wrong company")
    L = env["stock.location"].sudo().with_company(company).with_context(active_test=False)
    D = env["ir.model.data"].sudo()
    before_default = company.scrap_location_id.id
    for code in ("DLA", "RSAM"):
        key = "scrap_" + code.lower()
        name = code + " Scrap"
        records = L.search([("name", "=", name), ("company_id", "=", company.id)])
        require(len(records) <= 1, "Duplicate location: " + name)
        ref = D.search([("module", "=", "lv_inventory"), ("name", "=", key)])
        if ref:
            require(ref.model == L._name and records and ref.res_id == records.id, "XMLID conflict: " + key)
        rec = records or L.create({"name": name, "usage": "inventory", "company_id": company.id, "location_id": False})
        require(rec.active and rec.usage == "inventory" and not rec.location_id, "Unexpected location configuration")
        if not ref:
            D.create({"module": "lv_inventory", "name": key, "model": L._name, "res_id": rec.id, "noupdate": True})
        require(env.ref("lv_inventory." + key).id == rec.id, "XMLID verification failed")
        print("VERIFIED:", rec.id, "|", rec.complete_name, "|", rec.usage, "| lv_inventory." + key)
    env.flush_all()
    env.invalidate_all()
    require(not before_default or company.scrap_location_id.id == before_default, "Existing company scrap default changed")
    print("COMPANY DEFAULT SCRAP:", company.scrap_location_id.complete_name)
    print("NOTE: select outlet scrap destination manually")
    env.cr.commit()
    print("COMMIT: SUCCESS")
except Exception:
    env.cr.rollback()
    print("ROLLBACK: SUCCESS")
    raise

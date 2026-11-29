"""Inventory feature settings via native res.config.settings, Odoo 20.
Default AUDIT; APPLY only after all five expected group Boolean fields are verified.
Run in Odoo shell, with explicit LV_INVENTORY_DB and LV_INVENTORY_MODE.
"""
import os
env.cr.rollback()
mode = os.environ.get("LV_INVENTORY_MODE", "AUDIT")
targets = {
    "group_uom": "Units of Measure",
    "group_stock_multi_locations": "Storage Locations",
    "group_stock_adv_location": "Multi-Step Routes",
    "group_stock_production_lot": "Lots & Serial Numbers",
    "group_stock_tracking_owner": "Consignment",
}
try:
    if mode not in ("AUDIT", "APPLY"):
        raise RuntimeError("Invalid mode")
    if env.cr.dbname != os.environ.get("LV_INVENTORY_DB"):
        raise RuntimeError("Explicit target database mismatch")
    if mode == "AUDIT":
        env.cr.execute("SET TRANSACTION READ ONLY")
    S = env["res.config.settings"].sudo()
    available = {}
    missing = []
    for name, label in targets.items():
        f = S._fields.get(name)
        if not f or f.type != "boolean":
            missing.append(name)
            print("MISSING:", name, label)
        else:
            available[name] = f
            print("FIELD:", name, "LABEL:", f.string,
                  "IMPLIED_GROUP:", getattr(f, "implied_group", None))
    values = S.default_get(list(available))
    for name in available:
        print("CURRENT:", name, values.get(name))
    expiry = env["ir.module.module"].sudo().search([("name", "=", "product_expiry")], limit=1)
    print("EXPIRATION_MODULE_STATE:", expiry.state if expiry else "not found")
    if missing:
        print("RELATED AVAILABLE FIELDS:")
        for name, f in sorted(S._fields.items()):
            if f.type == "boolean" and any(k in name for k in (
                "uom", "stock", "lot", "expiry", "expiration", "consign", "route", "location"
            )):
                print(name, "|", f.string, "|", getattr(f, "implied_group", None))
        print("BLOCKED: verify missing native field names")
        if mode == "APPLY":
            raise RuntimeError("Missing required settings")
    elif mode == "AUDIT":
        print("READY_FOR_APPLY")
    else:
        if env["res.company"].sudo().search_count([]) != 1:
            raise RuntimeError("Expected single company")
        # Use native group-setting mechanism only; expiry is installed separately.
        if any(not getattr(f, "implied_group", None) for f in available.values()):
            raise RuntimeError("Non-group setting detected; inspect native implementation")
        # Native settings set_values can include unrelated defaults; instead
        # resolve group metadata and modify only intended implied relations.
        pairs = []
        for name, f in available.items():
            groups = getattr(f, "group", None) or "base.group_user"
            implied = env.ref(f.implied_group)
            for group_xmlid in groups.split(","):
                group = env.ref(group_xmlid.strip())
                if group._name != "res.groups" or implied._name != "res.groups":
                    raise RuntimeError("Invalid group metadata")
                pairs.append((group, implied))
        for group, implied in pairs:
            if implied not in group.implied_ids:
                group.write({"implied_ids": [(4, implied.id)]})
        env.flush_all()
        for group, implied in pairs:
            if implied not in group.implied_ids:
                raise RuntimeError("Group verification failed")
        values = S.default_get(list(available))
        if any(not values.get(name) for name in available):
            raise RuntimeError("Native settings verification failed")
        env.cr.commit()
        print("APPLY: COMMITTED")
        for name in available:
            print("VERIFIED:", name, values.get(name))
finally:
    env.cr.rollback()
    print("TRANSACTION CLOSED")

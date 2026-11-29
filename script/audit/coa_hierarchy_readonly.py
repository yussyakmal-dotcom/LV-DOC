"""READ ONLY: inspect actual account hierarchy implementation and existing records."""
import inspect
import json
env.cr.rollback()
env.cr.execute("SET TRANSACTION READ ONLY")
try:
    A = env["account.account"].sudo().with_context(active_test=False)
    fields = {}
    methods = set()
    for key in ("parent_id", "parent_ids", "parent_path", "code_path", "name_path",
                "root_id", "account_type", "code", "company_ids", "active", "reconcile"):
        f = A._fields.get(key)
        if not f:
            continue
        fields[key] = {k: str(getattr(f, k, None)) for k in
                       ("type", "store", "readonly", "required", "compute", "inverse",
                        "related", "comodel_name", "depends")}
        for k in ("compute", "inverse"):
            val = getattr(f, k, None)
            if isinstance(val, str):
                methods.add(val)
    print("HIERARCHY_FIELDS", json.dumps(fields, indent=2))
    print("ACCOUNT_TYPES", A._fields["account_type"]._description_selection(A.env))
    print("PARENT_STORE", A._parent_store, "PARENT_NAME", A._parent_name)
    accounts = A.search([])
    print("ACCOUNT_COUNT", len(accounts))
    print("WITH_PARENT", len(accounts.filtered(lambda a: a.parent_id)))
    parents = accounts.mapped("parent_id")
    print("PARENT_COUNT", len(parents))
    print("PARENT_TYPE_COUNTS", {t: len(parents.filtered(lambda a: a.account_type == t))
                                 for t in set(parents.mapped("account_type"))})
    print("PARENT_JOURNAL_ITEMS", env["account.move.line"].sudo().search_count(
        [("account_id", "in", parents.ids)]))
    for a in accounts.filtered(lambda a: a.parent_id)[:5]:
        print("EXAMPLE", a.code, a.account_type, a.parent_id.code, a.parent_id.account_type)
    for name in sorted(methods | {"create", "write"}):
        method = getattr(A, name, None)
        if method:
            try:
                print("METHOD", name, inspect.getsourcefile(method))
                print(inspect.getsource(method)[:12000])
            except (TypeError, OSError) as e:
                print("SOURCE_UNAVAILABLE", name, str(e))
finally:
    env.cr.rollback()
    print("READ_ONLY: ROLLBACK")

# LV-DOC

Odoo 20 Community implementation: inventory, purchase, accounting (OCA subject to compatibility verification), manufacturing and POS.

Public repository: generic scripts and non-sensitive technical documentation only. Never commit credentials, database dumps, business master data, private logs or customer data. LV-DATA is the separate private repository for approved business data, not credentials.

Workflow: approve design, commit script, pull on development server, execute, verify output, record checkpoint.

## Initial audit
Run `bash script/audit/database_readonly.sh DATABASE_NAME` from the repository root. Requires local sudo access to PostgreSQL.

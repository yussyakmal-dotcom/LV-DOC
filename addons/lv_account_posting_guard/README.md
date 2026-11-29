# LV Account Posting Guard — development candidate
Native parent_id hierarchy remains unchanged. Explicit allow_posting defaults to True.
The ORM constraint rejects new or changed journal items on blocked accounts;
the posting hook checks all lines before native posting. Disabling posting on an
account with any existing journal items is deliberately rejected.
No context bypass is provided. No chart, journal, tax or data seed is included.
Dropdown filtering and form UI are not implemented in this initial candidate;
the field is available to ORM/import/export subject to native access rights.
Do not install on the working database until backup and isolated restore are verified.
Test on isolated database: existing defaults, create/write/import journal lines,
manual posting, invoices/bills, POS and stock accounting, allowed accounts,
blocked accounts, existing-line toggle rejection, hierarchy/report visibility.
Runtime compatibility and actual workflows are not yet verified.

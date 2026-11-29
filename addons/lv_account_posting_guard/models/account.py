from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class AccountAccount(models.Model):
    _inherit = "account.account"

    allow_posting = fields.Boolean(
        string="Allow Posting", default=True, required=True, tracking=True,
        help="Disable for summary accounts. This does not archive the account.",
    )

    @api.constrains("allow_posting")
    def _check_lv_no_existing_lines(self):
        blocked = self.filtered(lambda account: not account.allow_posting)
        if blocked and self.env["account.move.line"].sudo().search_count(
            [("account_id", "in", blocked.ids)], limit=1
        ):
            raise ValidationError(_("Cannot disable posting on an account with existing journal items."))


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def _lv_check_posting_accounts(self):
        blocked = self.sudo().mapped("account_id").filtered(
            lambda account: not account.allow_posting
        )
        if blocked:
            raise ValidationError(
                _("Posting is not allowed on summary accounts: %s")
                % ", ".join(blocked.mapped("display_name"))
            )

    @api.constrains("account_id")
    def _check_lv_posting_account(self):
        self._lv_check_posting_accounts()


class AccountMove(models.Model):
    _inherit = "account.move"

    def _post(self, soft=True):
        self.line_ids._lv_check_posting_accounts()
        return super()._post(soft=soft)

# Part of Purchase Product UoM. LGPL-3.
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class UomUom(models.Model):
    _inherit = "uom.uom"

    purchase_conversion_key = fields.Char(copy=False, readonly=True, index=True)
    _purchase_conversion_key_unique = models.Constraint(
        "UNIQUE(purchase_conversion_key)",
        "This native purchase conversion already exists.",
    )

    def _purchase_locked_units(self):
        # Includes the base and every ancestor of a managed unit.
        managed = self.sudo().with_context(active_test=False).search([
            ("id", "child_of", self.ids),
            ("purchase_conversion_key", "!=", False),
        ])
        return managed

    def write(self, vals):
        if "purchase_conversion_key" in vals:
            raise UserError(_("The purchase conversion key cannot be changed."))
        if {"relative_factor", "relative_uom_id", "active"}.intersection(vals):
            if self._purchase_locked_units():
                raise UserError(_("This unit or its descendants are used by purchase conversions. Create a new version instead."))
        if "name" in vals and self.filtered("purchase_conversion_key"):
            raise UserError(_("Managed purchase unit names are immutable."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_purchase_conversion_history(self):
        if self._purchase_locked_units():
            raise UserError(_("Cannot delete a managed purchase unit or its reference chain."))

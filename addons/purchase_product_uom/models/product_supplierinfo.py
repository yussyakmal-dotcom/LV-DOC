# Part of Purchase Product UoM. LGPL-3.
from odoo import _, api, models
from odoo.exceptions import ValidationError


class ProductSupplierinfo(models.Model):
    _inherit = "product.supplierinfo"

    def _purchase_conversion_is_available(self, product, company):
        self.ensure_one()
        if not self.uom_id.purchase_conversion_key:
            return True
        if not product or not company or not self.uom_id.active:
            return False
        return bool(self.env["purchase.uom.conversion"].sudo().search_count([
            ("product_id", "=", product.id),
            ("company_id", "=", company.id),
            ("base_uom_id", "=", product.uom_id.id),
            ("uom_id", "=", self.uom_id.id),
            ("active", "=", True),
        ], limit=1))

    @api.constrains("product_id", "product_tmpl_id", "company_id", "uom_id")
    def _check_purchase_conversion(self):
        for rec in self:
            if not rec.uom_id.purchase_conversion_key:
                continue
            # Managed conversions are variant- and company-specific.
            if (not rec.product_id or not rec.company_id
                    or rec.product_id.product_tmpl_id != rec.product_tmpl_id
                    or not rec._purchase_conversion_is_available(rec.product_id, rec.company_id)):
                raise ValidationError(_(
                    "Select an active purchase conversion for the explicit product variant and company."
                ))

    def _get_filtered_supplier(self, company_id, product_id, params=False):
        sellers = super()._get_filtered_supplier(company_id, product_id, params=params)
        return sellers.filtered(lambda s: s._purchase_conversion_is_available(product_id, company_id))

# Part of Purchase Product UoM. LGPL-3.
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ProductProduct(models.Model):
    _inherit = "product.product"

    purchase_conversion_ids = fields.One2many(
        "purchase.uom.conversion", "product_id", string="Purchase Conversions", copy=False)


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    def _purchase_managed_units(self):
        self.ensure_one()
        if not self.product_id:
            return self.env["uom.uom"]
        company = self.company_id or self.env.company
        return self.env["purchase.uom.conversion"].search([
            ("product_id", "=", self.product_id.id),
            ("company_id", "=", company.id),
            ("base_uom_id", "=", self.product_id.uom_id.id),
            ("active", "=", True),
        ]).mapped("uom_id").filtered("active")

    @api.depends("product_id", "product_id.uom_id", "product_id.uom_ids",
                 "product_id.extra_uom_ids", "product_id.seller_ids",
                 "product_id.seller_ids.uom_id", "company_id",
                 "product_id.purchase_conversion_ids.active",
                 "product_id.purchase_conversion_ids.uom_id",
                 "product_id.purchase_conversion_ids.company_id",
                 "product_id.purchase_conversion_ids.base_uom_id")
    def _compute_allowed_uom_ids(self):
        super()._compute_allowed_uom_ids()
        for line in self:
            native = line.allowed_uom_ids.filtered(lambda unit: not unit.purchase_conversion_key)
            line.allowed_uom_ids = native | line._purchase_managed_units()

    def _purchase_check_managed_unit(self):
        for line in self:
            if not line.display_type and line.uom_id.purchase_conversion_key:
                if line.uom_id not in line._purchase_managed_units():
                    raise ValidationError(_("Purchase unit is not an active conversion for this product and company."))

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._purchase_check_managed_unit()
        return lines

    def write(self, vals):
        identity_fields = {"product_id", "uom_id", "order_id"}
        if not identity_fields.intersection(vals):
            return super().write(vals)
        before = {line.id: (line.product_id.id, line.uom_id.id, line.company_id.id, line.order_id.id)
                  for line in self}
        result = super().write(vals)
        changed = self.filtered(lambda line: before[line.id] !=
            (line.product_id.id, line.uom_id.id, line.company_id.id, line.order_id.id))
        changed._purchase_check_managed_unit()
        return result

    @api.onchange("product_id")
    def _purchase_onchange_managed_unit(self):
        # Native supplier suggestion can preselect an archived or foreign unit.
        for line in self:
            if (line.product_id and line.uom_id.purchase_conversion_key
                    and line.uom_id not in line._purchase_managed_units()):
                line.uom_id = line.product_id.uom_id
                line.product_qty = 1.0
                line.price_unit = line.technical_price_unit = 0.0
                line._compute_price_unit_and_date_planned_and_name()

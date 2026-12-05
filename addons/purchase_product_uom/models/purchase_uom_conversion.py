# Part of Purchase Product UoM. LGPL-3.
import math
import hashlib
import json

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError


class PurchaseUomConversion(models.Model):
    _name = "purchase.uom.conversion"
    _description = "Purchase UoM Conversion"
    _order = "product_id, absolute_factor, id"
    _check_company_auto = True

    name = fields.Char("Purchase Unit", required=True)
    product_id = fields.Many2one("product.product", required=True, index=True,
                                 ondelete="restrict", check_company=True)
    default_code = fields.Char(related="product_id.default_code")
    company_id = fields.Many2one("res.company", required=True, index=True,
                                 default=lambda self: self.env.company)
    base_uom_id = fields.Many2one("uom.uom", required=True, readonly=True, ondelete="restrict")
    reference_conversion_id = fields.Many2one(
        "purchase.uom.conversion", string="Reference Conversion",
        ondelete="restrict", check_company=True,
        domain="[('product_id', '=', product_id), ('company_id', '=', company_id), ('active', '=', True)]")
    conversion_factor = fields.Float("Contains", required=True, digits=0, default=1)
    absolute_factor = fields.Float("Total Base Units", required=True, readonly=True, digits=0)
    uom_id = fields.Many2one("uom.uom", string="Native UoM", readonly=True, ondelete="restrict")
    _native_unit_required = models.Constraint(
        "CHECK(uom_id IS NOT NULL)",
        "A saved purchase conversion must have a native unit.",
    )
    active = fields.Boolean(default=True)

    @api.onchange("product_id", "company_id", "reference_conversion_id", "conversion_factor")
    def _onchange_conversion_preview(self):
        for rec in self:
            if rec._origin.id:
                continue
            rec.base_uom_id = rec.product_id.uom_id
            parent = rec.reference_conversion_id
            if parent and (parent.product_id != rec.product_id or
                           parent.company_id != rec.company_id or
                           parent.base_uom_id != rec.base_uom_id):
                rec.reference_conversion_id = False
                parent = rec.reference_conversion_id
            factor = rec.conversion_factor
            total = factor * (parent.absolute_factor if parent else 1.0)
            rec.absolute_factor = total if rec.base_uom_id and math.isfinite(total) and total > 0 else 0.0

    _unique_product_unit = models.Constraint(
        "UNIQUE(product_id, company_id, uom_id)",
        "This purchase unit already exists for the product and company. Reactivate the existing conversion if needed.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        self.check_access('create')
        prepared = []
        for incoming in vals_list:
            vals = dict(incoming)
            product = self.env["product.product"].browse(vals.get("product_id") or []).exists()
            company = self.env["res.company"].browse(vals.get("company_id") or self.env.company.id).exists()
            if not product or not company or company not in self.env.companies:
                raise ValidationError(_("Select a product and an allowed company."))
            if product.company_id and product.company_id != company:
                raise ValidationError(_("Product belongs to a different company."))
            product.check_access("read")
            parent = self.browse(vals.get("reference_conversion_id") or []).exists()
            if parent:
                parent.check_access("read")
            elif vals.get("reference_conversion_id"):
                raise ValidationError(_("Reference conversion does not exist."))
            factor = float(vals.get("conversion_factor", 1.0))
            if not math.isfinite(factor) or factor <= 0:
                raise ValidationError(_("Contains must be finite and greater than zero."))
            base = product.uom_id
            if not base or not base.active:
                raise ValidationError(_("The product needs an active base unit."))
            if parent and (not parent.active or parent.product_id != product or
                           parent.company_id != company or parent.base_uom_id != base):
                raise ValidationError(_("Reference must be active and belong to the same product, company and base unit."))
            absolute = factor * (parent.absolute_factor if parent else 1.0)
            if not math.isfinite(absolute) or absolute <= 0:
                raise ValidationError(_("Invalid absolute conversion factor."))
            name = (vals.get("name") or "").strip()
            if not name:
                raise ValidationError(_("Purchase unit name is required."))
            vals.update(name=name, company_id=company.id, base_uom_id=base.id,
                        absolute_factor=absolute,
                        uom_id=self._get_native_purchase_uom(name, base, absolute).id)
            prepared.append(vals)
        return super().create(prepared)

    @api.model
    def _get_native_purchase_uom(self, name, base, absolute):
        # Reuse only addon-owned records; never appropriate an existing
        # native Sales/Inventory/Manufacturing packaging record.
        key = hashlib.sha256(json.dumps(
            [name, base.id, absolute], ensure_ascii=False,
            separators=(",", ":")).encode("utf-8")).hexdigest()
        units = self.env["uom.uom"].sudo().with_context(active_test=False)
        unit = units.search([("purchase_conversion_key", "=", key)], limit=1)
        if unit:
            if not unit.active or unit.relative_uom_id != base or unit.relative_factor != absolute:
                raise ValidationError(_("Managed native UoM is inconsistent."))
            return unit
        return units.create({
            "name": "%s (%s %s)" % (name, format(absolute, ".15g"), base.name),
            "relative_uom_id": base.id,
            "relative_factor": absolute,
            "purchase_conversion_key": key,
        })

    def write(self, vals):
        self.check_access("write")
        protected = {"name", "product_id", "company_id", "base_uom_id",
                     "reference_conversion_id", "conversion_factor", "absolute_factor", "uom_id"}
        if protected.intersection(vals):
            raise UserError(_("Conversion definitions are immutable. Create a new version instead."))
        if vals.get("active") is False:
            children = self.with_context(active_test=False).search([
                ("reference_conversion_id", "in", self.ids), ("active", "=", True),
                ("id", "not in", self.ids)])
            if children:
                raise UserError(_("Archive dependent conversions first."))
        if vals.get("active") is True:
            for rec in self:
                if rec.product_id.uom_id != rec.base_uom_id or (
                    rec.reference_conversion_id and not rec.reference_conversion_id.active
                    and rec.reference_conversion_id not in self
                ):
                    raise UserError(_("Cannot reactivate a conversion with an obsolete base or inactive reference."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_except_conversion_history(self):
        raise UserError(_("Archive purchase conversions instead of deleting them."))

# Part of Purchase Product UoM. LGPL-3.
# Integration candidate: deliberately not imported until activation tests are ready.
from fractions import Fraction
import math

from odoo import _, fields, models
from odoo.exceptions import ValidationError

from ..integer_quantity import normalize_purchase


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    commercial_uom_id = fields.Many2one("uom.uom", readonly=True, copy=False, ondelete="restrict")
    commercial_qty = fields.Float(digits=0, readonly=True, copy=False)
    commercial_factor = fields.Float(digits=0, readonly=True, copy=False)
    commercial_price_unit = fields.Float(readonly=True, copy=False)
    commercial_normalized = fields.Boolean(readonly=True, copy=False)

    def _purchase_normalize_candidate(self):
        """Normalize an unconfirmed managed purchase line; no confirmation or stock writes."""
        self.check_access("write")
        with self.env.cr.savepoint():
            for line in self:
                if line.display_type or not line.product_id or not line.uom_id.purchase_conversion_key:
                    continue
                if line.state not in ("draft", "sent") or line.invoice_lines or line.commercial_normalized:
                    raise ValidationError(_("Only an unconfirmed purchase line without invoices can be normalized."))
                line._purchase_check_managed_unit()
                base = line.product_id.uom_id
                conversion = self.env["purchase.uom.conversion"].sudo().search([
                    ("product_id", "=", line.product_id.id),
                    ("company_id", "=", line.company_id.id),
                    ("base_uom_id", "=", base.id),
                    ("uom_id", "=", line.uom_id.id),
                    ("active", "=", True),
                ], limit=1)
                if not conversion or line.uom_id.relative_uom_id != base or line.uom_id.relative_factor != conversion.absolute_factor:
                    raise ValidationError(_("Conversion definition does not match the native unit."))
                try:
                    qty, price = normalize_purchase(line.product_qty, conversion.absolute_factor, line.price_unit)
                    native_qty = float(qty)
                    native_price = float(price)
                    if not math.isfinite(native_qty) or not math.isfinite(native_price):
                        raise ValueError("Non-finite quantity or price")
                    if Fraction(str(native_qty)) != qty or Fraction(str(native_price)) != price:
                        raise ValueError("Exact quantity or unit price cannot be stored as native float")
                except (ValueError, OverflowError) as exc:
                    raise ValidationError(_("Cannot normalize without changing quantity or price: %s", str(exc))) from exc
                currency = line.currency_id or line.company_id.currency_id
                before = (line.price_subtotal, line.price_tax, line.price_total, line.non_deductible_tax)
                discount = line.discount
                taxes = line.tax_ids
                date = line.date_planned
                name = line.name
                vals = {
                    "commercial_uom_id": line.uom_id.id,
                    "commercial_qty": line.product_qty,
                    "commercial_factor": conversion.absolute_factor,
                    "commercial_price_unit": line.price_unit,
                    "commercial_normalized": True,
                    "uom_id": base.id,
                    "product_qty": native_qty,
                    "price_unit": native_price,
                    "technical_price_unit": native_price,
                    "discount": discount,
                }
                line.with_context(skip_uom_conversion=True).write(vals)
                line.flush_recordset()
                after = (line.price_subtotal, line.price_tax, line.price_total, line.non_deductible_tax)
                if (line.uom_id != base or line.product_qty != native_qty
                        or line.price_unit != native_price or line.discount != discount
                        or line.tax_ids != taxes or line.date_planned != date or line.name != name
                        or any(currency.compare_amounts(a, b) for a, b in zip(before, after))):
                    raise ValidationError(_("Normalization changed purchase values. No changes were saved."))
        return True

# Part of Purchase Product UoM. LGPL-3.
from odoo import _, api, Command, fields, models
from odoo.exceptions import ValidationError

from ..integer_quantity import mixed_receipt


class StockMove(models.Model):
    _inherit = "stock.move"

    mixed_receipt_available = fields.Boolean(compute="_compute_mixed_receipt_available")
    # Legacy metadata retained for upgrades; never used by receipt validation.
    mixed_receipt_confirmed = fields.Boolean(readonly=True, copy=False)
    mixed_receipt_qty = fields.Float(digits=0, readonly=True, copy=False)
    receipt_input_ids = fields.One2many("purchase.receipt.input", "move_id", copy=False)
    receipt_input_total = fields.Float(compute="_compute_receipt_input_total", digits="Product Unit")

    @api.depends("receipt_input_ids.base_qty")
    def _compute_receipt_input_total(self):
        for move in self:
            move.receipt_input_total = sum(move.receipt_input_ids.mapped("base_qty"))

    def _mixed_receipt_units(self):
        self.ensure_one()
        base = self.product_id.uom_id
        units = {base.id: 1} if base else {}
        conversions = self.env["purchase.uom.conversion"].sudo().search([
            ("product_id", "=", self.product_id.id), ("company_id", "=", self.company_id.id),
            ("base_uom_id", "=", base.id), ("active", "=", True),
        ])
        for conversion in conversions:
            unit = conversion.uom_id
            if unit.active and unit.relative_uom_id == base and unit.relative_factor == conversion.absolute_factor:
                units[unit.id] = conversion.absolute_factor
        return units

    def _mixed_receipt_eligible(self):
        self.ensure_one()
        return bool(self.product_id and self.picking_id.picking_type_code == "incoming"
                    and self.state not in ("done", "cancel")
                    and self.uom_id == self.product_id.uom_id
                    and len(self._mixed_receipt_units()) > 1)

    @api.depends("product_id", "product_id.uom_id", "company_id", "uom_id", "state",
                 "picking_id.picking_type_code", "product_id.purchase_conversion_ids.active",
                 "product_id.purchase_conversion_ids.uom_id")
    def _compute_mixed_receipt_available(self):
        for move in self:
            move.mixed_receipt_available = move._mixed_receipt_eligible()

    def action_mixed_receipt(self):
        self.ensure_one()
        self.check_access("read")
        if not self.env.user.has_group("stock.group_stock_user") or not self._mixed_receipt_eligible():
            raise ValidationError(_("Calculator is unavailable for this receipt line."))
        wizard = self.env["purchase.mixed.receipt"].create({
            "move_id": self.id,
            "original_quantity": self.quantity,
            "original_demand": self.product_uom_qty,
            "line_ids": [Command.create({"uom_id": u, "factor": f})
                         for u, f in sorted(self._mixed_receipt_units().items(), key=lambda pair: -pair[1])],
        })
        return {"type": "ir.actions.act_window", "name": _("Quantity Calculator"),
                "res_model": wizard._name, "res_id": wizard.id,
                "view_mode": "form", "target": "new"}


class MixedReceipt(models.TransientModel):
    _name = "purchase.mixed.receipt"
    _description = "Receipt Quantity Calculator"

    move_id = fields.Many2one("stock.move", required=True, readonly=True, ondelete="cascade")
    original_quantity = fields.Float(digits=0, readonly=True)
    original_demand = fields.Float(digits=0, readonly=True)
    product_id = fields.Many2one(related="move_id.product_id")
    base_uom_id = fields.Many2one(related="move_id.product_id.uom_id")
    line_ids = fields.One2many("purchase.mixed.receipt.line", "wizard_id")
    total_qty = fields.Float(compute="_compute_total", digits="Product Unit")
    invalid_input = fields.Boolean(compute="_compute_total")

    @api.depends("line_ids.quantity_text", "line_ids.factor")
    def _compute_total(self):
        for wizard in self:
            try:
                qty = mixed_receipt([(l.quantity_text, l.factor) for l in wizard.line_ids])
                if float(qty) != qty:
                    raise ValueError("Quantity cannot be represented exactly")
                wizard.total_qty = qty
                wizard.invalid_input = False
            except (ValueError, OverflowError):
                wizard.total_qty = 0
                wizard.invalid_input = True

    def action_apply(self):
        # Backward-compatible action for stale clients; calculator never writes a stock move.
        return {"type": "ir.actions.act_window_close"}


class MixedReceiptLine(models.TransientModel):
    _name = "purchase.mixed.receipt.line"
    _description = "Calculator Unit"

    wizard_id = fields.Many2one("purchase.mixed.receipt", required=True, ondelete="cascade")
    uom_id = fields.Many2one("uom.uom", required=True, readonly=True)
    factor = fields.Float(digits=0, readonly=True)
    quantity_text = fields.Char(string="Quantity")


class ReceiptInput(models.Model):
    _name = "purchase.receipt.input"
    _description = "Legacy Receipt Input (retained for upgrade)"
    _order = "id"

    picking_id = fields.Many2one("stock.picking", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="picking_id.company_id", store=True, index=True)
    move_id = fields.Many2one("stock.move", required=True, ondelete="cascade", index=True)
    product_id = fields.Many2one(related="move_id.product_id")
    uom_id = fields.Many2one("uom.uom", required=True, ondelete="restrict")
    quantity_text = fields.Char(string="Quantity")
    base_qty = fields.Float(digits="Product Unit", readonly=True)
    base_uom_id = fields.Many2one(related="move_id.product_id.uom_id")


class StockPicking(models.Model):
    _inherit = "stock.picking"

    # Legacy relation retained, no seeding, validation, reservation or backorder overrides.
    receipt_input_ids = fields.One2many("purchase.receipt.input", "picking_id", copy=False)

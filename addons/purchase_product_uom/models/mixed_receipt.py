# Part of Purchase Product UoM. LGPL-3.
from odoo import _, api, Command, fields, models
from odoo.exceptions import ValidationError

from ..integer_quantity import mixed_receipt


class StockMove(models.Model):
    _inherit = "stock.move"

    mixed_receipt_available = fields.Boolean(compute="_compute_mixed_receipt_available")
    mixed_receipt_confirmed = fields.Boolean(readonly=True, copy=False)
    mixed_receipt_qty = fields.Float(digits=0, readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        if any({"mixed_receipt_confirmed", "mixed_receipt_qty"}.intersection(vals) for vals in vals_list):
            raise ValidationError(_("Receipt snapshot can only be set by the wizard."))
        return super().create(vals_list)

    def write(self, vals):
        if {'mixed_receipt_confirmed', 'mixed_receipt_qty'}.intersection(vals):
            raise ValidationError(_('Receipt snapshot can only be set by the wizard.'))
        return super().write(vals)

    def _mixed_receipt_eligible(self):
        self.ensure_one()
        return bool(
            self.purchase_line_id
            and self.purchase_line_id.uom_id == self.product_id.uom_id
            and (self.purchase_line_id.commercial_normalized or len(self._mixed_receipt_units()) > 1)
            and self.picking_id.picking_type_code == "incoming"
            and self.location_id.usage == "supplier"
            and self.location_dest_id.usage == "internal"
            and self.state in ("confirmed", "assigned", "partially_available", "waiting")
            and self.product_id.tracking in (False, "none")
            and self.uom_id == self.product_id.uom_id
            and not self.origin_returned_move_id
            and not self.picking_id.owner_id
            and not self.move_line_ids.filtered(
                lambda l: l.lot_id or l.lot_name or l.owner_id or l.package_id or l.result_package_id
                or l.location_id != self.location_id or l.location_dest_id != self.location_dest_id)
        )

    @api.depends("purchase_line_id.commercial_normalized", "purchase_line_id.uom_id",
                 "product_id.purchase_conversion_ids.active", "product_id.purchase_conversion_ids.uom_id", "state", "picking_id.picking_type_code",
                 "location_id", "location_dest_id", "product_id.tracking", "uom_id",
                 "product_id.uom_id", "origin_returned_move_id", "picking_id.owner_id",
                 "move_line_ids.lot_id", "move_line_ids.lot_name", "move_line_ids.owner_id",
                 "move_line_ids.package_id", "move_line_ids.result_package_id",
                 "move_line_ids.location_id", "move_line_ids.location_dest_id")
    def _compute_mixed_receipt_available(self):
        for move in self:
            move.mixed_receipt_available = move._mixed_receipt_eligible()

    def _mixed_receipt_units(self):
        self.ensure_one()
        base = self.product_id.uom_id
        conversions = self.env["purchase.uom.conversion"].sudo().search([
            ("product_id", "=", self.product_id.id), ("company_id", "=", self.company_id.id),
            ("base_uom_id", "=", base.id), ("active", "=", True),
        ])
        units = {base.id: 1}
        for conversion in conversions:
            unit = conversion.uom_id
            if unit.active and unit.relative_uom_id == base and unit.relative_factor == conversion.absolute_factor:
                units[unit.id] = conversion.absolute_factor
        return units

    def action_mixed_receipt(self):
        self.ensure_one()
        self.check_access("write")
        if not self.env.user.has_group("stock.group_stock_user") or not self._mixed_receipt_eligible():
            raise ValidationError(_("Mixed receipt is unavailable for this move."))
        wizard = self.env["purchase.mixed.receipt"].create({
            "move_id": self.id,
            "original_quantity": self.quantity,
            "original_demand": self.product_uom_qty,
            "line_ids": [Command.create({"uom_id": u, "factor": f})
                         for u, f in self._mixed_receipt_units().items()],
        })
        return {"type": "ir.actions.act_window", "name": _("Mixed UoM Receipt"),
                "res_model": wizard._name, "res_id": wizard.id,
                "view_mode": "form", "target": "new"}


class MixedReceipt(models.TransientModel):
    _name = "purchase.mixed.receipt"
    _description = "Mixed Purchase Receipt"

    move_id = fields.Many2one("stock.move", required=True, readonly=True, ondelete="cascade")
    original_quantity = fields.Float(digits=0, readonly=True)
    original_demand = fields.Float(digits=0, readonly=True)
    line_ids = fields.One2many("purchase.mixed.receipt.line", "wizard_id")
    total_qty = fields.Float(compute="_compute_total", digits="Product Unit")

    @api.depends("line_ids.quantity_text", "line_ids.factor")
    def _compute_total(self):
        for wizard in self:
            try:
                wizard.total_qty = mixed_receipt([(l.quantity_text, l.factor) for l in wizard.line_ids])
            except ValueError:
                wizard.total_qty = 0

    def action_apply(self):
        self.ensure_one()
        self.check_access("write")
        move = self.move_id
        move.check_access("write")
        if not self.env.user.has_group("stock.group_stock_user") or not move._mixed_receipt_eligible():
            raise ValidationError(_("Mixed receipt is unavailable for this move."))
        if move.quantity != self.original_quantity or move.product_uom_qty != self.original_demand:
            raise ValidationError(_("Receipt changed. Reopen the input form."))
        units = move._mixed_receipt_units()
        ids = self.line_ids.uom_id.ids
        if len(ids) != len(self.line_ids) or set(ids) != set(units):
            raise ValidationError(_("Receipt units changed. Reopen the input form."))
        try:
            qty = mixed_receipt([(line.quantity_text, units[line.uom_id.id]) for line in self.line_ids])
            if float(qty) != qty:
                raise ValueError("Quantity cannot be represented exactly")
        except (ValueError, OverflowError) as exc:
            raise ValidationError(_("Invalid receipt quantity: %s", str(exc))) from exc
        with self.env.cr.savepoint():
            move.quantity = qty
            move.picked = bool(qty)
            if move.quantity != qty:
                raise ValidationError(_("Native receipt changed the actual quantity."))
            super(StockMove, move).write({'mixed_receipt_confirmed': True, 'mixed_receipt_qty': qty})
        return {"type": "ir.actions.act_window_close"}


class MixedReceiptLine(models.TransientModel):
    _name = "purchase.mixed.receipt.line"
    _description = "Mixed Receipt Unit"

    wizard_id = fields.Many2one("purchase.mixed.receipt", required=True, ondelete="cascade")
    uom_id = fields.Many2one("uom.uom", required=True, readonly=True)
    factor = fields.Float(digits=0, readonly=True)
    quantity_text = fields.Char(string="Quantity")


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def button_validate(self):
        for picking in self.filtered(lambda p: p.state not in ("done", "cancel")):
            moves = picking.move_ids.filtered(lambda m: m._mixed_receipt_eligible())
            if moves.filtered(lambda m: not m.mixed_receipt_confirmed or m.quantity != m.mixed_receipt_qty
                              or bool(m.quantity) != m.picked):
                raise ValidationError(_("Confirm actual quantities with Mixed UoM for each eligible receipt line, including zero received."))
            if moves and (picking.move_ids - moves).filtered(lambda m: m.state not in ("done", "cancel") and m.quantity and not m.picked):
                raise ValidationError(_("Confirm other receipt lines using the native Picked field before validation."))
            if moves and not any(m.picked and m.quantity for m in picking.move_ids):
                raise ValidationError(_("No goods confirmed received. Do not validate an empty receipt."))
        return super().button_validate()

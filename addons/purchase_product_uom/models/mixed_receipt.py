# Part of Purchase Product UoM. LGPL-3.
from odoo import _, api, Command, fields, models
from odoo.exceptions import ValidationError

from ..integer_quantity import mixed_receipt


class StockMove(models.Model):
    _inherit = "stock.move"

    mixed_receipt_available = fields.Boolean(compute="_compute_mixed_receipt_available")
    mixed_receipt_confirmed = fields.Boolean(readonly=True, copy=False)
    mixed_receipt_qty = fields.Float(digits=0, readonly=True, copy=False)
    receipt_input_ids = fields.One2many("purchase.receipt.input", "move_id", copy=False)
    receipt_input_total = fields.Float(compute="_compute_receipt_input_total", digits="Product Unit")

    @api.depends("receipt_input_ids.base_qty")
    def _compute_receipt_input_total(self):
        for move in self:
            move.receipt_input_total = sum(move.receipt_input_ids.mapped("base_qty"))

    @api.depends("picking_id", "product_id", "location_id", "location_dest_id", "product_uom_qty", "uom_id")
    @api.depends_context("receipt_input_label")
    def _compute_display_name(self):
        super()._compute_display_name()
        if self.env.context.get("receipt_input_label"):
            for move in self:
                move.display_name = "%s | %s %s | #%s" % (
                    move.product_id.display_name, format(move.product_uom_qty, ".15g"),
                    move.uom_id.name, move.id or "-")

    @api.model_create_multi
    def create(self, vals_list):
        if any({"mixed_receipt_confirmed", "mixed_receipt_qty"}.intersection(vals) for vals in vals_list):
            raise ValidationError(_("Receipt snapshot can only be set by the wizard."))
        return super().create(vals_list)

    def write(self, vals):
        if {'mixed_receipt_confirmed', 'mixed_receipt_qty'}.intersection(vals):
            raise ValidationError(_('Receipt snapshot can only be set by the wizard.'))
        return super().write(vals)

    def _mixed_receipt_eligible(self, require_conversion=True):
        self.ensure_one()
        return bool(
            self.purchase_line_id
            and self.purchase_line_id.uom_id == self.product_id.uom_id
            and (not require_conversion or self.purchase_line_id.commercial_normalized or len(self._mixed_receipt_units()) > 1)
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


class ReceiptInput(models.Model):
    _name = "purchase.receipt.input"
    _description = "Receipt Quantity by Purchase Unit"
    _order = "id"

    picking_id = fields.Many2one("stock.picking", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="picking_id.company_id", store=True, index=True)
    move_id = fields.Many2one("stock.move", required=True, ondelete="cascade", index=True)
    product_id = fields.Many2one(related="move_id.product_id")
    allowed_uom_ids = fields.Many2many("uom.uom", compute="_compute_allowed_units")
    uom_id = fields.Many2one("uom.uom", required=True, ondelete="restrict")
    quantity_text = fields.Char(string="Quantity")
    base_qty = fields.Float(compute="_compute_base_qty", digits="Product Unit", store=True)
    base_uom_id = fields.Many2one(related="move_id.product_id.uom_id")
    demand_qty = fields.Float(compute="_compute_demand_qty", digits="Product Unit")

    @api.depends("move_id.product_uom_qty", "move_id.state")
    def _compute_demand_qty(self):
        for row in self:
            row.demand_qty = row.move_id.product_uom_qty

    @api.depends("move_id", "move_id.product_id.purchase_conversion_ids.active",
                 "move_id.product_id.purchase_conversion_ids.uom_id")
    def _compute_allowed_units(self):
        for row in self:
            row.allowed_uom_ids = self.env["uom.uom"].browse(
                list(row.move_id._mixed_receipt_units()) if row.move_id else [])

    @api.onchange("move_id")
    def _onchange_move_id(self):
        move = self.move_id
        if not move:
            self.uom_id = False
            return
        commercial = move.purchase_line_id.commercial_uom_id
        self.uom_id = commercial if commercial.id in move._mixed_receipt_units() else move.product_id.uom_id

    def _exact_base_qty(self):
        self.ensure_one()
        units = self.move_id._mixed_receipt_units()
        if self.uom_id.id not in units:
            raise ValidationError(_("Unit is not available for this product."))
        try:
            qty = mixed_receipt([(self.quantity_text, units[self.uom_id.id])])
            if float(qty) != qty:
                raise ValueError("Quantity cannot be represented exactly")
            return qty
        except (ValueError, OverflowError) as exc:
            raise ValidationError(_("Invalid receipt quantity: %s", str(exc))) from exc

    @api.depends("quantity_text", "uom_id", "move_id")
    def _compute_base_qty(self):
        for row in self:
            try:
                row.base_qty = row._exact_base_qty() if row.move_id and row.uom_id else 0
            except ValidationError:
                row.base_qty = 0

    def _check_editable(self):
        for row in self:
            row.picking_id.check_access("write")
            row.move_id.check_access("write")
            if row.move_id.picking_id != row.picking_id or not row.move_id._mixed_receipt_eligible(require_conversion=False):
                raise ValidationError(_("Select an eligible receipt demand line on this transfer."))
            row._exact_base_qty()

    @api.model_create_multi
    def create(self, vals_list):
        with self.env.cr.savepoint():
            rows = super().create(vals_list)
            rows._check_editable()
            return rows

    def write(self, vals):
        self._check_editable()
        if "picking_id" in vals and any(row.picking_id.id != vals["picking_id"] for row in self):
            raise ValidationError(_("Cannot move receipt input to another transfer."))
        with self.env.cr.savepoint():
            result = super().write(vals)
            self._check_editable()
            return result

    def unlink(self):
        for row in self:
            row.picking_id.check_access("write")
            row.move_id.check_access("write")
            if row.picking_id.state in ("done", "cancel"):
                raise ValidationError(_("Completed receipt input cannot be deleted."))
        return super().unlink()


class StockPicking(models.Model):
    _inherit = "stock.picking"

    receipt_input_ids = fields.One2many("purchase.receipt.input", "picking_id", copy=False)
    receipt_input_move_ids = fields.Many2many("stock.move", compute="_compute_receipt_input_moves")
    has_receipt_inputs = fields.Boolean(compute="_compute_receipt_input_moves")

    def _receipt_input_scope(self):
        self.ensure_one()
        moves = self.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))
        if (not moves or not any(m._mixed_receipt_eligible() for m in moves)
                or any(not m._mixed_receipt_eligible(require_conversion=False) for m in moves)):
            return self.env["stock.move"]
        return moves

    @api.depends("move_ids.mixed_receipt_available", "move_ids.state", "receipt_input_ids", "state")
    def _compute_receipt_input_moves(self):
        for picking in self:
            picking.receipt_input_move_ids = picking._receipt_input_scope()
            picking.has_receipt_inputs = bool(picking.receipt_input_move_ids or picking.receipt_input_ids)

    def _ensure_receipt_inputs(self):
        """Seed only missing input rows; never copy reserved quantity as actual receipt."""
        for picking in self:
            moves = picking._receipt_input_scope()
            if not moves:
                continue
            # Serialize seeding; only metadata created by trusted native lifecycle hooks.
            picking.env.cr.execute("SELECT id FROM stock_picking WHERE id = %s FOR UPDATE", [picking.id])
            metadata = picking.sudo()
            metadata.invalidate_recordset(["receipt_input_ids"])
            existing = metadata.receipt_input_ids.move_id
            vals = []
            for move in moves - existing:
                commercial = move.purchase_line_id.commercial_uom_id
                unit = commercial if commercial.id in move._mixed_receipt_units() else move.product_id.uom_id
                vals.append({"picking_id": picking.id, "move_id": move.id, "uom_id": unit.id})
            if vals:
                picking.env["purchase.receipt.input"].sudo().create(vals)

    def action_confirm(self):
        result = super().action_confirm()
        self._ensure_receipt_inputs()
        return result

    def action_assign(self):
        result = super().action_assign()
        self._ensure_receipt_inputs()
        return result

    def _create_backorder(self, backorder_moves=None, from_manual_backorder=False):
        result = super()._create_backorder(backorder_moves=backorder_moves,
                                           from_manual_backorder=from_manual_backorder)
        # Native may move a wholly unreceived stock move to the new picking.
        # Remove only stale input metadata from the old picking; never move quantities.
        stale = self.sudo().receipt_input_ids.filtered(lambda row: row.move_id.picking_id != row.picking_id)
        if stale:
            super(ReceiptInput, stale.sudo()).unlink()
        result._ensure_receipt_inputs()
        return result

    def button_validate(self):
        with self.env.cr.savepoint():
            for picking in self.filtered(lambda p: p.state not in ("done", "cancel")):
                moves = picking._receipt_input_scope()
                rows = picking.receipt_input_ids
                if not moves:
                    if rows:
                        raise ValidationError(_("Receipt conditions changed. Remove the input rows before using native Operations."))
                    continue
                if rows:
                    rows._check_editable()
                if rows.move_id - moves:
                    raise ValidationError(_("A receipt input no longer matches an eligible demand line."))
                for move in moves:
                    inputs = rows.filtered(lambda r: r.move_id == move)
                    if not inputs:
                        raise ValidationError(_("Enter actual receipt quantity for every demand line, including zero."))
                    qty = sum(row._exact_base_qty() for row in inputs)
                    if float(qty) != qty:
                        raise ValidationError(_("Total quantity cannot be represented exactly."))
                    if move.quantity != qty:
                        move.quantity = qty
                    move.picked = bool(qty)
                    if move.quantity != qty or move.picked != bool(qty):
                        raise ValidationError(_("Native receipt changed the actual quantity."))
                if not any(m.picked and m.quantity for m in moves):
                    raise ValidationError(_("No goods confirmed received. Do not validate an empty receipt."))
            return super().button_validate()

import re
from datetime import datetime

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .classifier_item import KINDS, normalize_code

# Position of each classifier inside a 13 segment budget code
BUDGET_CODE_SEGMENTS = {
    "institutional": slice(0, 3),
    "source": slice(4, 7),
    "function": slice(7, 9),
    "object": slice(9, 13),
}
BUDGET_CODE_LENGTH = 13


class Classifier(models.Model):
    _name = "tmc.classifier"
    _description = "Budget Classifier"
    _rec_name = "period"
    _order = "period desc, due_date desc"

    display_name = fields.Char(compute="_compute_display_name", string="Name")

    kind = fields.Selection(selection=KINDS, required=True, default="institutional")

    # Fixed lower bound: a rolling window invalidates seeded records over time
    period = fields.Selection(
        selection=[
            (str(num), str(num))
            for num in reversed(range(2015, datetime.now().year + 1))
        ],
        required=True,
    )

    due_date = fields.Date()

    dependence_order_ids = fields.Many2many(
        comodel_name="tmc.dependence_order",
        relation="institutional_classifier_dependence_order_rel",
        column1="classifier_id",
        column2="dependence_order_id",
    )

    item_ids = fields.One2many(
        comodel_name="tmc.classifier.item", inverse_name="classifier_id"
    )

    pdf = fields.Binary()

    document_id = fields.Many2one(comodel_name="tmc.document")

    # NULLS NOT DISTINCT allows a single current version per kind and period
    _version_unique = models.Constraint(
        "UNIQUE NULLS NOT DISTINCT (kind, period, due_date)",
        "There is already a classifier of this type for that period and due date",
    )

    @api.depends("period", "due_date")
    def _compute_display_name(self):
        for classifier in self:
            classifier.display_name = str(classifier.period)
            if not classifier.due_date:
                classifier.display_name += self.env._(" (Current)")
            else:
                month = classifier.due_date.strftime("%b")
                classifier.display_name += f" ({month})"

    @api.model_create_multi
    def create(self, vals_list):
        for values in vals_list:
            year = datetime.strptime(str(values["period"]), "%Y")
            kind = values.get("kind") or self.default_get(["kind"])["kind"]
            current_classifier = self.env["tmc.classifier"].search(
                [("kind", "=", kind), ("due_date", "=", False)]
            )
            if year > datetime.today():
                raise UserError(self.env._("Invalid period"))
            if current_classifier:
                # Full scan intended: find the newest classifier by period
                # pylint: disable=no-search-all
                newest = (
                    self.env["tmc.classifier"]
                    .search([("kind", "=", kind)])
                    .sorted(key=lambda r: r.period, reverse=True)
                )
                if "due_date" in values:
                    if not values["due_date"]:
                        if newest and values["period"] < newest[0].period:
                            raise UserError(
                                self.env._("There is already a more recent classifier")
                            )
                        if self.env["tmc.classifier"].search(
                            [
                                ("kind", "=", kind),
                                ("period", "=", values["period"]),
                                ("due_date", "=", False),
                            ]
                        ):
                            raise UserError(
                                self.env._(
                                    "Before adding a classifier you must set due date prior to the current"
                                )
                            )
        return super().create(vals_list)

    @api.constrains("kind", "dependence_order_ids")
    def _institutional_kind_check(self):
        for classifier in self:
            if classifier.kind != "institutional" and classifier.dependence_order_ids:
                raise ValidationError(
                    self.env._(
                        "Dependence orders can only belong to institutional classifiers"
                    )
                )

    def write(self, vals):
        result = super().write(vals)

        if "dependence_order_ids" in vals:
            for record in self:
                if record.kind == "institutional" and not record.due_date:
                    # Full scan intended: reset the flag on every dependence
                    # pylint: disable=no-search-all
                    self.env["tmc.dependence"].search([]).write(
                        {"in_current_classifier": False}
                    )
                    for dep_order in record.dependence_order_ids:
                        dep_order.dependence_id.in_current_classifier = True
                    break

        return result

    @api.model
    def parse_budget_code(self, code: str, period: str) -> dict:
        """Split a budget code and check it against the classifiers of a period."""
        parts = [part.strip() for part in re.split(r"[.\-]", code.strip())]
        result = {"segments": {}, "items": {}, "warnings": []}
        if not all(part.isdecimal() for part in parts):
            result["warnings"].append(self.env._("Invalid budget code"))
            return result
        if len(parts) == BUDGET_CODE_LENGTH:
            slices = BUDGET_CODE_SEGMENTS
        elif len(parts) in (3, 4):
            # Some offices write only the object, without its trailing zeros
            parts += ["0"] * (4 - len(parts))
            slices = {"object": slice(0, 4)}
        else:
            result["warnings"].append(
                self.env._(
                    "Expected %(expected)s segments, found %(found)s",
                    expected=BUDGET_CODE_LENGTH,
                    found=len(parts),
                )
            )
            # Only both ends can be located when the length is wrong
            slices = (
                {"institutional": slice(0, 3), "object": slice(-4, None)}
                if len(parts) >= 7
                else {}
            )
        kind_names = dict(self._fields["kind"]._description_selection(self.env))
        for kind, position in slices.items():
            segment = normalize_code(kind, ".".join(parts[position]))
            result["segments"][kind] = segment
            result["items"][kind] = False
            classifier = self.search(
                [("kind", "=", kind), ("period", "=", period)], limit=1
            )
            if not classifier.item_ids:
                result["warnings"].append(
                    self.env._(
                        "No %(kind)s classifier loaded for %(period)s",
                        kind=kind_names[kind],
                        period=period,
                    )
                )
                continue
            item = self.env["tmc.classifier.item"].search(
                [("classifier_id", "=", classifier.id), ("code", "=", segment)],
                limit=1,
            )
            if item:
                result["items"][kind] = item.id
            else:
                result["warnings"].append(
                    self.env._(
                        "%(kind)s code %(code)s is not in the %(period)s classifier",
                        kind=kind_names[kind],
                        code=segment,
                        period=period,
                    )
                )
        return result

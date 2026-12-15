from odoo import api, fields, models
from odoo.exceptions import ValidationError


class DependenceOrder(models.Model):
    _name = "tmc.dependence_order"
    _description = "Dependence Order"
    _order = "code"

    name = fields.Char(related="dependence_id.name", readonly=True)

    code = fields.Char(required=True)

    dependence_id = fields.Many2one(comodel_name="tmc.dependence", required=True)

    added_to_classifier = fields.Boolean(related="dependence_id.added_to_classifier")

    abbreviation = fields.Char(related="dependence_id.abbreviation", readonly=True)

    parent_id = fields.Many2one(comodel_name="tmc.dependence")

    parent_name = fields.Char(
        string="Parent Name", related="parent_id.name", readonly=True
    )

    # The relation keeps its original name so the table is not migrated
    classifier_ids = fields.Many2many(
        string="Classifiers",
        comodel_name="tmc.classifier",
        relation="institutional_classifier_dependence_order_rel",
        column1="dependence_order_id",
        column2="classifier_id",
        domain=[("kind", "=", "institutional")],
        readonly=True,
    )

    in_current_classifier = fields.Boolean(
        compute="_compute_in_current_classifier", store=True
    )

    @api.depends("classifier_ids.kind", "classifier_ids.due_date")
    def _compute_in_current_classifier(self):
        for order in self:
            order.in_current_classifier = any(
                classifier.kind == "institutional" and not classifier.due_date
                for classifier in order.classifier_ids
            )

    # The field domain hides other kinds on read, so search the inverse side
    @api.constrains("classifier_ids")
    def _institutional_classifiers_check(self):
        invalid = self.env["tmc.classifier"].search(
            [("dependence_order_ids", "in", self.ids), ("kind", "!=", "institutional")],
            limit=1,
        )
        if invalid:
            raise ValidationError(
                self.env._(
                    "Dependence orders can only belong to institutional classifiers"
                )
            )

    # keep codes whitespace-free so equality search and ordering stay reliable
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                vals["code"] = vals["code"].strip()
        return super().create(vals_list)

    def write(self, vals):
        if vals.get("code"):
            vals["code"] = vals["code"].strip()
        return super().write(vals)

from odoo import api, fields, models


class DependenceOrder(models.Model):
    _name = "tmc.dependence_order"
    _description = "Dependence Order"
    _order = "code"

    name = fields.Char(related="dependence_id.name", readonly=True)

    code = fields.Char(required=True)

    dependence_id = fields.Many2one(comodel_name="tmc.dependence", required=True)

    in_actual_nomenclator = fields.Boolean(
        related="dependence_id.in_actual_nomenclator"
    )

    abbreviation = fields.Char(related="dependence_id.abbreviation", readonly=True)

    parent_id = fields.Many2one(comodel_name="tmc.dependence")

    parent_name = fields.Char(
        string="Parent Name", related="parent_id.name", readonly=True
    )

    institutional_classifier_ids = fields.Many2many(
        comodel_name="tmc.classifier",
        relation="institutional_classifier_dependence_order_rel",
        column1="dependence_order_id",
        column2="classifier_id",
        readonly=True,
    )

    in_current_classifier = fields.Boolean(
        compute="_compute_in_current_classifier", store=True
    )

    @api.depends(
        "institutional_classifier_ids.kind", "institutional_classifier_ids.due_date"
    )
    def _compute_in_current_classifier(self):
        for order in self:
            order.in_current_classifier = any(
                classifier.kind == "institutional" and not classifier.due_date
                for classifier in order.institutional_classifier_ids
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

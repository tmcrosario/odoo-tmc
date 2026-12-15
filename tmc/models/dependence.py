from odoo import api, fields, models


class Dependence(models.Model):
    _name = "tmc.dependence"
    _description = "Dependence"

    name = fields.Char(translate=True)

    abbreviation = fields.Char()

    document_type_ids = fields.Many2many(comodel_name="tmc.document_type")

    document_topic_ids = fields.Many2many(comodel_name="tmc.document_topic")

    document_topic_names = fields.Char(
        string="Document Topics",
        compute="_compute_document_topic_names",
        translate=True,
    )

    system_ids = fields.Many2many(comodel_name="tmc.system")

    dependence_order_ids = fields.One2many(
        comodel_name="tmc.dependence_order", inverse_name="dependence_id"
    )

    in_current_classifier = fields.Boolean(
        compute="_compute_in_current_classifier", store=True
    )

    added_to_classifier = fields.Boolean(string="Added to Classifier")

    @api.depends("dependence_order_ids.in_current_classifier")
    def _compute_in_current_classifier(self):
        for dependence in self:
            dependence.in_current_classifier = any(
                dependence.dependence_order_ids.mapped("in_current_classifier")
            )

    @api.depends("document_topic_ids")
    def _compute_document_topic_names(self):
        for record in self:
            record.document_topic_names = ", ".join(
                record.document_topic_ids.mapped("name")
            )

    @api.model
    def name_search(self, name, domain=None, operator="ilike", limit=100):
        domain = list(domain or [])
        if self.env.context.get("search_default_filter_current_classifier"):
            domain.append(("in_current_classifier", "=", True))
        return super().name_search(
            name=name, domain=domain, operator=operator, limit=limit
        )

    _name_unique = models.Constraint("UNIQUE(name)", "Dependence name must be unique")

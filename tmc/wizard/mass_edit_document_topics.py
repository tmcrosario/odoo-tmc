from odoo import Command, fields, models


class MassEditDocumentTopics(models.TransientModel):
    _name = "tmc.mass_edit_document_topics_wizard"
    _description = "Mass Edit Document Topics"

    dependence_id = fields.Many2one(comodel_name="tmc.dependence", readonly=True)

    document_topic_ids = fields.Many2many(related="dependence_id.document_topic_ids")

    main_topic_ids = fields.Many2many(
        comodel_name="tmc.document_topic",
        relation="mass_edit_document_main_topic_wizard_rel",
        column1="tmc_document_id",
        column2="tmc_document_topic_id",
        domain="[('parent_id', '=', False), ('id', 'in', document_topic_ids)]",
    )

    secondary_topic_ids = fields.Many2many(
        comodel_name="tmc.document_topic",
        relation="mass_edit_document_secondary_topic_wizard_rel",
        domain="[('parent_id', 'in', main_topic_ids)]",
    )

    def save_document_topics(self):
        remove = self.env.context.get("remove_document_topics")
        command = Command.unlink if remove else Command.link
        documents = self.env["tmc.document"].browse(self.env.context.get("active_ids"))
        # Single write so the topic constraint sees both fields at once
        documents.write(
            {
                "main_topic_ids": [command(i) for i in self.main_topic_ids.ids],
                "secondary_topic_ids": [
                    command(i) for i in self.secondary_topic_ids.ids
                ],
            }
        )

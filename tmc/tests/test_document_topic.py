from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestDocumentTopic(common.TransactionCase):
    def setUp(self):
        super().setUp()
        self.period = self.env.ref(
            "tmc_data.tmc_document_topic_periodo", raise_if_not_found=False
        )
        self.budget = self.env.ref(
            "tmc_data.tmc_document_topic_modifica_presupuesto",
            raise_if_not_found=False,
        )
        if not self.period or not self.budget:
            self.skipTest("tmc_data is not installed")
        topics = self.env["tmc.document_topic"]
        self.year = topics.create({"name": "Test year", "parent_id": self.period.id})
        self.main = topics.create({"name": "Test main"})
        self.secondary = topics.create(
            {"name": "Test secondary", "parent_id": self.main.id}
        )
        self.document = self.env["tmc.document"].create(
            {
                "dependence_id": self.env["tmc.dependence"]
                .create({"name": "Topic test dependence", "abbreviation": "TTD"})
                .id,
                "document_type_id": self.env["tmc.document_type"]
                .create({"name": "Topic test type", "abbreviation": "TTT"})
                .id,
                "number": 1,
                "period": "2026",
            }
        )

    def test_budget_topic_requires_a_period(self):
        # The web client sends link commands, not only set
        with self.assertRaises(ValidationError):
            self.document.write({"main_topic_ids": [Command.link(self.budget.id)]})

    def test_period_cannot_be_removed(self):
        self.document.write(
            {
                "main_topic_ids": [Command.link(self.budget.id)],
                "secondary_topic_ids": [Command.link(self.year.id)],
            }
        )
        with self.assertRaises(ValidationError):
            self.document.write({"secondary_topic_ids": [Command.unlink(self.year.id)]})

    def test_mass_edit_adds_and_removes_both_fields(self):
        wizard = self.env["tmc.mass_edit_document_topics_wizard"].create(
            {
                "main_topic_ids": [Command.set(self.budget.ids)],
                "secondary_topic_ids": [Command.set(self.year.ids)],
            }
        )
        context = {"active_ids": self.document.ids}
        wizard.with_context(**context).save_document_topics()
        self.assertEqual(self.document.secondary_topic_ids, self.year)
        wizard.with_context(
            remove_document_topics=True, **context
        ).save_document_topics()
        self.assertFalse(self.document.main_topic_ids)
        self.assertFalse(self.document.secondary_topic_ids)

    def test_used_topics_cannot_be_deleted(self):
        self.document.write(
            {
                "main_topic_ids": [Command.set(self.main.ids)],
                "secondary_topic_ids": [Command.set(self.secondary.ids)],
            }
        )
        for topic in (self.main, self.secondary):
            with self.assertRaises(UserError):
                topic.unlink()
        self.year.unlink()

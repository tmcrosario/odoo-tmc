from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestClassifier(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Classifier = cls.env["tmc.classifier"]
        # Close seeded versions so each test controls which one is current
        for current in cls.Classifier.search([("due_date", "=", False)]):
            current.due_date = fields.Date.today()
        items = {
            "institutional": ["1.07.00"],
            "source": ["1.01.01"],
            "function": ["1.3"],
            "object": ["02.01.00.00"],
        }
        for kind, codes in items.items():
            cls.Classifier.create(
                {
                    "kind": kind,
                    "period": "2015",
                    "due_date": "2015-12-31",
                    "item_ids": [
                        fields.Command.create({"code": code, "name": code})
                        for code in codes
                    ],
                }
            )

    def _parse(self, code):
        return self.Classifier.parse_budget_code(code, "2015")

    def test_full_code_without_warnings(self):
        result = self._parse("1.07.00.00.1.01.01.1.3.02.01.00.00")
        self.assertEqual(result["warnings"], [])
        self.assertEqual(
            result["segments"],
            {
                "institutional": "1.07.00",
                "source": "1.01.01",
                "function": "1.3",
                "object": "02.01.00.00",
            },
        )
        self.assertTrue(all(result["items"].values()))

    def test_dashes_and_irregular_zeros(self):
        result = self._parse(" 1-7-0-0-1-1-1-1-3-2-1-0-0 ")
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["segments"]["object"], "02.01.00.00")

    def test_unknown_object(self):
        result = self._parse("1.07.00.00.1.01.01.1.3.09.09.00.00")
        self.assertEqual(len(result["warnings"]), 1)
        self.assertFalse(result["items"]["object"])

    def test_wrong_length_checks_both_ends(self):
        for code in (
            "1.07.00.00.1.01.01.1.02.01.00.00",
            "1.07.00.00.00.1.01.01.1.3.02.01.00.00",
        ):
            result = self._parse(code)
            self.assertEqual(len(result["warnings"]), 1)
            self.assertEqual(set(result["items"]), {"institutional", "object"})
            self.assertTrue(all(result["items"].values()))

    def test_object_only(self):
        for code in ("2.1.0.0", "02.01.00"):
            result = self._parse(code)
            self.assertEqual(result["warnings"], [])
            self.assertEqual(result["segments"], {"object": "02.01.00.00"})

    def test_not_a_code(self):
        result = self._parse("abc")
        self.assertEqual(len(result["warnings"]), 1)
        self.assertEqual(result["segments"], {})

    def test_period_without_catalog(self):
        result = self.Classifier.parse_budget_code("02.01.00.00", "2016")
        self.assertEqual(len(result["warnings"]), 1)

    def test_item_code_and_level(self):
        classifier = self.Classifier.search(
            [("kind", "=", "object"), ("period", "=", "2015")]
        )
        item = self.env["tmc.classifier.item"].create(
            {"classifier_id": classifier.id, "code": "3.1.2.0", "name": "Item"}
        )
        self.assertEqual(item.code, "03.01.02.00")
        self.assertEqual(item.level, 3)

    def test_one_current_version_per_kind(self):
        period = str(fields.Date.today().year)
        self.Classifier.create({"kind": "source", "period": period, "due_date": False})
        self.Classifier.create({"kind": "object", "period": period, "due_date": False})
        with self.assertRaises(UserError):
            self.Classifier.create(
                {"kind": "source", "period": period, "due_date": False}
            )

    def test_in_current_classifier(self):
        dependence = self.env["tmc.dependence"].create({"name": "Test dependence"})
        order = self.env["tmc.dependence_order"].create(
            {"code": "9.99.99", "dependence_id": dependence.id}
        )
        classifier = self.Classifier.create(
            {"period": str(fields.Date.today().year), "due_date": False}
        )
        self.assertFalse(order.in_current_classifier)
        classifier.write({"dependence_order_ids": [fields.Command.link(order.id)]})
        self.assertTrue(order.in_current_classifier)
        self.assertTrue(dependence.in_current_classifier)
        classifier.due_date = fields.Date.today()
        self.assertFalse(order.in_current_classifier)
        self.assertFalse(dependence.in_current_classifier)

    def test_in_current_classifier_on_create_with_orders(self):
        dependence = self.env["tmc.dependence"].create({"name": "Test dependence"})
        order = self.env["tmc.dependence_order"].create(
            {"code": "9.99.97", "dependence_id": dependence.id}
        )
        self.Classifier.create(
            {
                "period": str(fields.Date.today().year),
                "due_date": False,
                "dependence_order_ids": [fields.Command.link(order.id)],
            }
        )
        self.assertTrue(dependence.in_current_classifier)

    def _order_and_classifiers(self):
        dependence = self.env["tmc.dependence"].create({"name": "Test dependence"})
        order = self.env["tmc.dependence_order"].create(
            {"code": "9.99.98", "dependence_id": dependence.id}
        )
        values = {"period": "2015", "due_date": "2015-06-30"}
        institutional = self.Classifier.create({"kind": "institutional", **values})
        source = self.Classifier.create({"kind": "source", **values})
        return order, institutional, source

    def test_orders_link_only_to_institutional_classifiers(self):
        order, institutional, source = self._order_and_classifiers()
        order.write({"classifier_ids": [fields.Command.link(institutional.id)]})
        self.assertEqual(order.classifier_ids, institutional)
        with self.assertRaises(ValidationError):
            order.write({"classifier_ids": [fields.Command.link(source.id)]})
        with self.assertRaises(ValidationError):
            source.write({"dependence_order_ids": [fields.Command.link(order.id)]})

    def test_kind_change_with_orders_is_rejected(self):
        order, institutional, _source = self._order_and_classifiers()
        institutional.write({"dependence_order_ids": [fields.Command.link(order.id)]})
        with self.assertRaises(ValidationError):
            institutional.kind = "function"

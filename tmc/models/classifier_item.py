from odoo import api, fields, models

KINDS = [
    ("institutional", "Institutional"),
    ("source", "Funding Source"),
    ("function", "Purpose and Function"),
    ("object", "Expenditure Object"),
]

# Zero padded width of every segment of a code, by classifier kind
CODE_WIDTHS = {
    "institutional": (1, 2, 2),
    "source": (1, 2, 2),
    "function": (1, 1),
    "object": (2, 2, 2, 2),
}


def normalize_code(kind: str, code: str) -> str:
    """Pad the segments of a code the way the official classifier does."""
    parts = [part.strip() for part in code.strip().split(".")]
    widths = CODE_WIDTHS.get(kind, ())
    if len(parts) != len(widths) or not all(part.isdecimal() for part in parts):
        return code.strip()
    return ".".join(
        str(int(part)).zfill(width) for part, width in zip(parts, widths, strict=False)
    )


class ClassifierItem(models.Model):
    _name = "tmc.classifier.item"
    _description = "Classifier Item"
    _order = "classifier_id, code"
    _rec_names_search = ["code", "name"]

    classifier_id = fields.Many2one(
        comodel_name="tmc.classifier", required=True, ondelete="cascade", index=True
    )

    kind = fields.Selection(related="classifier_id.kind", store=True)

    period = fields.Selection(related="classifier_id.period", store=True)

    code = fields.Char(required=True)

    name = fields.Char(required=True)

    parent_id = fields.Many2one(comodel_name="tmc.classifier.item", ondelete="set null")

    level = fields.Integer(compute="_compute_level", store=True)

    _code_unique = models.Constraint(
        "UNIQUE(classifier_id, code)", "Code must be unique within a classifier"
    )
    _kind_period_code_idx = models.Index("(kind, period, code)")

    @api.depends("code")
    def _compute_level(self):
        for item in self:
            parts = (item.code or "").split(".")
            while parts and not parts[-1].strip("0"):
                parts.pop()
            item.level = len(parts)

    @api.depends("code", "name")
    def _compute_display_name(self):
        for item in self:
            item.display_name = f"{item.code} {item.name}"

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                classifier = self.env["tmc.classifier"].browse(
                    vals.get("classifier_id")
                    or self.env.context.get("default_classifier_id")
                )
                vals["code"] = normalize_code(classifier.kind, vals["code"])
        return super().create(vals_list)

    def write(self, vals):
        if not vals.get("code"):
            return super().write(vals)
        for item in self:
            code = normalize_code(item.kind, vals["code"])
            super(ClassifierItem, item).write(dict(vals, code=code))
        return True

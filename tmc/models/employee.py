from odoo import fields, models


class Employee(models.Model):
    _name = "tmc.hr.employee"
    _description = "Employee"
    _order = "name"

    name = fields.Char()

    internal_number = fields.Char()

    docket_number = fields.Integer()

    bank_account_number = fields.Char(
        groups="tmc.group_personal_manager,base.group_system"
    )

    bank_branch = fields.Integer(groups="tmc.group_personal_manager,base.group_system")

    admission_date = fields.Date()

    email = fields.Char()

    active = fields.Boolean(default=True)

    employee_title_ids = fields.Many2many(comodel_name="tmc.hr.employee_title")

    employee_job_id = fields.Many2one(comodel_name="tmc.hr.employee_job")

    office_id = fields.Many2one(comodel_name="tmc.hr.office")

    _number_uniq = models.Constraint(
        "unique(docket_number, bank_account_number)", "Number must be unique!"
    )

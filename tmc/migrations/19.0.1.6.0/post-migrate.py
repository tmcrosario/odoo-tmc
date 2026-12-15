from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # The flag became a stored compute: refresh the column it had as a plain field
    env = api.Environment(cr, SUPERUSER_ID, {})
    dependences = env["tmc.dependence"].with_context(active_test=False).search([])
    env.add_to_compute(dependences._fields["in_current_classifier"], dependences)
    env.flush_all()

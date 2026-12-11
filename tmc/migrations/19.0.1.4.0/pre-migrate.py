import logging

from odoo.tools import sql

_logger = logging.getLogger(__name__)

TABLE = "tmc_dependence"
OLD_COLUMN = "in_actual_nomenclator"
NEW_COLUMN = "in_current_classifier"


def migrate(cr, version):
    if not sql.column_exists(cr, TABLE, OLD_COLUMN):
        _logger.warning("Column %s not found, skipping the rename", OLD_COLUMN)
        return
    sql.rename_column(cr, TABLE, OLD_COLUMN, NEW_COLUMN)
    _logger.info("Renamed column %s to %s", OLD_COLUMN, NEW_COLUMN)

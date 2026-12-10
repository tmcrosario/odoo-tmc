import logging

from odoo.tools import SQL

_logger = logging.getLogger(__name__)

OLD_MODEL = "tmc.institutional_classifier"
NEW_MODEL = "tmc.classifier"
OLD_TABLE = "tmc_institutional_classifier"
NEW_TABLE = "tmc_classifier"
REL_TABLE = "institutional_classifier_dependence_order_rel"
OLD_COLUMN = "institutional_classifier_id"
NEW_COLUMN = "classifier_id"


def _table_exists(cr, table: str) -> bool:
    cr.execute("SELECT to_regclass(%s) IS NOT NULL", (table,))
    return cr.fetchone()[0]


def _rename_table_objects(cr, table: str, old: str, new: str) -> None:
    """Rename the constraints and indexes of a table that embed an old name."""
    cr.execute(
        "SELECT conname FROM pg_constraint "
        "WHERE conrelid = %s::regclass AND strpos(conname, %s) > 0",
        (table, old),
    )
    for (name,) in cr.fetchall():
        new_name = name.replace(old, new)
        cr.execute(
            SQL(
                "ALTER TABLE %s RENAME CONSTRAINT %s TO %s",
                SQL.identifier(table),
                SQL.identifier(name),
                SQL.identifier(new_name),
            )
        )
        cr.execute(
            "UPDATE ir_model_constraint SET name = %s WHERE name = %s",
            (new_name, name),
        )
    cr.execute(
        "SELECT indexname FROM pg_indexes "
        "WHERE tablename = %s AND strpos(indexname, %s) > 0",
        (table, old),
    )
    for (name,) in cr.fetchall():
        cr.execute(
            SQL(
                "ALTER INDEX %s RENAME TO %s",
                SQL.identifier(name),
                SQL.identifier(name.replace(old, new)),
            )
        )


def _rename_schema(cr) -> None:
    cr.execute(
        SQL(
            "ALTER TABLE %s RENAME TO %s",
            SQL.identifier(OLD_TABLE),
            SQL.identifier(NEW_TABLE),
        )
    )
    cr.execute(
        SQL(
            "ALTER SEQUENCE %s RENAME TO %s",
            SQL.identifier(f"{OLD_TABLE}_id_seq"),
            SQL.identifier(f"{NEW_TABLE}_id_seq"),
        )
    )
    _rename_table_objects(cr, NEW_TABLE, OLD_TABLE, NEW_TABLE)
    cr.execute(
        SQL(
            "ALTER TABLE %s RENAME COLUMN %s TO %s",
            SQL.identifier(REL_TABLE),
            SQL.identifier(OLD_COLUMN),
            SQL.identifier(NEW_COLUMN),
        )
    )
    # The relation table keeps its name, only the column part changes
    _rename_table_objects(cr, REL_TABLE, f"_{OLD_COLUMN}", f"_{NEW_COLUMN}")


def _rename_metadata(cr) -> None:
    for table, column in (
        ("ir_model", "model"),
        ("ir_model_fields", "model"),
        ("ir_model_fields", "relation"),
        ("ir_model_data", "model"),
        ("ir_ui_view", "model"),
        ("ir_act_window", "res_model"),
        ("ir_attachment", "res_model"),
        ("ir_filters", "model_id"),
    ):
        cr.execute(
            SQL(
                "UPDATE %s SET %s = %s WHERE %s = %s",
                SQL.identifier(table),
                SQL.identifier(column),
                NEW_MODEL,
                SQL.identifier(column),
                OLD_MODEL,
            )
        )
    for column in ("column1", "column2"):
        cr.execute(
            SQL(
                "UPDATE ir_model_fields SET %s = %s "
                "WHERE relation_table = %s AND %s = %s",
                SQL.identifier(column),
                NEW_COLUMN,
                REL_TABLE,
                SQL.identifier(column),
                OLD_COLUMN,
            )
        )
    # Keep the xmlids so -u updates the records instead of recreating them
    cr.execute(
        "UPDATE ir_model_data SET name = replace(name, %s, %s) "
        "WHERE module = 'tmc' AND strpos(name, %s) > 0",
        (OLD_TABLE, NEW_TABLE, OLD_TABLE),
    )
    cr.execute(
        "UPDATE ir_model_data SET name = replace(name, %s, %s) "
        "WHERE module = 'tmc' AND starts_with(name, %s)",
        ("institutional_classifier_", "classifier_", "institutional_classifier_"),
    )


def migrate(cr, version):
    if not _table_exists(cr, OLD_TABLE):
        _logger.warning("Table %s not found, skipping the rename", OLD_TABLE)
        return
    _rename_schema(cr)
    _rename_metadata(cr)
    _logger.info("Renamed model %s to %s", OLD_MODEL, NEW_MODEL)

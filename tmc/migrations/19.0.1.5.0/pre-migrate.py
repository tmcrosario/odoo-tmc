import logging

_logger = logging.getLogger(__name__)

FIELD_MODEL = "tmc.dependence_order"
OLD_FIELD = "institutional_classifier_ids"
NEW_FIELD = "classifier_ids"

# (model, old external id, new external id) in module tmc
XMLIDS = (
    (
        "ir.model.fields",
        "field_tmc_dependence_order__institutional_classifier_ids",
        "field_tmc_dependence_order__classifier_ids",
    ),
    (
        "ir.ui.menu",
        "tmc_menu_actual_nomenclator",
        "tmc_menu_documents_current_classifier",
    ),
    (
        "ir.ui.menu",
        "tmc_menu_previous_nomenclator",
        "tmc_menu_documents_previous_classifiers",
    ),
    (
        "ir.ui.menu",
        "tmc_menu_institutional_classifiers_nomenclators",
        "tmc_menu_classifier",
    ),
)


def _rename_field(cr) -> None:
    cr.execute(
        "UPDATE ir_model_fields SET name = %s WHERE model = %s AND name = %s "
        "AND NOT EXISTS (SELECT 1 FROM ir_model_fields "
        "WHERE model = %s AND name = %s)",
        (NEW_FIELD, FIELD_MODEL, OLD_FIELD, FIELD_MODEL, NEW_FIELD),
    )
    if not cr.rowcount:
        _logger.warning("Field %s not renamed, skipping", OLD_FIELD)
    else:
        _logger.info("Renamed field %s to %s", OLD_FIELD, NEW_FIELD)


def _rename_xmlids(cr) -> None:
    for model, old, new in XMLIDS:
        cr.execute(
            "UPDATE ir_model_data SET name = %s "
            "WHERE module = 'tmc' AND model = %s AND name = %s "
            "AND NOT EXISTS (SELECT 1 FROM ir_model_data "
            "WHERE module = 'tmc' AND name = %s)",
            (new, model, old, new),
        )
        if not cr.rowcount:
            _logger.warning("External id tmc.%s not renamed, skipping", old)
        else:
            _logger.info("Renamed external id tmc.%s to tmc.%s", old, new)


def migrate(cr, version):
    _rename_field(cr)
    _rename_xmlids(cr)

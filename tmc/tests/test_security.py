from odoo.exceptions import AccessError
from odoo.tests import common, tagged


@tagged("post_install", "-at_install")
class TestTmcSecurity(common.TransactionCase):
    # EPIC-015/TASK-005 — el orden de la escalera del privilegio GD debe ser
    # ESTRUCTURAL (Read Only -> User -> Manager por implicación), no producto del
    # desempate por id de res_groups.py (rank, sequence, id).
    #
    # Si esto se rompe, el widget de permisos (res_user_group_ids_field.js) borra
    # las opciones de MENOR nivel cuando una superior está implicada, y el dropdown
    # deja de ofrecer roles asignables. Fue el defecto de TASK-004 en ME y JUNCO:
    # ninguna suite lo vio, lo encontró una persona mirando un dropdown.
    #
    # NO relajar a "los 3 grupos están presentes": el bug NO era ausencia sino ORDEN.
    # El assert de ranks estrictamente crecientes es a propósito: falla también si
    # alguien "arregla" el orden con sequence en vez de la cadena de implicación.
    def test_privilege_ladder_order_is_structural(self):
        privilege = self.env.ref("tmc.res_groups_privilege_tmc")
        read_only = self.env.ref("tmc.group_read_only")
        user = self.env.ref("tmc.group_user")
        manager = self.env.ref("tmc.group_manager")

        hierarchy = self.env["res.groups"]._get_view_group_hierarchy()
        group_ids = hierarchy["privileges"][privilege.id]["group_ids"]
        self.assertEqual(
            group_ids,
            [read_only.id, user.id, manager.id],
            "la escalera GD debe ser Read Only -> User -> Manager",
        )

        ranks = [
            len(
                self.env["res.groups"].browse(gid).all_implied_ids & privilege.group_ids
            )
            for gid in group_ids
        ]
        self.assertEqual(
            ranks,
            [1, 2, 3],
            "el orden debe salir del rank (cadena real), no de sequence/id",
        )

    # Personal es un MODIFICADOR, no un rol: no debe entrar al privilegio
    # (el select excluyente lo volvería incompatible con User/Manager).
    def test_modifier_groups_have_no_privilege(self):
        self.assertFalse(self.env.ref("tmc.group_personal").privilege_id)

    def test_bank_fields_restricted_to_personal_and_manager(self):
        employee = self.env["tmc.hr.employee"].create(
            {"name": "Test", "bank_account_number": "1-23", "bank_branch": 20}
        )
        reader = common.new_test_user(
            self.env, login="tmc_bank_reader", groups="tmc.group_read_only"
        )
        personal = common.new_test_user(
            self.env, login="tmc_bank_personal", groups="tmc.group_personal"
        )
        manager = common.new_test_user(
            self.env, login="tmc_bank_gd_manager", groups="tmc.group_manager"
        )
        boss = common.new_test_user(
            self.env, login="tmc_bank_boss", groups="tmc.group_personal_manager"
        )
        admin = common.new_test_user(
            self.env, login="tmc_bank_admin", groups="tmc.group_user,base.group_system"
        )
        for field in ("bank_account_number", "bank_branch"):
            for user in (reader, personal, manager):
                with self.assertRaises(AccessError):
                    employee.with_user(user).read([field])
        for user in (boss, admin):
            self.assertEqual(employee.with_user(user).bank_account_number, "1-23")
            self.assertEqual(employee.with_user(user).bank_branch, 20)

    def test_only_manager_sets_added_to_classifier(self):
        dependence = self.env["tmc.dependence"].create({"name": "Test dependence"})
        user = common.new_test_user(
            self.env, login="tmc_nom_user", groups="tmc.group_user"
        )
        manager = common.new_test_user(
            self.env, login="tmc_nom_manager", groups="tmc.group_manager"
        )
        with self.assertRaises(AccessError):
            dependence.with_user(user).added_to_classifier = True
        dependence.with_user(manager).added_to_classifier = True
        self.assertTrue(dependence.added_to_classifier)

    # Wizards call report_action() as the user, which reads the report record
    def test_internal_user_can_launch_report_action(self):
        user = common.new_test_user(
            self.env, login="tmc_report_user", groups="base.group_user"
        )
        self.assertTrue(
            self.env["ir.actions.report"].with_user(user).has_access("read")
        )
        report = self.env.ref("tmc.action_dependence_document_topics_report")
        action = report.with_user(user).report_action(self.env["tmc.dependence"])
        self.assertEqual(action["report_name"], report.report_name)

    def test_document_and_employee_rights(self):
        def rights(model, group):
            user = common.new_test_user(
                self.env, login=f"tmc_acl_{group}_{model}", groups=f"tmc.{group}"
            )
            records = self.env[model].with_user(user)
            return [records.has_access(op) for op in ("write", "create", "unlink")]

        self.assertEqual(rights("tmc.document", "group_user"), [True, True, False])
        self.assertEqual(rights("tmc.document", "group_manager"), [True, True, False])
        self.assertEqual(
            rights("tmc.hr.employee", "group_personal"), [False, False, False]
        )

    def test_personal_menu_only_for_personal(self):
        menu = self.env.ref("tmc.menu_main_personal")
        for group, visible in (("group_manager", False), ("group_personal", True)):
            user = common.new_test_user(
                self.env, login=f"tmc_menu_{group}", groups=f"tmc.{group}"
            )
            ids = self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
            self.assertEqual(menu.id in ids, visible, group)

import unittest
from unittest.mock import Mock, patch

import gui


class LoggerTests(unittest.TestCase):
    def setUp(self):
        self.app = app = gui.LicenseLoggerGUI.__new__(gui.LicenseLoggerGUI)
        app.refresh_table = Mock()
        app._show_projects = Mock()
        app.config = {"mysql": {**gui.DEFAULT_DB, "user": "tester", "password": "encrypted"}}
        for name in ("LicenseStorage", "save_config", "connection_options"):
            mocked = patch.object(gui, name)
            setattr(self, name, mocked.start())
            self.addCleanup(mocked.stop)

    def test_failed_reconnect(self):
        self.LicenseStorage.return_value.initialize.side_effect = OSError()
        with self.assertRaises(OSError):
            self.app.connect(self.app.config["mysql"].copy(), True, reuse_password=True)
        self.save_config.assert_not_called()
        self.assertEqual(self.app.config["mysql"]["password"], "encrypted")

    def test_reconnect_preserves_password(self):
        self.connection_options.return_value = {"password": "dummy"}
        self.app.connect(self.app.config["mysql"].copy(), True, reuse_password=True)
        self.assertEqual(self.LicenseStorage.call_args.args[0]["password"], "dummy")
        self.assertEqual(self.save_config.call_args.args[0]["mysql"]["password"], "encrypted")

    def test_changed_server(self):
        with self.assertRaises(ValueError):
            self.app.connect({**self.app.config["mysql"], "host": "other"}, True, reuse_password=True)
        self.connection_options.assert_not_called()
        self.LicenseStorage.assert_not_called()


class PowerShellTests(unittest.TestCase):
    def simulated_activation(self, install_body):
        import activation
        # Replace all CIM operations with local test functions.
        script = activation.ACTIVATE.replace("Get-CimInstance", "Read-TestProduct").replace(
            "Invoke-CimMethod", "Invoke-TestMethod")
        stubs = """
        $script:status = 0
        function Read-TestProduct {
            [pscustomobject]@{ID='demo'; PartialProductKey='ABCDE'; LicenseStatus=$script:status}
        }
        function Invoke-TestMethod {
            param($InputObject, $MethodName, $Arguments)
            if ($MethodName -eq 'InstallProductKey') { INSTALL_BODY }
            if ($MethodName -eq 'Activate') { $script:status = 1 }
        }
        """.replace("INSTALL_BODY", install_body)
        return activation.powershell(stubs + script, "AAAAA-AAAAA-AAAAA-AAAAA-ABCDE\n")

    def test_missing_return_values_still_verify(self):
        self.assertEqual(self.simulated_activation("return"), "ACTIVE")

    def test_explicit_install_failure_stops_activation(self):
        result = self.simulated_activation("[pscustomobject]@{ReturnValue=5}")
        self.assertIn("Installing the product key|0x00000005", result)


class ActivationTests(unittest.TestCase):
    def setUp(self):
        import activation
        self.activation = activation
        self.key = "AAAAA-" * 4 + "ABCDE"
        self.db = gui.LicenseStorage({})
        transaction = patch.object(self.db, "transaction")
        self.cur = transaction.start().return_value.__enter__.return_value
        self.addCleanup(transaction.stop)
        self.cur.fetchone.return_value = {"ID": 1, "License": self.key}
        admin = patch("activation.ctypes.windll.shell32.IsUserAnAdmin", return_value=1)
        self.admin = admin.start()
        self.addCleanup(admin.stop)
        shell = patch("activation.powershell")
        self.shell = shell.start()
        self.addCleanup(shell.stop)

    def attempt(self):
        return self.db.activate_next("demo", 1, self.key, "BIOS", gui.activate_windows)

    def test_startup(self):
        self.shell.return_value = "ABCDE"
        self.assertEqual(self.activation.startup_keys(), ["ABCDE"])
        self.shell.assert_called_once()
        self.assertNotIn("InstallProductKey", self.shell.call_args.args[0])

    def test_success(self):
        self.shell.return_value = "ACTIVE"
        self.assertEqual(self.attempt(), "Used")
        self.assertEqual(self.cur.execute.call_args.args[1], ("Used", "BIOS", "demo", 1))

    def test_blocked(self):
        self.shell.return_value = "0xC004C003"
        self.assertEqual(self.attempt(), "Expired")
        self.assertEqual(self.cur.execute.call_args.args[1], ("Expired", "", "demo", 1))

    def test_unknown(self):
        for value in ("ERROR", "UNVERIFIED", "0x80072EE7"):
            self.cur.execute.reset_mock()
            self.shell.return_value = value
            with self.assertRaises(RuntimeError):
                self.attempt()
            self.cur.execute.assert_called_once()

    def test_diagnostics_leave_inventory_unchanged(self):
        for result, detail in [
            ("NO_MATCH", "did not report"),
            ("AMBIGUOUS", "Multiple Windows products"),
            ("STATUS 0 0xC004F012", "0xC004F012"),
            ("FAILED|Installing the product key|0x00000005|RuntimeException", "Installing the product key"),
        ]:
            with self.subTest(result=result):
                self.cur.execute.reset_mock()
                self.shell.return_value = result
                with self.assertRaisesRegex(RuntimeError, detail):
                    self.attempt()
                self.cur.execute.assert_called_once()

    def test_stale(self):
        self.cur.fetchone.return_value = None
        with self.assertRaises(ValueError):
            self.attempt()
        self.shell.assert_not_called()

    def test_admin_required(self):
        self.admin.return_value = 0
        with self.assertRaises(PermissionError):
            self.attempt()
        self.shell.assert_not_called()

    def test_invalid_key(self):
        with self.assertRaises(ValueError):
            gui.activate_windows("bad")
        self.shell.assert_not_called()

    def test_button(self):
        app = gui.LicenseLoggerGUI.__new__(gui.LicenseLoggerGUI)
        app.root = Mock()
        app.activate_btn = Mock()
        app.busy = False
        app.project_var = Mock()
        app.project_var.get.return_value = "demo"
        app.visible_rows = [{"ID": 1, "License": self.key, "Status": "Unused"}]
        app.storage = Mock()
        app.storage.getSerialNumber.return_value = "BIOS"
        app.storage.activate_next.return_value = "Used"
        app.activation_worker = Mock()
        app.refresh_table = Mock()
        def submit(fn):
            future = Mock()
            future.result.return_value = fn()
            return future
        app.activation_worker.submit.side_effect = submit
        with patch("gui.messagebox") as dialogs:
            app.activate()
            dialogs.showinfo.assert_called_once()
        app.storage.activate_next.assert_called_once_with("demo", 1, self.key, "BIOS", gui.activate_windows)
        app.refresh_table.assert_called_once()
        self.assertFalse(app.busy)

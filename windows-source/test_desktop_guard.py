"""Offline validation of the desktop request guard; no actual UI operations."""
import pathlib
import runpy
import unittest

normalize = runpy.run_path(str(pathlib.Path(__file__).resolve().parent / "jarvis/pc_control/action_schema.py"))["normalize_desktop_action"]

class GuardTests(unittest.TestCase):
    def test_named_private_fields(self):
        for field in ("Password", "OTP", "API key", "Card number", "Security code"):
            with self.subTest(field=field):
                self.assertIsNone(normalize({"operation":"type_into_control","label":field,"text":"example"})[0])
    def test_picker_preserves_discriminator(self):
        for mode in ("open", "save"):
            with self.subTest(mode=mode):
                out, error = normalize({"operation":"file_picker","path":"example.txt","action":mode})
                self.assertIsNone(error)
                self.assertEqual(out["action"],"DESKTOP_CONTROL")
                self.assertEqual(out["picker_action"],mode)
    def test_invalid_picker_action(self):
        self.assertIsNone(normalize({"operation":"file_picker","path":"example.txt","action":"delete"})[0])
    def test_ordinary_field(self):
        self.assertIsNone(normalize({"operation":"type_into_control","label":"Search","text":"example"})[1])
    def test_boolean_coordinate(self):
        self.assertIsNone(normalize({"operation":"click","x":True,"y":3})[0])

if __name__ == "__main__":
    unittest.main(verbosity=2)

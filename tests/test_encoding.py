import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("twig", ROOT / "twig.py")
twig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(twig)


class EncodingTests(unittest.TestCase):
    def test_admin_file_is_opened_and_saved_through_gio(self):
        file = Mock(spec=twig.Gio.File)
        file.is_native.return_value = False
        file.load_contents.return_value = (True, b"[Desktop Entry]\nName=Caf\xe9\n", None)
        app = Mock()

        twig.TwigApp.do_open(app, [file], 1, "")

        app.open_window.assert_called_once_with(file)
        location = twig.editor_location(file)
        self.assertIs(location, file)
        file.get_path.assert_not_called()
        text, encoding = twig.read_text_file(location)
        self.assertEqual(text, "[Desktop Entry]\nName=Café\n")
        self.assertEqual(encoding, "latin-1")
        self.assertEqual(twig.write_text_file(location, text + "Icon=twig\n", encoding), encoding)
        file.replace_contents.assert_called_once_with(
            b"[Desktop Entry]\nName=Caf\xe9\nIcon=twig\n",
            None, False, twig.Gio.FileCreateFlags.NONE, None,
        )

    def test_latin1_file_saves_as_utf8_when_text_needs_unicode(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.txt"
            path.write_bytes("caf\xe9".encode("latin-1"))

            text, encoding = twig.read_text_file(path)
            self.assertEqual(text, "café")
            self.assertEqual(encoding, "latin-1")

            new_encoding = twig.write_text_file(path, text + " 🌿", encoding)

            self.assertEqual(new_encoding, "utf-8")
            self.assertEqual(path.read_text(encoding="utf-8"), "café 🌿")

    def test_latin1_file_keeps_latin1_when_possible(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.txt"
            path.write_bytes("caf\xe9".encode("latin-1"))

            text, encoding = twig.read_text_file(path)
            new_encoding = twig.write_text_file(path, text + "!", encoding)

            self.assertEqual(new_encoding, "latin-1")
            self.assertEqual(path.read_bytes(), "café!".encode("latin-1"))


if __name__ == "__main__":
    unittest.main()

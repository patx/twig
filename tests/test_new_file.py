import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


source = Path(__file__).resolve().parents[1] / "twig.py"
spec = importlib.util.spec_from_file_location("twig", source)
twig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(twig)


@unittest.skipUnless(twig.Gtk.init_check()[0], "requires a graphical display")
class NewFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = twig.TwigApp([])
        cls.app.register(None)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "new notes.txt"
        errors = patch.object(twig.TwigWindow, "show_error", autospec=True)
        self.error = errors.start()
        self.addCleanup(errors.stop)
        self.window = self.app.open_window(self.path)
        self.addCleanup(self.window.destroy)

    def test_named_buffer_creates_on_first_save(self):
        self.error.assert_not_called()
        self.assertFalse(self.path.exists())
        self.assertTrue(self.window.save())
        self.assertEqual(self.path.read_bytes(), b"")
        self.window.buffer.set_text("second save")
        self.assertTrue(self.window.save())
        self.assertEqual(self.path.read_text(), "second save")

    def test_first_save_preserves_a_file_created_by_someone_else(self):
        self.path.write_text("written elsewhere")
        self.window.buffer.set_text("my draft")
        self.assertFalse(self.window.save())
        self.assertEqual(self.path.read_text(), "written elsewhere")

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch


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

    def test_cancel_keeps_unsaved_edits_and_discard_is_destructive(self):
        self.window.buffer.set_text("keep this")
        self.window.buffer.set_modified(True)
        def cancel(dialog):
            self.assertEqual(dialog.get_default_widget(), dialog.get_widget_for_response(twig.Gtk.ResponseType.CANCEL))
            discard = dialog.get_widget_for_response(twig.Gtk.ResponseType.NO)
            self.assertTrue(discard.get_style_context().has_class("destructive-action"))
            return twig.Gtk.ResponseType.CANCEL

        with patch.object(twig.Gtk.MessageDialog, "run", cancel):
            self.assertFalse(self.window.confirm_save())
        self.assertTrue(self.window.buffer.get_modified())
        self.assertFalse(self.path.exists())

    def test_jump_dialog_buttons_and_enter(self):
        self.window.buffer.set_text("one\ntwo\nthree")
        with patch.object(self.window, "jump_to_line") as jump:
            for response in (twig.Gtk.ResponseType.CLOSE, twig.Gtk.ResponseType.OK, None):
                dialog = twig.JumpToDialog(self.window)
                dialog.show_all()
                dialog.line_entry.set_value(2)
                if response is None:
                    dialog.line_entry.emit("activate")
                else:
                    dialog.get_widget_for_response(response).clicked()
                if response == twig.Gtk.ResponseType.CLOSE:
                    jump.assert_not_called()
                else:
                    jump.assert_called_once_with(2)
                jump.reset_mock()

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

    def test_open_mounts_an_unmounted_uri_and_retries(self):
        file = Mock(spec=twig.Gio.File)
        file.is_native.return_value = False
        file.get_basename.return_value = "example.desktop"
        file.get_uri.return_value = "admin:///usr/share/applications/example.desktop"
        not_mounted = twig.GLib.Error.new_literal(
            twig.Gio.io_error_quark(), "The specified location is not mounted",
            twig.Gio.IOErrorEnum.NOT_MOUNTED,
        )
        contents = "[Desktop Entry]\nName=Example\n"
        file.load_contents.side_effect = [not_mounted, (True, contents.encode(), None)]

        window = self.app.open_window(file)
        self.addCleanup(window.destroy)
        _, operation, _, callback = file.mount_enclosing_volume.call_args.args
        self.assertIsInstance(operation, twig.Gtk.MountOperation)
        self.assertFalse(window.view.get_editable())
        self.assertFalse(window.save())

        result = Mock()
        callback(file, result)

        file.mount_enclosing_volume_finish.assert_called_once_with(result)
        self.assertEqual(file.load_contents.call_count, 2)
        self.assertTrue(window.view.get_editable())
        start, end = window.buffer.get_bounds()
        self.assertEqual(window.buffer.get_text(start, end, True), contents)
        self.error.assert_not_called()

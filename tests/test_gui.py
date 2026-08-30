"""Unit tests for Word2EPUB GUI controller, state model, and conversion bindings."""

from pathlib import Path
import unittest
import zipfile

from word2epub.gui import GuiController, GuiFileItem
from word2epub.models import BookMetadata


class TestGuiController(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_dir = Path(__file__).parent
        cls.fixtures_dir = cls.base_dir / "fixtures"
        cls.output_dir = cls.base_dir / "output"
        cls.output_dir.mkdir(parents=True, exist_ok=True)

    def test_01_add_files_and_detect_titles(self):
        """Test adding files to GUI controller automatically detects titles and suggests book title."""
        controller = GuiController()
        files = [
            self.fixtures_dir / "01_introduccion.docx",
            self.fixtures_dir / "02_redes_neuronales.docx",
        ]
        added = controller.add_files(files)
        self.assertEqual(added, 2)
        self.assertEqual(len(controller.items), 2)
        self.assertEqual(controller.items[0].detected_title, "Capítulo 1: Introducción a la Inteligencia Artificial")
        self.assertEqual(controller.items[1].detected_title, "Capítulo 2: Redes Neuronales y Deep Learning")
        self.assertEqual(controller.book_title, "Capítulo 1: Introducción a la Inteligencia Artificial")

    def test_02_reorder_and_remove(self):
        """Test moving items up/down and removing items."""
        controller = GuiController()
        controller.add_files([
            self.fixtures_dir / "01_introduccion.docx",
            self.fixtures_dir / "02_redes_neuronales.docx",
            self.fixtures_dir / "03_conclusiones.docx",
        ])

        # Move 03_conclusiones (index 2) up to index 1
        new_idx = controller.move_up(2)
        self.assertEqual(new_idx, 1)
        self.assertEqual(controller.items[1].file_path.name, "03_conclusiones.docx")

        # Move 01_introduccion (index 0) down to index 1
        new_idx = controller.move_down(0)
        self.assertEqual(new_idx, 1)
        self.assertEqual(controller.items[1].file_path.name, "01_introduccion.docx")

        # Remove item at index 0
        removed = controller.remove_item(0)
        self.assertTrue(removed)
        self.assertEqual(len(controller.items), 2)

        # Clear
        controller.clear()
        self.assertEqual(len(controller.items), 0)

    def test_03_add_folder(self):
        """Test adding folder with natural sort order."""
        controller = GuiController()
        added = controller.add_folder(self.fixtures_dir)
        self.assertGreaterEqual(added, 4)
        names = [item.file_path.name for item in controller.items]
        self.assertEqual(
            names[:4],
            ["01_introduccion.docx", "02_redes_neuronales.docx", "03_conclusiones.docx", "10_apendice.docx"]
        )

    def test_04_gui_controller_execution(self):
        """Test executing conversion from GUI controller state."""
        out_epub = self.output_dir / "test_gui_converted.epub"
        if out_epub.exists():
            out_epub.unlink()

        controller = GuiController()
        controller.add_files([
            self.fixtures_dir / "01_introduccion.docx",
            self.fixtures_dir / "02_redes_neuronales.docx",
        ])
        controller.book_title = "Manual de IA desde GUI"
        controller.author = "Desarrollador GUI"
        controller.output_epub_path = out_epub

        result = controller.execute_conversion()
        self.assertTrue(result.success, f"Error: {result.error_message}")
        self.assertTrue(out_epub.exists())

        with zipfile.ZipFile(out_epub, "r") as zf:
            nav_content = zf.read("OEBPS/nav.xhtml").decode("utf-8")
            self.assertIn("Capítulo 1: Introducción a la Inteligencia Artificial", nav_content)
            self.assertIn("Capítulo 2: Redes Neuronales y Deep Learning", nav_content)


if __name__ == "__main__":
    unittest.main()

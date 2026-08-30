"""Unit and Integration tests for Word2EPUB."""

import os
from pathlib import Path
import subprocess
import sys
import unittest
import zipfile
import xml.etree.ElementTree as ET

from word2epub.docx_reader import extract_docx_title, convert_docx_to_chapter
from word2epub.merger import convert_and_merge
from word2epub.models import BookMetadata
from word2epub.utils import resolve_input_files, natural_sort_key


class TestWord2Epub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_dir = Path(__file__).parent
        cls.fixtures_dir = cls.base_dir / "fixtures"
        cls.output_dir = cls.base_dir / "output"
        cls.output_dir.mkdir(parents=True, exist_ok=True)

    def test_01_title_extraction(self):
        """Test title extraction priorities across different documents."""
        t1 = extract_docx_title(self.fixtures_dir / "01_introduccion.docx")
        self.assertEqual(t1, "Capítulo 1: Introducción a la Inteligencia Artificial")

        t2 = extract_docx_title(self.fixtures_dir / "02_redes_neuronales.docx")
        self.assertEqual(t2, "Capítulo 2: Redes Neuronales y Deep Learning")

        t3 = extract_docx_title(self.fixtures_dir / "03_conclusiones.docx")
        self.assertEqual(t3, "Capítulo 3: Conclusiones y Futuro de la IA")

        t10 = extract_docx_title(self.fixtures_dir / "10_apendice.docx")
        self.assertEqual(t10, "Apéndice: Glosario de Términos")

    def test_02_natural_sorting(self):
        """Test natural sorting handles numbers correctly (1, 2, 3, 10)."""
        files = resolve_input_files([self.fixtures_dir], sort_mode="natural")
        names = [f.name for f in files]
        self.assertEqual(
            names,
            ["01_introduccion.docx", "02_redes_neuronales.docx", "03_conclusiones.docx", "10_apendice.docx"]
        )

    def test_03_single_docx_conversion(self):
        """Test converting a single docx to EPUB."""
        out_epub = self.output_dir / "test_single.epub"
        if out_epub.exists():
            out_epub.unlink()

        result = convert_and_merge(
            inputs=[self.fixtures_dir / "01_introduccion.docx"],
            output_path=out_epub,
            metadata=BookMetadata(author="Dra. Elena Ramos")
        )

        self.assertTrue(result.success, f"Error: {result.error_message}")
        self.assertTrue(out_epub.exists())
        self.assertEqual(result.chapter_count, 1)

        # Inspect EPUB zip container
        with zipfile.ZipFile(out_epub, "r") as zf:
            namelist = zf.namelist()
            self.assertEqual(namelist[0], "mimetype")
            self.assertEqual(zf.read("mimetype").decode("utf-8"), "application/epub+zip")
            self.assertIn("META-INF/container.xml", namelist)
            self.assertIn("OEBPS/content.opf", namelist)
            self.assertIn("OEBPS/nav.xhtml", namelist)
            self.assertIn("OEBPS/toc.ncx", namelist)
            self.assertIn("OEBPS/styles.css", namelist)
            self.assertIn("OEBPS/chapter_001.xhtml", namelist)

    def test_04_multi_docx_merge_and_toc(self):
        """Test merging multiple docx files and verifying full TOC & assets."""
        out_epub = self.output_dir / "test_merged_book.epub"
        if out_epub.exists():
            out_epub.unlink()

        metadata = BookMetadata(
            title="Manual Completo de Inteligencia Artificial",
            author="Equipo Word2EPUB",
            language="es",
            nested_toc=True,
            include_visual_toc=True,
        )

        result = convert_and_merge(
            inputs=[self.fixtures_dir / "*.docx"],
            output_path=out_epub,
            metadata=metadata,
            sort_mode="natural"
        )

        self.assertTrue(result.success, f"Error: {result.error_message}")
        self.assertTrue(out_epub.exists())
        self.assertEqual(result.chapter_count, 4)
        self.assertGreaterEqual(result.total_images, 1)

        with zipfile.ZipFile(out_epub, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("OEBPS/chapter_001.xhtml", namelist)
            self.assertIn("OEBPS/chapter_002.xhtml", namelist)
            self.assertIn("OEBPS/chapter_003.xhtml", namelist)
            self.assertIn("OEBPS/chapter_004.xhtml", namelist)
            self.assertIn("OEBPS/toc.xhtml", namelist)

            # Check nav.xhtml contains all chapter titles
            nav_content = zf.read("OEBPS/nav.xhtml").decode("utf-8")
            self.assertIn("Capítulo 1: Introducción a la Inteligencia Artificial", nav_content)
            self.assertIn("Capítulo 2: Redes Neuronales y Deep Learning", nav_content)
            self.assertIn("Capítulo 3: Conclusiones y Futuro de la IA", nav_content)
            self.assertIn("Apéndice: Glosario de Términos", nav_content)

            # Check sub-headings in nav.xhtml (nested TOC)
            self.assertIn("1.1 Antecedentes Históricos", nav_content)
            self.assertIn("2.1 Perceptrón Multicapa", nav_content)

            # Check toc.ncx contains docTitle and navPoints
            ncx_content = zf.read("OEBPS/toc.ncx").decode("utf-8")
            self.assertIn("Manual Completo de Inteligencia Artificial", ncx_content)
            self.assertIn("Capítulo 1: Introducción a la Inteligencia Artificial", ncx_content)

            # Check image was included in OEBPS/images/
            images = [n for n in namelist if n.startswith("OEBPS/images/")]
            self.assertGreaterEqual(len(images), 1)

    def test_05_cli_execution(self):
        """Test invoking the CLI via subprocess."""
        out_epub = self.output_dir / "test_cli_output.epub"
        if out_epub.exists():
            out_epub.unlink()

        cmd = [
            sys.executable,
            "-m", "word2epub",
            str(self.fixtures_dir / "01_introduccion.docx"),
            str(self.fixtures_dir / "02_redes_neuronales.docx"),
            "-o", str(out_epub),
            "-t", "Libro CLI Test",
            "-a", "Test Bot",
            "--lang", "es"
        ]

        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, f"CLI stderr: {proc.stderr}\nCLI stdout: {proc.stdout}")
        self.assertTrue(out_epub.exists())



if __name__ == "__main__":
    unittest.main()

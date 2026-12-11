import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from desktop_app import library_manager


class BarcodeGenerationTests(unittest.TestCase):
    def test_isbn_10_conversion_and_isbn_13_validation(self):
        self.assertEqual(library_manager.isbn_to_ean13("0-306-40615-2"), "9780306406157")
        self.assertEqual(library_manager.isbn_to_ean13("9780306406157"), "9780306406157")
        with self.assertRaisesRegex(ValueError, "check digit"):
            library_manager.isbn_to_ean13("0306406153")
        with self.assertRaisesRegex(ValueError, "valid ISBN"):
            library_manager.isbn_to_ean13("9780306406158")

    def test_generate_button_confirms_success_after_adding_barcode(self):
        status = Mock()
        manager = SimpleNamespace(
            forms={"book": {"status": status}},
            _get_value=Mock(side_effect=("0306406152", "Book One")),
        )
        with (
            patch.object(library_manager, "append_barcode_to_pdf", return_value=1),
            patch.object(library_manager.messagebox, "showinfo") as show_info,
        ):
            library_manager.LibraryManager._generate_barcode(manager)

        show_info.assert_called_once_with(
            "Barcode generated",
            f"Barcode generated and added to {library_manager.BARCODE_PDF_FILE.name}.",
            parent=manager,
        )

    def test_appending_entries_preserves_history_and_rebuilds_the_pdf(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            pdf_path = directory / "brownlibrary_barcodes_FORPRINT.PDF"
            history_path = directory / "brownlibrary_barcodes_FORPRINT.json"

            first_count = library_manager.append_barcode_to_pdf(
                "0306406152", "Book One", pdf_path, history_path
            )
            second_count = library_manager.append_barcode_to_pdf(
                "9780306406157", "Book Two", pdf_path, history_path
            )

            history = json.loads(history_path.read_text(encoding="utf-8"))
            pdf_bytes = pdf_path.read_bytes()

        self.assertEqual(first_count, 1)
        self.assertEqual(second_count, 2)
        self.assertEqual([entry["title"] for entry in history], ["Book One", "Book Two"])
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf_bytes)), 1)

    def test_generated_pdf_uses_one_page_per_sixty_labels(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            entries = [
                {
                    "isbn": "0306406152",
                    "ean13": "9780306406157",
                    "title": f"Book {number}",
                }
                for number in range(61)
            ]
            one_page_path = directory / "one-page.PDF"
            two_page_path = directory / "two-pages.PDF"
            one_page_count = library_manager.generate_barcode_pdf(entries[:60], one_page_path)
            two_page_count = library_manager.generate_barcode_pdf(entries, two_page_path)
            one_page_bytes = one_page_path.read_bytes()
            two_page_bytes = two_page_path.read_bytes()

        self.assertEqual(one_page_count, 1)
        self.assertEqual(two_page_count, 2)
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", one_page_bytes)), 1)
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", two_page_bytes)), 2)

    def test_missing_reportlab_shows_dependency_guidance_without_writing_files(self):
        real_import = __import__

        def import_without_reportlab(name, *args, **kwargs):
            if name == "reportlab" or name.startswith("reportlab."):
                raise ModuleNotFoundError("No module named 'reportlab'", name="reportlab")
            return real_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            with patch("builtins.__import__", side_effect=import_without_reportlab):
                with self.assertRaisesRegex(ValueError, "requires ReportLab"):
                    library_manager.append_barcode_to_pdf(
                        "0306406152",
                        "Book",
                        directory / "barcodes.PDF",
                        directory / "history.json",
                    )
            self.assertFalse((directory / "barcodes.PDF").exists())
            self.assertFalse((directory / "history.json").exists())

    def test_existing_pdf_without_history_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            pdf_path = directory / "existing.PDF"
            history_path = directory / "missing.json"
            original_bytes = b"previous PDF data"
            pdf_path.write_bytes(original_bytes)

            with self.assertRaisesRegex(ValueError, "left unchanged"):
                library_manager.append_barcode_to_pdf(
                    "0306406152", "Book", pdf_path, history_path
                )

            self.assertEqual(pdf_path.read_bytes(), original_bytes)


if __name__ == "__main__":
    unittest.main()

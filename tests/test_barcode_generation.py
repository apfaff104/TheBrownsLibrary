import csv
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

    def test_generate_button_replaces_entered_isbn_10_after_success(self):
        status = Mock()
        identifier_entry = SimpleNamespace(
            cget=Mock(return_value="normal"),
            configure=Mock(),
        )
        manager = SimpleNamespace(
            forms={"book": {"status": status, "identifier_entry": identifier_entry, "editing_identifier": None}},
            _get_value=Mock(side_effect=("0306406152", "Book One")),
            _set_value=Mock(),
            _mark_repository_changes_pending=Mock(),
        )
        with (
            patch.object(library_manager, "append_barcode_to_pdf", return_value=1),
            patch.object(library_manager, "replace_book_identifier_in_csv", side_effect=(False, False)) as replace_identifier,
            patch.object(library_manager.messagebox, "showinfo") as show_info,
        ):
            library_manager.LibraryManager._generate_barcode(manager)

        manager._set_value.assert_called_once_with("book", "identifier", "9780306406157")
        replace_identifier.assert_called_once_with("0306406152", "9780306406157", dry_run=True)
        show_info.assert_called_once_with(
            "Barcode generated",
            f"Barcode generated and added to {library_manager.BARCODE_PDF_FILE.name}.",
            parent=manager,
        )

    def test_barcode_generation_updates_saved_book_and_checkout_identifiers(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            catalog_path = directory / "catalog.csv"
            checkout_path = directory / "checkouts.csv"
            with patch.object(library_manager, "CSV_FILE", catalog_path), patch.object(
                library_manager, "CHECKOUT_CSV_FILE", checkout_path
            ):
                library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "book",
                    {"title": "Book One", "identifier": "0306406152", "quantity": "1"},
                )
                with checkout_path.open("w", newline="", encoding="utf-8") as checkout_file:
                    writer = csv.DictWriter(checkout_file, fieldnames=library_manager.CHECKOUT_HEADERS)
                    writer.writeheader()
                    writer.writerow({
                        "Action": "Check out",
                        "ISBN/UPC": "0306406152",
                        "Title": "Book One",
                        "Checkout Date": "2026-12-11",
                        "Name of Person Checking Out": "Reader",
                        "Contact Email": "reader@example.invalid",
                    })

                updated = library_manager.replace_book_identifier_in_csv(
                    "0306406152", "9780306406157"
                )
                with catalog_path.open(newline="", encoding="utf-8-sig") as catalog_file:
                    catalog_row = next(csv.DictReader(catalog_file))
                with checkout_path.open(newline="", encoding="utf-8-sig") as checkout_file:
                    checkout_row = next(csv.DictReader(checkout_file))
                latest_checkout = library_manager.get_latest_checkout("9780306406157")

        self.assertTrue(updated)
        self.assertEqual(catalog_row["ISBN"], "9780306406157")
        self.assertEqual(checkout_row["ISBN/UPC"], "9780306406157")
        self.assertEqual(checkout_row["Name of Person Checking Out"], "Reader")
        self.assertEqual(latest_checkout["Name of Person Checking Out"], "Reader")

    def test_identifier_replacement_refuses_a_conflicting_isbn_13(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_path = Path(temporary_directory) / "catalog.csv"
            with patch.object(library_manager, "CSV_FILE", catalog_path):
                library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "book",
                    {"title": "ISBN-10 book", "identifier": "0306406152"},
                )
                library_manager.append_item_to_csv(
                    "book",
                    {"title": "ISBN-13 book", "identifier": "9780306406157"},
                )

                with self.assertRaisesRegex(ValueError, "already assigned"):
                    library_manager.replace_book_identifier_in_csv(
                        "0306406152", "9780306406157"
                    )

                with catalog_path.open(newline="", encoding="utf-8-sig") as catalog_file:
                    rows = list(csv.DictReader(catalog_file))

        self.assertEqual(rows[0]["ISBN"], "0306406152")
        self.assertEqual(rows[1]["ISBN"], "9780306406157")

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
        self.assertEqual([entry["isbn"] for entry in history], ["9780306406157", "9780306406157"])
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

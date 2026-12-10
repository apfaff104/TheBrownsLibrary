import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_app import library_manager


class VinylTracklistTests(unittest.TestCase):
    def test_schema_migration_and_vinyl_save_preserve_track_lists(self):
        track_columns = ["side_A", "side_B", "side_2A", "side_2B"]
        old_headers = [header for header in library_manager.CSV_HEADERS if header not in track_columns]

        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            existing_book = {
                "Type": "Book",
                "Book Title": "Existing Book",
                "ISBN": "9780000000001",
                "Tags": "Fantasy",
            }
            with catalog_file.open("w", newline="", encoding="utf-8") as catalog:
                writer = csv.DictWriter(catalog, fieldnames=old_headers)
                writer.writeheader()
                writer.writerow(existing_book)

            with patch.object(library_manager, "CSV_FILE", catalog_file):
                headers = library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "vinyl",
                    {
                        "title": "Test Album",
                        "side_a": "Opening - Second Song",
                        "side_b": "Closing Song",
                        "side_2a": "Third Disk Opening",
                        "side_2b": "Third Disk Closing",
                    },
                )

            with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                reader = csv.DictReader(catalog)
                rows = list(reader)
                final_headers = reader.fieldnames

        self.assertTrue(all(column in headers for column in track_columns))
        self.assertTrue(all(column in final_headers for column in track_columns))
        self.assertEqual(rows[0]["Book Title"], "Existing Book")
        self.assertEqual(rows[1]["Type"], "Vinyl")
        self.assertEqual(rows[1]["side_A"], "Opening - Second Song")
        self.assertEqual(rows[1]["side_B"], "Closing Song")
        self.assertEqual(rows[1]["side_2A"], "Third Disk Opening")
        self.assertEqual(rows[1]["side_2B"], "Third Disk Closing")


if __name__ == "__main__":
    unittest.main()

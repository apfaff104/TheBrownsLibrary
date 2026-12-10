import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_app import library_manager


class VinylTracklistTests(unittest.TestCase):
    def test_schema_migration_and_vinyl_save_preserve_track_lists(self):
        track_columns = ["side_A", "side_B", "side_C", "side_D", "side_E", "side_F", "side_G", "side_H"]
        old_headers = [header for header in library_manager.CSV_HEADERS if header not in track_columns]
        old_headers.extend(["side_A", "side_B", "side_2A", "side_2B", "side_3A", "side_3B"])

        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            existing_book = {
                "Type": "Book",
                "Book Title": "Existing Book",
                "ISBN": "9780000000001",
                "Tags": "Fantasy",
            }
            legacy_vinyl = {
                "Type": "Vinyl",
                "Book Title": "Legacy Multi-Disc Album",
                "side_A": "Legacy Side A",
                "side_B": "Legacy Side B",
                "side_2A": "Legacy Side C",
                "side_2B": "Legacy Side D",
                "side_3A": "Legacy Side E",
                "side_3B": "Legacy Side F",
            }
            with catalog_file.open("w", newline="", encoding="utf-8") as catalog:
                writer = csv.DictWriter(catalog, fieldnames=old_headers)
                writer.writeheader()
                writer.writerow(existing_book)
                writer.writerow(legacy_vinyl)

            with patch.object(library_manager, "CSV_FILE", catalog_file):
                headers = library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "vinyl",
                    {
                        "title": "Test Album",
                        "side_a": "Side A Opening",
                        "side_b": "Side B Closing",
                        "side_c": "Side C Opening",
                        "side_d": "Side D Closing",
                        "side_e": "Side E Opening",
                        "side_f": "Side F Closing",
                        "side_g": "Side G Opening",
                        "side_h": "Side H Closing",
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
        self.assertEqual(rows[1]["side_A"], "Legacy Side A")
        self.assertEqual(rows[1]["side_B"], "Legacy Side B")
        self.assertEqual(rows[1]["side_C"], "Legacy Side C")
        self.assertEqual(rows[1]["side_D"], "Legacy Side D")
        self.assertEqual(rows[1]["side_E"], "Legacy Side E")
        self.assertEqual(rows[1]["side_F"], "Legacy Side F")
        self.assertTrue(not set(("side_2A", "side_2B", "side_3A", "side_3B")) & set(final_headers))
        self.assertEqual(rows[2]["Type"], "Vinyl")
        self.assertEqual(rows[2]["side_A"], "Side A Opening")
        self.assertEqual(rows[2]["side_B"], "Side B Closing")
        self.assertEqual(rows[2]["side_C"], "Side C Opening")
        self.assertEqual(rows[2]["side_D"], "Side D Closing")
        self.assertEqual(rows[2]["side_E"], "Side E Opening")
        self.assertEqual(rows[2]["side_F"], "Side F Closing")
        self.assertEqual(rows[2]["side_G"], "Side G Opening")
        self.assertEqual(rows[2]["side_H"], "Side H Closing")

    def test_disk_count_limits_track_fields_and_saved_tracklists(self):
        self.assertEqual(
            library_manager.vinyl_track_fields_for_disk_count("1"),
            {"side_a", "side_b"},
        )
        self.assertEqual(
            library_manager.vinyl_track_fields_for_disk_count("2"),
            {"side_a", "side_b", "side_c", "side_d"},
        )
        self.assertEqual(
            library_manager.vinyl_track_fields_for_disk_count("3"),
            {"side_a", "side_b", "side_c", "side_d", "side_e", "side_f"},
        )
        self.assertEqual(
            library_manager.vinyl_track_fields_for_disk_count("4"),
            {"side_a", "side_b", "side_c", "side_d", "side_e", "side_f", "side_g", "side_h"},
        )

        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            with patch.object(library_manager, "CSV_FILE", catalog_file):
                library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "vinyl",
                    {
                        "title": "Single Disc Album",
                        "disk_count": "1",
                        "side_a": "Side A track",
                        "side_b": "Side B track",
                        "side_c": "Hidden disk 2 track",
                        "side_d": "Hidden disk 2 track",
                        "side_e": "Hidden disk 3 track",
                        "side_f": "Hidden disk 3 track",
                        "side_g": "Hidden disk 4 track",
                        "side_h": "Hidden disk 4 track",
                    },
                )
            with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                row = next(csv.DictReader(catalog))

        self.assertEqual(row["side_A"], "Side A track")
        self.assertEqual(row["side_B"], "Side B track")
        self.assertEqual(row["side_C"], "")
        self.assertEqual(row["side_D"], "")
        self.assertEqual(row["side_E"], "")
        self.assertEqual(row["side_F"], "")
        self.assertEqual(row["side_G"], "")
        self.assertEqual(row["side_H"], "")


if __name__ == "__main__":
    unittest.main()

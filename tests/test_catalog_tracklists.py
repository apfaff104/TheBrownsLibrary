import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from desktop_app import library_manager


class VinylTracklistTests(unittest.TestCase):
    def test_schema_migration_and_vinyl_save_preserve_track_lists(self):
        track_columns = ["side_A", "side_B", "side_C", "side_D", "side_E", "side_F", "side_G", "side_H"]
        old_headers = [
            header for header in library_manager.CSV_HEADERS
            if header not in track_columns and header != "Quantity"
        ]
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
        self.assertEqual(rows[0]["Quantity"], "1")
        self.assertEqual(rows[1]["Type"], "Vinyl")
        self.assertEqual(rows[1]["Quantity"], "1")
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


class CatalogQuantityAndEditTests(unittest.TestCase):
    def test_migration_moves_quantity_to_the_final_column(self):
        old_headers = [header for header in library_manager.CSV_HEADERS if header != "Quantity"]
        old_headers.insert(old_headers.index("Artist"), "Quantity")
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            with catalog_file.open("w", newline="", encoding="utf-8") as catalog:
                writer = csv.DictWriter(catalog, fieldnames=old_headers)
                writer.writeheader()
                writer.writerow({"Type": "Book", "Book Title": "Existing", "Quantity": "4"})
            with patch.object(library_manager, "CSV_FILE", catalog_file):
                headers = library_manager.ensure_csv_schema()
                with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                    row = next(csv.DictReader(catalog))

        self.assertEqual(headers[-1], "Quantity")
        self.assertEqual(row["Quantity"], "4")

    def test_schema_migration_fills_blank_quantities(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            with catalog_file.open("w", newline="", encoding="utf-8") as catalog:
                writer = csv.DictWriter(catalog, fieldnames=library_manager.CSV_HEADERS)
                writer.writeheader()
                writer.writerow({"Type": "Book", "Book Title": "No quantity yet"})
            with patch.object(library_manager, "CSV_FILE", catalog_file):
                library_manager.ensure_csv_schema()
                with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                    row = next(csv.DictReader(catalog))

        self.assertEqual(row["Quantity"], "1")

    def test_book_update_replaces_existing_row_and_preserves_checkout_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            with patch.object(library_manager, "CSV_FILE", catalog_file):
                library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "book",
                    {
                        "title": "Original title",
                        "identifier": "9780000000001",
                        "quantity": "2",
                        "cover": "https://example.com/cover.jpg",
                    },
                )
                with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                    rows_before = list(csv.DictReader(catalog))
                    rows_before[0]["checkout_person"] = "Reader"
                    rows_before[0]["checkout_date"] = "2026-12-01"
                with catalog_file.open("w", newline="", encoding="utf-8") as catalog:
                    writer = csv.DictWriter(catalog, fieldnames=library_manager.CSV_HEADERS)
                    writer.writeheader()
                    writer.writerows(rows_before)

                updated = library_manager.update_item_in_csv(
                    "book",
                    "9780000000001",
                    {
                        "title": "Updated title",
                        "identifier": "9780000000001",
                        "quantity": "3",
                        "cover": "https://example.com/new-cover.jpg",
                    },
                )
                details = library_manager.find_book_details("9780000000001")
                with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                    rows_after = list(csv.DictReader(catalog))

        self.assertTrue(updated)
        self.assertEqual(len(rows_after), 1)
        self.assertEqual(rows_after[0]["Book Title"], "Updated title")
        self.assertEqual(rows_after[0]["Quantity"], "3")
        self.assertEqual(rows_after[0]["checkout_person"], "Reader")
        self.assertEqual(rows_after[0]["checkout_date"], "2026-12-01")
        self.assertEqual(details["quantity"], "3")
        self.assertEqual(details["cover"], "https://example.com/new-cover.jpg")

    def test_save_defaults_quantity_to_one_and_rejects_non_positive_values(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog_file = Path(temporary_directory) / "catalog.csv"
            with patch.object(library_manager, "CSV_FILE", catalog_file):
                library_manager.ensure_csv_schema()
                library_manager.append_item_to_csv(
                    "book",
                    {"title": "Default quantity", "identifier": "9780000000002"},
                )
                with self.assertRaisesRegex(ValueError, "positive whole number"):
                    library_manager.append_item_to_csv(
                        "book",
                        {
                            "title": "Invalid quantity",
                            "identifier": "9780000000003",
                            "quantity": "0",
                        },
                    )
                with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                    rows = list(csv.DictReader(catalog))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Quantity"], "1")


class DiscogsCollectionImportTests(unittest.TestCase):
    def test_import_updates_exact_discogs_ids_and_adds_new_releases_idempotently(self):
        export_headers = [
            "Catalog#",
            "Artist",
            "Title",
            "Label",
            "Format",
            "Released",
            "release_id",
            "CollectionFolder",
            "Collection Vinyl cover image",
            "Collection Genre_1",
            *(f"Collection side_{side}" for side in "ABCDEFGH"),
            "Collection Notes",
        ]
        existing = {header: "" for header in library_manager.CSV_HEADERS}
        existing.update({
            "Type": "Vinyl",
            "Book Title": "Old Title",
            "ISBN": "012345678901",
            "Artist": "Old Artist",
            "Year": "1970",
            "Discogs URL": "https://www.discogs.com/release/101-old-title",
            "side_A": "Old Side A",
            "side_B": "Keep Side B",
        })
        updated_release = {
            "Catalog#": "CAT-101",
            "Artist": "New Artist",
            "Title": "Updated Title",
            "Label": "Label One",
            "Format": "LP, Album",
            "Released": "0",
            "release_id": "101",
            "CollectionFolder": "Uncategorized",
            "Collection Vinyl cover image": "https://example.com/cover.jpg",
            "Collection Genre_1": "Jazz",
            "Collection side_A": "New Side A",
            "Collection side_C": "Side C",
            "Collection side_G": "Side G",
            "Collection Notes": "Imported notes",
        }
        new_release = {
            "Catalog#": "CAT-202",
            "Artist": "New Artist Two",
            "Title": "New Title",
            "Label": "Label Two",
            "Format": "LP, Album",
            "Released": "1981",
            "release_id": "202",
            "CollectionFolder": "Uncategorized",
            "Collection Genre_1": "Classical",
            "Collection side_A": "New Record Side A",
            "Collection side_H": "New Record Side H",
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            catalog_file = directory / "catalog.csv"
            export_file = directory / "discogs.csv"
            with catalog_file.open("w", newline="", encoding="utf-8") as catalog:
                writer = csv.DictWriter(catalog, fieldnames=library_manager.CSV_HEADERS)
                writer.writeheader()
                writer.writerow(existing)
            with export_file.open("w", newline="", encoding="utf-8") as export:
                writer = csv.DictWriter(export, fieldnames=export_headers)
                writer.writeheader()
                writer.writerow(updated_release)
                writer.writerow(new_release)

            with patch.object(library_manager, "CSV_FILE", catalog_file):
                first_import = library_manager.import_discogs_collection_csv(export_file)
                second_import = library_manager.import_discogs_collection_csv(export_file)
            with catalog_file.open("r", newline="", encoding="utf-8-sig") as catalog:
                rows = list(csv.DictReader(catalog))

        self.assertEqual(first_import, {"added": 1, "updated": 1, "unchanged": 0})
        self.assertEqual(second_import, {"added": 0, "updated": 0, "unchanged": 2})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Book Title"], "Updated Title")
        self.assertEqual(rows[0]["ISBN"], "012345678901")
        self.assertEqual(rows[0]["Catalog#"], "CAT-101")
        self.assertEqual(rows[0]["Year"], "1970")
        self.assertEqual(rows[0]["side_A"], "New Side A")
        self.assertEqual(rows[0]["side_B"], "Keep Side B")
        self.assertEqual(rows[0]["side_C"], "Side C")
        self.assertEqual(rows[0]["side_G"], "Side G")
        self.assertEqual(rows[0]["Notes"], "Imported notes")
        self.assertEqual(rows[0]["Tags"], "")
        self.assertEqual(rows[1]["Catalog#"], "CAT-202")
        self.assertEqual(rows[1]["Discogs URL"], "https://www.discogs.com/release/202")
        self.assertEqual(rows[1]["Quantity"], "1")
        self.assertEqual(rows[1]["Year"], "1981")
        self.assertEqual(rows[1]["side_H"], "New Record Side H")


if __name__ == "__main__":
    unittest.main()

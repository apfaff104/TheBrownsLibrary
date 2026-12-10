"""Scan ISBNs, review book details, and append approved books to the local catalogue."""

from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tkinter import messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

APP_DIRECTORY = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
CREDENTIALS_FILE = APP_DIRECTORY / "credentials.json"
CSV_FILE = APP_DIRECTORY.parent / "Assets" / "thebrowns_library.csv"
SHELF_IMAGE_FILE = APP_DIRECTORY.parent / "Assets" / "bookshelf.png"
LOGO_LARGE_FILE = APP_DIRECTORY.parent / "Assets" / "ex libris stamp_green_180.png"
LOGO_SMALL_FILE = APP_DIRECTORY.parent / "Assets" / "ex libris stamp_green_70.png"
DUSTY_OLIVE = "#5a735b"
GRANITE = "#415141"
SUNLIT_CLAY = "#d0a157"
TERRACOTTA_CLAY = "#95524e"
FLORAL_WHITE = "#fdf7eb"
SURFACE_WHITE = "#fffdf8"
BORDER_COLOR = "#d9d5c9"
CSV_LOCK = threading.Lock()
FIELDS = [
    ("title", "Book Title"),
    ("isbn", "ISBN"),
    ("cover", "Book cover image"),
    ("pages", "page length"),
    ("shelf", "Bookshelf"),
    ("summary", "Summary"),
    ("notes", "Notes"),
    ("tags", "Tags"),
]
MULTILINE_FIELDS = {"summary", "notes"}
VINYL_GENRES = [
    "Classical",
    "Jazz",
    "Christian Contemporary",
    "Vintage Vocals",
    "Christmas",
    "Other Seasonal",
    "Film",
    "Dance",
    "Other",
]
VINYL_TRACK_FIELD_DISKS = {
    "side_a": 1,
    "side_b": 1,
    "side_c": 2,
    "side_d": 2,
    "side_e": 3,
    "side_f": 3,
    "side_g": 4,
    "side_h": 4,
}
LEGACY_VINYL_TRACK_COLUMNS = {
    "side2a": "side_C",
    "side2b": "side_D",
    "side3a": "side_E",
    "side3b": "side_F",
}


def normalize_vinyl_disk_count(value: str | int) -> int:
    try:
        disk_count = int(value)
    except (TypeError, ValueError):
        return 1
    return min(max(disk_count, 1), 4)


def vinyl_track_fields_for_disk_count(disk_count: str | int) -> set[str]:
    visible_disk_count = normalize_vinyl_disk_count(disk_count)
    return {
        key for key, disk in VINYL_TRACK_FIELD_DISKS.items()
        if disk <= visible_disk_count
    }


VINYL_FIELDS = [
    ("title", "Album title"),
    ("artist", "Artist"),
    ("year", "Year"),
    ("label", "Label"),
    ("format", "Format"),
    ("genre", "Genre"),
    ("disk_count", "Number of disks"),
    ("side_a", "Disk 1, Side A track list"),
    ("side_b", "Disk 1, Side B track list"),
    ("side_c", "Disk 2, Side C track list"),
    ("side_d", "Disk 2, Side D track list"),
    ("side_e", "Disk 3, Side E track list"),
    ("side_f", "Disk 3, Side F track list"),
    ("side_g", "Disk 4, Side G track list"),
    ("side_h", "Disk 4, Side H track list"),
    ("discogs_url", "Discogs URL"),
    ("vinyl_cover", "Vinyl cover image"),
    ("notes", "Notes"),
    ("tags", "Tags"),
]
BOOK_FORM_FIELDS = [
    ("title", "Book Title"),
    ("cover", "Book cover image"),
    ("pages", "page length"),
    ("shelf", "Bookshelf"),
    ("summary", "Summary"),
    ("notes", "Notes"),
    ("tags", "Tags"),
]
CSV_HEADERS = ["Type"] + [label for _key, label in FIELDS] + [
    "Artist",
    "Year",
    "Label",
    "Format",
    "Genre",
    "Discogs URL",
    "Vinyl cover image",
    "side_A",
    "side_B",
    "side_C",
    "side_D",
    "side_E",
    "side_F",
    "side_G",
    "side_H",
    "checkout_person",
    "checkout_date",
]
CHECKOUT_CSV_FILE = APP_DIRECTORY.parent / "Assets" / "checkout_in_brownslibrary.csv"
CHECKOUT_HEADERS = [
    "Action",
    "ISBN/UPC",
    "Title",
    "Checkout Date",
    "Checkin Date",
    "Name of Person Checking Out",
    "Contact Email",
]
REPOSITORY_DIRECTORY = APP_DIRECTORY.parent
CATALOG_RELATIVE_PATH = Path("Assets") / "thebrowns_library.csv"
CHECKOUT_LOG_RELATIVE_PATH = Path("Assets") / "checkout_in_brownslibrary.csv"


class GitOperationError(RuntimeError):
    pass


def _run_git(repository: Path, *arguments: str) -> str:
    environment = dict(os.environ)
    environment["GIT_TERMINAL_PROMPT"] = "0"
    try:
        result = subprocess.run(
            ["git", *arguments],
            cwd=repository,
            capture_output=True,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            encoding="utf-8",
            env=environment,
            errors="replace",
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=180,
        )
    except FileNotFoundError as error:
        raise GitOperationError("Git was not found. Install Git for Windows and try again.") from error
    except subprocess.TimeoutExpired as error:
        raise GitOperationError("The Git operation timed out. Check your connection and try again.") from error

    output = result.stdout.strip()
    if result.returncode:
        detail = result.stderr.strip() or output or f"Git exited with code {result.returncode}."
        raise GitOperationError(detail)
    return output


def _verify_repository_root(repository: Path) -> None:
    root = Path(_run_git(repository, "rev-parse", "--show-toplevel")).resolve()
    if root != repository.resolve():
        raise GitOperationError(f"Expected repository root {repository.resolve()}, but Git reported {root}.")


def catalog_has_local_changes(repository: Path) -> bool:
    return bool(
        _run_git(
            repository,
            "status",
            "--porcelain",
            "--",
            CATALOG_RELATIVE_PATH.as_posix(),
        )
    )


def commit_catalog_changes(repository: Path) -> bool:
    if not catalog_has_local_changes(repository):
        return False
    _run_git(
        repository,
        "commit",
        "--only",
        "-m",
        "Update library catalog",
        "--",
        CATALOG_RELATIVE_PATH.as_posix(),
    )
    return True


def refresh_repository(repository: Path) -> str:
    _verify_repository_root(repository)
    local_changes = _run_git(
        repository,
        "status",
        "--porcelain",
        "--untracked-files=all",
        "--",
        ".",
        f":(exclude){CHECKOUT_LOG_RELATIVE_PATH.as_posix()}",
    )
    if local_changes:
        raise GitOperationError(
            "Refresh stopped because there are local changes. Use Commit & Push Changes or resolve them in "
            "GitHub Desktop, then try again. The private checkout history is left untouched."
        )
    output = _run_git(repository, "pull", "--ff-only")
    return output or "Repository is already up to date."


def commit_and_push_catalog(repository: Path) -> str:
    _verify_repository_root(repository)
    branch = _run_git(repository, "branch", "--show-current")
    if not branch:
        raise GitOperationError("This checkout is not on a branch. Switch to a branch in GitHub Desktop and retry.")
    upstream = _run_git(
        repository,
        "rev-parse",
        "--abbrev-ref",
        "--symbolic-full-name",
        "@{upstream}",
    )
    remote, separator, remote_branch = upstream.partition("/")
    if not separator or not remote_branch:
        raise GitOperationError(
            f"Branch '{branch}' has no remote upstream. Configure it in GitHub Desktop and retry."
        )

    committed = commit_catalog_changes(repository)
    _run_git(repository, "push", remote, f"HEAD:refs/heads/{remote_branch}")
    action = "Catalog changes committed and pushed" if committed else "Pending commits pushed"
    return f"{action} to {upstream}."


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.strip().lower())


def clean_isbn(value: str) -> str:
    compact = re.sub(r"\s+", "", value).upper()
    scientific_match = re.fullmatch(r"\d+(?:\.\d+)?E([+-]?\d{1,2})", compact)
    if scientific_match:
        if abs(int(scientific_match.group(1))) > 20:
            return compact
        try:
            number = Decimal(compact)
        except InvalidOperation:
            return compact
        if number.is_finite() and number == number.to_integral_value():
            return format(number, "f").split(".", maxsplit=1)[0]
        return compact
    return compact.replace("-", "")


def normalize_item_identifier(value: str, item_type: str) -> str:
    identifier = clean_isbn(value)
    if not identifier:
        return ""
    pattern = r"(?:\d{10}|\d{13}|\d{9}X)" if item_type == "book" else r"\d{8,14}"
    if not re.fullmatch(pattern, identifier):
        description = "a full 10- or 13-character ISBN" if item_type == "book" else "an 8- to 14-digit UPC"
        raise ValueError(f"Enter {description}.")
    return identifier


def _csv_row_has_data(row: dict) -> bool:
    for value in row.values():
        values = value if isinstance(value, list) else [value]
        if any(item is not None and str(item).strip() for item in values):
            return True
    return False


def _normalize_csv_row(row: dict, headers: list[str]) -> dict[str, str]:
    normalized_values = {
        normalize_header(key): value or ""
        for key, value in row.items()
        if isinstance(key, str)
    }
    return {
        header: normalized_values.get(normalize_header(header), "")
        for header in headers
    }


def _replace_csv_rows_unlocked(csv_path: Path, headers: list[str], rows: list[dict[str, str]]) -> None:
    temp_file = csv_path.with_name(csv_path.name + ".tmp")
    try:
        with temp_file.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
        temp_file.replace(csv_path)
    except Exception:
        temp_file.unlink(missing_ok=True)
        raise


def _write_csv_row_unlocked(
    csv_path: Path,
    headers: list[str],
    values: dict[str, str],
    *,
    reuse_first_blank: bool,
) -> None:
    fieldnames = headers
    existing_rows = []
    if csv_path.exists() and csv_path.stat().st_size:
        with csv_path.open("r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            fieldnames = reader.fieldnames or headers
            missing_headers = [
                header for header in headers
                if normalize_header(header) not in {normalize_header(name) for name in fieldnames}
            ]
            if missing_headers:
                raise ValueError("Missing CSV columns: " + ", ".join(missing_headers))
            existing_rows = list(reader)

    new_row = _normalize_csv_row(values, fieldnames)
    rows_to_write = []
    inserted = False
    for existing_row in existing_rows:
        if not _csv_row_has_data(existing_row):
            if reuse_first_blank and not inserted:
                rows_to_write.append(new_row)
                inserted = True
            continue
        rows_to_write.append(_normalize_csv_row(existing_row, fieldnames))
    if not inserted:
        rows_to_write.append(new_row)

    _replace_csv_rows_unlocked(csv_path, fieldnames, rows_to_write)


def find_library_item(identifier: str) -> dict[str, str] | None:
    normalized_identifier = clean_isbn(identifier)
    if not normalized_identifier:
        return None

    with CSV_LOCK:
        if not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0:
            return None
        with CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            columns = {normalize_header(header): header for header in reader.fieldnames or []}
            identifier_column = columns.get(normalize_header("ISBN"))
            title_column = columns.get(normalize_header("Book Title"))
            if identifier_column is None or title_column is None:
                raise ValueError("The library CSV must contain ISBN and Book Title columns.")
            for row in reader:
                if clean_isbn(row.get(identifier_column, "")) == normalized_identifier:
                    item_type_column = columns.get(normalize_header("Type"))
                    item_type_value = row.get(item_type_column, "") if item_type_column else "Book"
                    item_type = item_type_value.strip().lower()
                    return {
                        "identifier": normalized_identifier,
                        "title": (row.get(title_column) or "").strip(),
                        "type": "vinyl" if item_type == "vinyl" else "book",
                    }
    return None


def _latest_checkout_unlocked(identifier: str) -> dict[str, str] | None:
    if not CHECKOUT_CSV_FILE.exists() or CHECKOUT_CSV_FILE.stat().st_size == 0:
        return None
    with CHECKOUT_CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        latest = None
        for row in reader:
            if clean_isbn(row.get("ISBN/UPC", "")) == clean_isbn(identifier):
                latest = row
    if latest and latest.get("Action", "").strip().lower() == "check out":
        return latest
    return None


def get_latest_checkout(identifier: str) -> dict[str, str] | None:
    with CSV_LOCK:
        return _latest_checkout_unlocked(identifier)


def _active_checkouts_unlocked() -> dict[str, dict[str, str]]:
    if not CHECKOUT_CSV_FILE.exists() or CHECKOUT_CSV_FILE.stat().st_size == 0:
        return {}
    with CHECKOUT_CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        columns = {normalize_header(header): header for header in reader.fieldnames or []}
        required = ("Action", "ISBN/UPC", "Checkout Date", "Name of Person Checking Out")
        missing = [header for header in required if normalize_header(header) not in columns]
        if missing:
            raise ValueError("The checkout CSV is missing columns: " + ", ".join(missing))
        action_column, identifier_column, date_column, name_column = (
            columns[normalize_header(header)] for header in required
        )
        title_column = columns.get(normalize_header("Title"))
        email_column = columns.get(normalize_header("Contact Email"))
        latest_by_identifier = {}
        for row in reader:
            identifier = clean_isbn(row.get(identifier_column, ""))
            if identifier:
                latest_by_identifier[identifier] = {
                    "Action": row.get(action_column, ""),
                    "ISBN/UPC": identifier,
                    "Title": row.get(title_column, "") if title_column else "",
                    "Checkout Date": row.get(date_column, ""),
                    "Name of Person Checking Out": row.get(name_column, ""),
                    "Contact Email": row.get(email_column, "") if email_column else "",
                }

    return {
        identifier: row
        for identifier, row in latest_by_identifier.items()
        if (row.get("Action") or "").strip().lower() == "check out"
    }


def get_active_checkouts() -> list[dict[str, str]]:
    with CSV_LOCK:
        checkouts = _active_checkouts_unlocked()
    return sorted(checkouts.values(), key=lambda checkout: checkout.get("Title", "").casefold())


def _sync_catalog_checkout_status_unlocked(headers: list[str]) -> None:
    if not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0:
        return
    active_checkouts = _active_checkouts_unlocked()
    with CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        fieldnames = reader.fieldnames or headers
        columns = {normalize_header(header): header for header in fieldnames}
        required = ("ISBN", "checkout_person", "checkout_date")
        missing = [header for header in required if normalize_header(header) not in columns]
        if missing:
            raise ValueError("The library CSV is missing columns: " + ", ".join(missing))
        identifier_column, person_column, date_column = (
            columns[normalize_header(header)] for header in required
        )
        rows_to_write = []
        changed = False
        for row in reader:
            if not _csv_row_has_data(row):
                changed = True
                continue
            normalized_row = _normalize_csv_row(row, fieldnames)
            identifier = clean_isbn(normalized_row.get(identifier_column, ""))
            active_checkout = active_checkouts.get(identifier)
            checkout_name = (
                (active_checkout.get("Name of Person Checking Out") or "").strip()
                if active_checkout
                else ""
            )
            person = checkout_name.split()[0] if checkout_name else ""
            checkout_date = (
                (active_checkout.get("Checkout Date") or "").strip()
                if active_checkout
                else ""
            )
            if normalized_row.get(person_column, "") != person or normalized_row.get(date_column, "") != checkout_date:
                normalized_row[person_column] = person
                normalized_row[date_column] = checkout_date
                changed = True
            rows_to_write.append(normalized_row)

    if changed:
        _replace_csv_rows_unlocked(CSV_FILE, fieldnames, rows_to_write)


def sync_checkout_status() -> None:
    headers = ensure_csv_schema()
    with CSV_LOCK:
        _sync_catalog_checkout_status_unlocked(headers)


def append_checkout_event(
    action: str,
    identifier: str,
    title: str,
    transaction_date: str,
    name: str,
    email: str,
) -> tuple[bool, dict[str, str] | None]:
    catalog_headers = ensure_csv_schema()
    with CSV_LOCK:
        current_checkout = _latest_checkout_unlocked(identifier)
        if action == "Check out" and current_checkout:
            return False, current_checkout
        if action == "Check in" and not current_checkout:
            return False, None

        _write_csv_row_unlocked(
            CHECKOUT_CSV_FILE,
            CHECKOUT_HEADERS,
            {
                "Action": action,
                "ISBN/UPC": clean_isbn(identifier),
                "Title": title,
                "Checkout Date": transaction_date if action == "Check out" else "",
                "Checkin Date": transaction_date if action == "Check in" else "",
                "Name of Person Checking Out": name,
                "Contact Email": email,
            },
            reuse_first_blank=False,
        )
        _sync_catalog_checkout_status_unlocked(catalog_headers)
    return True, None


def get_google_books_api_key() -> str:
    try:
        credentials = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
        api_key = credentials["google_books_api_key"]
    except (KeyError, OSError, TypeError, json.JSONDecodeError) as error:
        raise ValueError(
            f"{CREDENTIALS_FILE} must contain a google_books_api_key value."
        ) from error
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError(f"{CREDENTIALS_FILE} must contain a non-empty google_books_api_key.")
    return api_key.strip()


def find_book_by_isbn(isbn: str) -> dict[str, str] | None:
    query = urlencode({"q": f"isbn:{isbn}", "key": get_google_books_api_key()})
    url = f"https://www.googleapis.com/books/v1/volumes?{query}"
    with urlopen(url, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))

    for item in payload.get("items", []):
        info = item.get("volumeInfo", {})
        identifiers = {
            clean_isbn(identifier.get("identifier", ""))
            for identifier in info.get("industryIdentifiers", [])
        }
        if isbn not in identifiers:
            continue
        image_links = info.get("imageLinks", {})
        cover = image_links.get("thumbnail") or image_links.get("smallThumbnail", "")
        if cover.startswith("http://"):
            cover = "https://" + cover[len("http://"):]
        return {
            "title": info.get("title", ""),
            "isbn": isbn,
            "cover": cover,
            "pages": str(info.get("pageCount", "")),
            "shelf": "",
            "summary": info.get("description", ""),
            "notes": "",
            "tags": ", ".join(info.get("categories", [])),
        }
    return None


def get_discogs_user_token() -> str:
    try:
        credentials = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
        token = credentials["discogs_user_token"]
    except (KeyError, OSError, TypeError, json.JSONDecodeError) as error:
        raise ValueError(
            f"{CREDENTIALS_FILE} must contain a discogs_user_token value."
        ) from error
    if not isinstance(token, str) or not token.strip():
        raise ValueError(f"{CREDENTIALS_FILE} must contain a non-empty discogs_user_token.")
    return token.strip()


def discogs_request_json(url: str) -> dict:
    request = Request(
        url,
        headers={
            "Authorization": f"Discogs token={get_discogs_user_token()}",
            "User-Agent": "TheBrownsLibrary/1.0",
        },
    )
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def search_discogs_by_barcode(barcode: str) -> list[dict[str, str]]:
    query = urlencode({"barcode": barcode, "type": "release", "per_page": 10})
    payload = discogs_request_json(f"https://api.discogs.com/database/search?{query}")
    results = []
    for result in payload.get("results", []):
        if not result.get("id"):
            continue
        results.append({
            "id": str(result["id"]),
            "title": str(result.get("title", "Untitled release")),
            "year": str(result.get("year", "")),
            "country": str(result.get("country", "")),
            "format": ", ".join(result.get("format", [])),
        })
    return results


def get_discogs_release(release_id: str, barcode: str) -> dict[str, str]:
    payload = discogs_request_json(f"https://api.discogs.com/releases/{quote(release_id, safe='')}")
    artists = [artist.get("name", "") for artist in payload.get("artists", [])]
    labels = [label.get("name", "") for label in payload.get("labels", [])]
    format_parts = []
    for format_info in payload.get("formats", []):
        if format_info.get("name"):
            format_parts.append(format_info["name"])
        format_parts.extend(format_info.get("descriptions", []))
    images = payload.get("images", [])
    cover = next(
        (image.get("uri", "") for image in images if image.get("type") == "primary" and image.get("uri")),
        next((image.get("uri", "") for image in images if image.get("uri")), ""),
    )
    return {
        "identifier": barcode,
        "title": str(payload.get("title", "")),
        "artist": ", ".join(artists),
        "year": str(payload.get("year", "")),
        "label": ", ".join(labels),
        "format": ", ".join(dict.fromkeys(format_parts)),
        "genre": "",
        "discogs_url": str(payload.get("uri", "")),
        "vinyl_cover": cover,
        "shelf": "",
        "notes": "",
        "tags": "",
    }


def ensure_csv_schema() -> list[str]:
    with CSV_LOCK:
        if not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0:
            with CSV_FILE.open("w", newline="", encoding="utf-8") as csv_file:
                csv.writer(csv_file).writerow(CSV_HEADERS)
            return CSV_HEADERS.copy()

        with CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            old_headers = reader.fieldnames or []
            rows = list(reader)

        old_columns = {normalize_header(header) for header in old_headers}
        required_book_headers = [label for _key, label in FIELDS]
        missing_book_headers = [
            label for label in required_book_headers if normalize_header(label) not in old_columns
        ]
        if missing_book_headers:
            raise ValueError("Missing CSV columns: " + ", ".join(missing_book_headers))

        expected_columns = {normalize_header(header) for header in CSV_HEADERS}
        legacy_columns = set(LEGACY_VINYL_TRACK_COLUMNS)
        headers = CSV_HEADERS + [
            header for header in old_headers
            if normalize_header(header) not in expected_columns
            and normalize_header(header) not in legacy_columns
        ]
        has_legacy_track_columns = any(
            normalize_header(header) in legacy_columns for header in old_headers
        )
        if all(normalize_header(header) in old_columns for header in CSV_HEADERS) and not has_legacy_track_columns:
            return old_headers

        legacy_sources = {
            normalize_header(current): normalize_header(legacy)
            for legacy, current in LEGACY_VINYL_TRACK_COLUMNS.items()
        }
        temp_file = CSV_FILE.with_name(CSV_FILE.name + ".tmp")
        try:
            with temp_file.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=headers)
                writer.writeheader()
                for old_row in rows:
                    normalized_row = {
                        normalize_header(key): value or "" for key, value in old_row.items() if key
                    }
                    migrated_row = {}
                    for header in headers:
                        normalized_header = normalize_header(header)
                        value = normalized_row.get(normalized_header, "")
                        legacy_source = legacy_sources.get(normalized_header)
                        if not value and legacy_source:
                            value = normalized_row.get(legacy_source, "")
                        migrated_row[header] = value
                    if not migrated_row.get("Type"):
                        migrated_row["Type"] = "Book"
                    writer.writerow(migrated_row)
            temp_file.replace(CSV_FILE)
        except Exception:
            temp_file.unlink(missing_ok=True)
            raise
        return headers


def csv_contains_identifier(identifier: str, item_type: str) -> bool:
    normalized_identifier = clean_isbn(identifier)
    if not normalized_identifier:
        return False

    with CSV_LOCK:
        if not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0:
            return False
        with CSV_FILE.open("r", newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.reader(csv_file)
            headers = next(reader, [])
            columns = {normalize_header(header): index for index, header in enumerate(headers)}
            identifier_index = columns.get(normalize_header("ISBN"))
            if identifier_index is None:
                raise ValueError("The CSV is missing the ISBN column.")
            type_index = columns.get(normalize_header("Type"))
            for row in reader:
                if len(row) <= identifier_index or clean_isbn(row[identifier_index]) != normalized_identifier:
                    continue
                row_type = row[type_index].strip().lower() if type_index is not None and len(row) > type_index else "book"
                if (row_type or "book") == item_type.lower():
                    return True
            return False


def append_item_to_csv(item_type: str, values: dict[str, str]) -> None:
    headers = ensure_csv_schema()
    disk_count = normalize_vinyl_disk_count(values.get("disk_count", "4") or "1")
    row_values = {
        "Type": "Book" if item_type == "book" else "Vinyl",
        "Book Title": values.get("title", ""),
        "ISBN": normalize_item_identifier(values.get("identifier", ""), item_type),
        "Book cover image": values.get("cover", ""),
        "page length": values.get("pages", ""),
        "Bookshelf": values.get("shelf", ""),
        "Summary": values.get("summary", ""),
        "Notes": values.get("notes", ""),
        "Tags": values.get("tags", ""),
        "Artist": values.get("artist", ""),
        "Year": values.get("year", ""),
        "Label": values.get("label", ""),
        "Format": values.get("format", ""),
        "Genre": values.get("genre", ""),
        "Discogs URL": values.get("discogs_url", ""),
        "Vinyl cover image": values.get("vinyl_cover", ""),
        "side_A": values.get("side_a", ""),
        "side_B": values.get("side_b", ""),
        "side_C": values.get("side_c", "") if disk_count >= 2 else "",
        "side_D": values.get("side_d", "") if disk_count >= 2 else "",
        "side_E": values.get("side_e", "") if disk_count >= 3 else "",
        "side_F": values.get("side_f", "") if disk_count >= 3 else "",
        "side_G": values.get("side_g", "") if disk_count >= 4 else "",
        "side_H": values.get("side_h", "") if disk_count >= 4 else "",
    }
    with CSV_LOCK:
        _write_csv_row_unlocked(
            CSV_FILE,
            headers,
            row_values,
            reuse_first_blank=True,
        )


class LibraryManager(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Ex Libris the Brown Family — Library Entry")
        self.configure(background=FLORAL_WHITE)
        self._configure_style()
        self.logo_large = self._load_logo(LOGO_LARGE_FILE)
        self.logo_large_original = self.logo_large
        self.logo_small = self._load_logo(LOGO_SMALL_FILE)
        self.forms: dict[str, dict] = {}
        self.pages: dict[str, ttk.Frame] = {}
        self.push_buttons: dict[str, ttk.Button] = {}
        self.repository_action_buttons: list[ttk.Button] = []
        self.active_type = "book"
        self.repository_busy = False
        self.pending_repository_changes = False
        self.repository_status = tk.StringVar(value="")
        self.refresh_status = tk.StringVar(value="")
        try:
            sync_checkout_status()
        except (csv.Error, OSError, ValueError) as error:
            messagebox.showerror("Could not sync checkout status", str(error), parent=self)
        self._build_form()
        self._fit_start_window()
        try:
            self.pending_repository_changes = catalog_has_local_changes(REPOSITORY_DIRECTORY)
        except GitOperationError:
            pass
        self._update_push_buttons()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=FLORAL_WHITE, foreground=GRANITE, font=("Georgia", 10))
        style.configure("TFrame", background=FLORAL_WHITE)
        style.configure("TLabel", background=FLORAL_WHITE, foreground=GRANITE)
        style.configure("StartTitle.TLabel", font=("Georgia", 18, "bold"), foreground=GRANITE)
        style.configure("Prompt.TLabel", font=("Georgia", 12, "italic"), foreground=GRANITE)
        style.configure("TButton", background=DUSTY_OLIVE, foreground=FLORAL_WHITE, padding=(12, 8), borderwidth=0)
        style.map(
            "TButton",
            background=[("pressed", TERRACOTTA_CLAY), ("active", GRANITE)],
            foreground=[("disabled", BORDER_COLOR)],
        )
        style.configure("Manual.TButton", background=SUNLIT_CLAY, foreground=GRANITE, padding=(10, 6), borderwidth=0)
        style.map(
            "Manual.TButton",
            background=[("pressed", TERRACOTTA_CLAY), ("active", "#b88b47")],
            foreground=[("active", GRANITE)],
        )
        style.configure("Submit.TButton", background=TERRACOTTA_CLAY, foreground=FLORAL_WHITE, padding=(12, 8), borderwidth=0)
        style.map(
            "Submit.TButton",
            background=[("disabled", "#E7D6D5"), ("pressed", "#743d3a"), ("active", "#804742")],
            foreground=[("disabled", FLORAL_WHITE)],
        )
        style.configure("Return.TButton", background=DUSTY_OLIVE, foreground=FLORAL_WHITE, padding=(10, 6), borderwidth=0)
        style.map("Return.TButton", background=[("pressed", GRANITE), ("active", "#49614a")])
        style.configure("FormTitle.TLabel", font=("Georgia", 16, "bold"), foreground=GRANITE)
        style.configure("TNotebook", background=FLORAL_WHITE, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=SURFACE_WHITE,
            foreground=DUSTY_OLIVE,
            padding=(12, 6),
            font=("Georgia", 9),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", TERRACOTTA_CLAY), ("active", SURFACE_WHITE)],
            foreground=[("selected", FLORAL_WHITE), ("!selected", DUSTY_OLIVE)],
            padding=[("selected", (18, 10)), ("!selected", (12, 6))],
            font=[("selected", ("Georgia", 10, "bold")), ("!selected", ("Georgia", 9))],
        )
        style.configure(
            "TEntry",
            fieldbackground=SURFACE_WHITE,
            foreground=GRANITE,
            bordercolor=BORDER_COLOR,
            lightcolor=SUNLIT_CLAY,
            darkcolor=BORDER_COLOR,
        )
        style.configure(
            "TCombobox",
            fieldbackground=SURFACE_WHITE,
            background=SURFACE_WHITE,
            foreground=GRANITE,
            bordercolor=BORDER_COLOR,
            arrowcolor=GRANITE,
        )
        style.map("TCombobox", fieldbackground=[("readonly", SURFACE_WHITE)], foreground=[("readonly", GRANITE)])

    def _load_logo(self, image_file: Path) -> tk.PhotoImage | None:
        try:
            return tk.PhotoImage(master=self, file=str(image_file))
        except (OSError, tk.TclError):
            return None

    def _build_form(self) -> None:
        self.start_frame = ttk.Frame(self, padding=24)
        self.start_frame.pack(fill="both", expand=True)
        refresh_panel = ttk.Frame(self.start_frame)
        refresh_panel.pack(anchor="ne", pady=(0, 8))
        ttk.Label(refresh_panel, text="It's always a good idea to", style="Prompt.TLabel").pack()
        self.refresh_button = ttk.Button(
            refresh_panel,
            text="Refresh your Repository",
            style="Submit.TButton",
            command=self._refresh_repository,
        )
        self.refresh_button.pack(pady=3)
        ttk.Label(refresh_panel, text="before you begin!", style="Prompt.TLabel").pack()
        ttk.Label(refresh_panel, textvariable=self.refresh_status, wraplength=280).pack(pady=(3, 0))
        if self.logo_large:
            self.large_logo_label = ttk.Label(self.start_frame, image=self.logo_large)
            self.large_logo_label.pack(pady=(0, 8))
        else:
            self.large_logo_label = None
        ttk.Label(
            self.start_frame,
            text="Ex Libris the Brown Family",
            style="StartTitle.TLabel",
        ).pack(pady=(0, 8))
        ttk.Label(
            self.start_frame,
            text="What would you like to add to your library today?",
            style="Prompt.TLabel",
        ).pack(pady=(0, 20))
        choices = ttk.Frame(self.start_frame)
        choices.pack()
        book_button = ttk.Button(choices, text="Books", command=lambda: self._open_entry_app("book"))
        book_button.pack(side="left", padx=10, ipadx=18, ipady=8)
        vinyl_button = ttk.Button(choices, text="Vinyls", command=lambda: self._open_entry_app("vinyl"))
        vinyl_button.pack(side="left", padx=10, ipadx=18, ipady=8)
        self.repository_action_buttons.extend((book_button, vinyl_button))
        ttk.Label(self.start_frame, text="or would you like to", style="Prompt.TLabel").pack(pady=(22, 8))
        checkout_menu_button = ttk.Button(
            self.start_frame,
            text="Check out/ Check in",
            style="Manual.TButton",
            command=self._open_checkout_form,
        )
        checkout_menu_button.pack(ipadx=14, ipady=6)
        self.repository_action_buttons.append(checkout_menu_button)

        self.library_container = ttk.Frame(self)
        self.library_container.columnconfigure(0, weight=1)
        self.library_container.rowconfigure(0, weight=1)
        self.notebook = ttk.Notebook(self.library_container)
        self.notebook.grid(row=0, column=0, sticky="nsew")
        self.library_sidebar = ttk.Frame(self.library_container, padding=(8, 2, 16, 12))
        self.library_sidebar.columnconfigure(0, weight=1)
        self.library_sidebar.rowconfigure(1, weight=1)
        self.library_sidebar.grid(row=0, column=1, sticky="nsew")
        self.return_main_button = ttk.Button(
            self.library_sidebar,
            text="Return to Main Menu",
            style="Return.TButton",
            command=self._show_start_screen,
        )
        self.return_main_button.grid(row=0, column=0, sticky="ne")
        if self.logo_small:
            ttk.Label(self.library_sidebar, image=self.logo_small).grid(
                row=2, column=0, sticky="se", pady=(8, 0)
            )
        book_page = ttk.Frame(self.notebook, padding=16)
        vinyl_page = ttk.Frame(self.notebook, padding=16)
        self.pages = {"book": book_page, "vinyl": vinyl_page}
        self.notebook.add(book_page, text="Books")
        self.notebook.add(vinyl_page, text="Vinyls")
        self._build_media_form(book_page, "book")
        self._build_media_form(vinyl_page, "vinyl")
        self.notebook.bind("<<NotebookTabChanged>>", self._tab_changed)
        self._build_checkout_form()

    def _build_checkout_form(self) -> None:
        self.checkout_frame = ttk.Frame(self, padding=24)
        self.checkout_frame.columnconfigure(0, weight=1)
        self.checkout_frame.rowconfigure(0, weight=1)
        self.checkout_content = ttk.Frame(self.checkout_frame)
        self.checkout_content.columnconfigure(1, weight=1)
        self.checkout_content.grid(row=0, column=0, sticky="nsew")
        self.checkout_sidebar = ttk.Frame(self.checkout_frame, padding=(8, 2, 16, 12))
        self.checkout_sidebar.columnconfigure(0, weight=1)
        self.checkout_sidebar.rowconfigure(1, weight=1)
        self.checkout_sidebar.grid(row=0, column=1, sticky="nsew")
        self.checkout_return_button = ttk.Button(
            self.checkout_sidebar,
            text="Return to Main Menu",
            style="Return.TButton",
            command=self._show_start_screen,
        )
        self.checkout_return_button.grid(row=0, column=0, sticky="ne")
        if self.logo_small:
            ttk.Label(self.checkout_sidebar, image=self.logo_small).grid(
                row=2, column=0, sticky="se", pady=(8, 0)
            )

        ttk.Label(self.checkout_content, text="Check out / check in", style="FormTitle.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 12)
        )
        ttk.Label(self.checkout_content, text="Type").grid(row=1, column=0, sticky="w", padx=(0, 12), pady=6)
        self.checkout_action = tk.StringVar(value="Check out")
        action_picker = ttk.Combobox(
            self.checkout_content,
            textvariable=self.checkout_action,
            values=("Check out", "Check in"),
            state="readonly",
        )
        action_picker.grid(row=1, column=1, sticky="ew", pady=6)
        action_picker.bind("<<ComboboxSelected>>", self._checkout_type_changed)

        self.checkout_identifier = ttk.Entry(self.checkout_content)
        ttk.Label(self.checkout_content, text="ISBN / UPC").grid(
            row=2, column=0, sticky="w", padx=(0, 12), pady=6
        )
        self.checkout_identifier.grid(row=2, column=1, sticky="ew", pady=6)
        self.checkout_lookup_button = ttk.Button(
            self.checkout_content, text="Look Up", command=self._lookup_checkout_item
        )
        self.checkout_lookup_button.grid(row=2, column=2, padx=(8, 0), pady=6)
        self.checkout_identifier.bind("<Return>", self._checkout_return)
        self.checkout_status = tk.StringVar(value="Enter or scan an ISBN / UPC from your library.")
        ttk.Label(
            self.checkout_content,
            textvariable=self.checkout_status,
            wraplength=650,
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 12))

        self.checkout_details = ttk.Frame(self.checkout_content)
        self.checkout_details.columnconfigure(1, weight=1)
        labels = ("Title", "Checkout date", "Name of person checking out", "Contact email")
        self.checkout_entries: dict[str, ttk.Entry] = {}
        for row, (key, label) in enumerate(zip(("title", "date", "name", "email"), labels)):
            field_label = ttk.Label(self.checkout_details, text=label)
            field_label.grid(row=row, column=0, sticky="w", padx=(0, 12), pady=6)
            if key == "date":
                self.checkout_date_label = field_label
            entry = ttk.Entry(self.checkout_details)
            entry.grid(row=row, column=1, sticky="ew", pady=6)
            self.checkout_entries[key] = entry
        self.checkout_submit = ttk.Button(
            self.checkout_details,
            text="Submit",
            style="Submit.TButton",
            command=self._submit_checkout_event,
        )
        self.checkout_submit.grid(row=4, column=0, columnspan=2, sticky="e", pady=(14, 0))
        self.repository_action_buttons.append(self.checkout_submit)
        self.checkout_details.grid(row=4, column=0, columnspan=3, sticky="ew")
        self.checkout_details.grid_remove()
        self.checkout_item: dict[str, str] | None = None
        checkout_repository_footer = ttk.Frame(self.checkout_content)
        checkout_repository_footer.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(12, 0))
        checkout_repository_footer.columnconfigure(0, weight=1)
        ttk.Label(checkout_repository_footer, textvariable=self.repository_status, wraplength=460).grid(
            row=0, column=0, sticky="w", padx=(0, 12)
        )
        self.view_checked_out_button = ttk.Button(
            checkout_repository_footer,
            text="View all Checked out Books",
            style="Manual.TButton",
            command=self._show_checked_out_books,
        )
        self.view_checked_out_button.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.checkout_push_button = ttk.Button(
            checkout_repository_footer,
            text="Commit & Push Changes",
            style="Submit.TButton",
            command=self._confirm_commit_and_push,
            state="disabled",
        )
        self.checkout_push_button.grid(row=0, column=1, sticky="e")
        self.push_buttons["checkout"] = self.checkout_push_button

    def _update_push_buttons(self) -> None:
        state = "disabled" if self.repository_busy or not self.pending_repository_changes else "normal"
        for button in self.push_buttons.values():
            button.configure(state=state)
        action_state = "disabled" if self.repository_busy else "normal"
        for button in self.repository_action_buttons:
            button.configure(state=action_state)
        self.refresh_button.configure(state=action_state)

    def _mark_repository_changes_pending(self) -> None:
        self.pending_repository_changes = True
        self.repository_status.set("Changes are ready to commit and push.")
        self._update_push_buttons()

    def _refresh_repository(self) -> None:
        self._start_repository_operation("refresh")

    def _confirm_commit_and_push(self) -> None:
        if self.repository_busy:
            return
        confirmed = messagebox.askyesno(
            "Commit & Push Changes",
            "This creates a commit with only the public library catalog CSV, then pushes the current branch. "
            "Other local commits already on this branch may also be pushed. Checkout history and other working-tree "
            "files will not be included in the new commit. Continue?",
            parent=self,
        )
        if confirmed:
            self._start_repository_operation("push")

    def _start_repository_operation(self, operation: str) -> None:
        if self.repository_busy:
            return
        self.repository_busy = True
        self._update_push_buttons()
        if operation == "refresh":
            self.refresh_status.set("Refreshing the repository…")
        else:
            self.repository_status.set("Committing and pushing the catalog…")
        threading.Thread(
            target=self._repository_worker,
            args=(operation,),
            daemon=True,
        ).start()

    def _repository_worker(self, operation: str) -> None:
        try:
            if operation == "refresh":
                message = refresh_repository(REPOSITORY_DIRECTORY)
                sync_checkout_status()
            else:
                message = commit_and_push_catalog(REPOSITORY_DIRECTORY)
            pending = catalog_has_local_changes(REPOSITORY_DIRECTORY)
            self.after(0, self._repository_operation_succeeded, operation, message, pending)
        except (GitOperationError, OSError, csv.Error, ValueError) as error:
            self.after(0, self._repository_operation_failed, operation, str(error))

    def _repository_operation_succeeded(self, operation: str, message: str, pending: bool) -> None:
        self.repository_busy = False
        self.pending_repository_changes = pending
        self._update_push_buttons()
        if operation == "refresh":
            self.refresh_status.set(message)
            self.repository_status.set(
                "Local checkout status updated; catalog changes are ready to push." if pending else ""
            )
        else:
            self.repository_status.set(message)

    def _repository_operation_failed(self, operation: str, error: str) -> None:
        self.repository_busy = False
        self._update_push_buttons()
        if operation == "refresh":
            self.refresh_status.set("Repository refresh failed.")
            title = "Could not refresh repository"
        else:
            self.repository_status.set("Commit or push failed. Review the message and retry.")
            title = "Could not commit and push"
        messagebox.showerror(title, error, parent=self)

    def _fit_start_window(self) -> None:
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        max_width = max(480, screen_width - 64)
        max_height = max(480, screen_height - 80)
        if self.logo_large_original and self.large_logo_label:
            self.logo_large = self.logo_large_original
            self.large_logo_label.configure(image=self.logo_large)
        self.update_idletasks()

        if self.logo_large_original and self.large_logo_label:
            for scale in range(2, 8):
                if self.start_frame.winfo_reqheight() <= max_height:
                    break
                self.logo_large = self.logo_large_original.subsample(scale, scale)
                self.large_logo_label.configure(image=self.logo_large)
                self.update_idletasks()

        desired_width = max(760, self.start_frame.winfo_reqwidth() + 48)
        desired_height = max(760, self.start_frame.winfo_reqheight() + 48)
        width = min(desired_width, max_width)
        height = min(desired_height, max_height)
        self.minsize(min(520, width), min(500, height))
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _show_start_screen(self) -> None:
        self.library_container.pack_forget()
        self.checkout_frame.pack_forget()
        self.start_frame.pack(fill="both", expand=True)
        self.title("Ex Libris the Brown Family — Library Entry")
        self._fit_start_window()

    def _open_checkout_form(self) -> None:
        self.start_frame.pack_forget()
        self.library_container.pack_forget()
        self.checkout_frame.pack(fill="both", expand=True)
        self.title("Personal Library — Check Out / Check In")
        self.geometry("760x540")
        self.checkout_identifier.focus_set()

    def _show_checked_out_books(self) -> None:
        try:
            checkouts = [
                checkout
                for checkout in get_active_checkouts()
                if (item := find_library_item(checkout["ISBN/UPC"])) and item["type"] == "book"
            ]
        except (csv.Error, OSError, ValueError) as error:
            messagebox.showerror("Could not load checked out books", str(error), parent=self)
            return

        window = tk.Toplevel(self)
        window.title("Checked out Books")
        window.geometry("1180x540")
        window.minsize(920, 360)
        window.transient(self)
        container = ttk.Frame(window, padding=16)
        container.grid(row=0, column=0, sticky="nsew")
        window.columnconfigure(0, weight=1)
        window.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(0, weight=1)

        table = tk.Canvas(container, background=FLORAL_WHITE, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        table.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        rows = tk.Frame(table, background=FLORAL_WHITE)
        rows_window = table.create_window((0, 0), window=rows, anchor="nw")
        rows.bind("<Configure>", lambda _event: table.configure(scrollregion=table.bbox("all")))
        table.bind("<Configure>", lambda event: table.itemconfigure(rows_window, width=event.width))
        column_weights = (3, 2, 1, 0)
        column_minsizes = (280, 240, 150, 400)
        for column, (weight, minsize) in enumerate(zip(column_weights, column_minsizes)):
            rows.columnconfigure(column, weight=weight, minsize=minsize)

        for column, label in enumerate(("Book Title", "Name", "Date checked out")):
            ttk.Label(rows, text=label, style="FormTitle.TLabel").grid(
                row=0, column=column, sticky="w", padx=(0, 10), pady=(0, 8)
            )
        if not checkouts:
            ttk.Label(rows, text="No books are currently checked out.").grid(
                row=1, column=0, columnspan=4, sticky="w", pady=12
            )
        for index, checkout in enumerate(checkouts):
            row_number = index * 2 + 1
            values = (
                checkout.get("Title", ""),
                checkout.get("Name of Person Checking Out", ""),
                checkout.get("Checkout Date", ""),
            )
            for column, value in enumerate(values):
                ttk.Label(rows, text=value, wraplength=260).grid(
                    row=row_number, column=column, sticky="w", padx=(0, 10), pady=6
                )
            actions = ttk.Frame(rows)
            actions.grid(row=row_number, column=3, sticky="ew", pady=4)
            ttk.Button(
                actions,
                text="Send a Reminder to Return",
                style="Submit.TButton",
                command=lambda current=checkout: self._draft_checkout_reminder(current, window),
            ).pack(side="left", padx=(0, 8))
            ttk.Button(
                actions,
                text="Check Book Back In",
                style="Manual.TButton",
                command=lambda current=checkout: self._prefill_checkin(current, window),
            ).pack(side="left")
            ttk.Separator(rows, orient="horizontal").grid(
                row=row_number + 1, column=0, columnspan=4, sticky="ew"
            )

        window.grab_set()

    def _draft_checkout_reminder(self, checkout: dict[str, str], parent: tk.Toplevel) -> None:
        email = checkout.get("Contact Email", "").strip()
        name_parts = checkout.get("Name of Person Checking Out", "").strip().split()
        title = checkout.get("Title", "").strip()
        if not email or not name_parts or not title:
            messagebox.showwarning(
                "Missing checkout details",
                "This checkout is missing a name, title, or contact email.",
                parent=parent,
            )
            return

        first_name = name_parts[0]
        subject = f"Are you finished with {title}?"
        body = (
            f"Hey {first_name}! \n Just checking if you are finished reading {title}. \n\n"
            "If not that's fine just let me know, and if you are let's figure out a time "
            "you can get it back to me. \n\nThanks! Philip"
        )
        mailto_url = (
            f"mailto:{quote(email, safe='@')}?subject={quote(subject, safe='')}&body={quote(body, safe='')}"
        )
        if not webbrowser.open(mailto_url):
            messagebox.showwarning(
                "Could not open email",
                "No email application could open a draft for this checkout.",
                parent=parent,
            )

    def _prefill_checkin(self, checkout: dict[str, str], window: tk.Toplevel) -> None:
        window.destroy()
        self.checkout_action.set("Check in")
        self._checkout_type_changed()
        self.checkout_identifier.delete(0, "end")
        self.checkout_identifier.insert(0, checkout["ISBN/UPC"])
        self._lookup_checkout_item()

    def _checkout_return(self, _event=None) -> str:
        self.checkout_lookup_button.invoke()
        return "break"

    def _checkout_type_changed(self, _event=None) -> None:
        self.checkout_item = None
        self.checkout_details.grid_remove()
        action = self.checkout_action.get().lower()
        self.checkout_date_label.configure(text="Check-in date" if action == "check in" else "Checkout date")
        self.checkout_status.set(f"Enter or scan an ISBN / UPC to {action} an item.")
        self.checkout_identifier.focus_set()

    def _set_checkout_entry(self, key: str, value: str) -> None:
        entry = self.checkout_entries[key]
        state = entry.cget("state")
        if state == "readonly":
            entry.configure(state="normal")
        entry.delete(0, "end")
        entry.insert(0, value)
        if key == "title":
            entry.configure(state="readonly")

    def _lookup_checkout_item(self) -> None:
        identifier = clean_isbn(self.checkout_identifier.get())
        if not identifier:
            self.checkout_status.set("Enter or scan an ISBN / UPC first.")
            self.checkout_identifier.focus_set()
            return
        try:
            item = find_library_item(identifier)
            current_checkout = get_latest_checkout(identifier) if item else None
        except (csv.Error, OSError, ValueError) as error:
            messagebox.showerror("Could not search library", str(error), parent=self)
            return
        if not item:
            self.checkout_details.grid_remove()
            self.checkout_item = None
            messagebox.showinfo(
                "Item not found",
                "This book/vinyl is not saved in your library.",
                parent=self,
            )
            return

        action = self.checkout_action.get()
        item_type = item["type"]
        self.checkout_date_label.configure(text="Check-in date" if action == "Check in" else "Checkout date")
        if action == "Check out" and current_checkout:
            checkout_name = current_checkout.get("Name of Person Checking Out", "")
            checkout_date = current_checkout.get("Checkout Date", "")
            self.checkout_details.grid_remove()
            self.checkout_item = None
            messagebox.showinfo(
                "Already checked out",
                f"This {item_type} is currently checked out by {checkout_name} on {checkout_date}.",
                parent=self,
            )
            return
        if action == "Check in" and not current_checkout:
            self.checkout_details.grid_remove()
            self.checkout_item = None
            messagebox.showinfo(
                "Not checked out",
                f"This {item_type} is not currently checked out.",
                parent=self,
            )
            return

        self.checkout_item = item
        self._set_checkout_entry("title", item["title"])
        self._set_checkout_entry("date", date.today().isoformat())
        self._set_checkout_entry("name", current_checkout.get("Name of Person Checking Out", "") if current_checkout else "")
        self._set_checkout_entry("email", current_checkout.get("Contact Email", "") if current_checkout else "")
        self.checkout_details.grid()
        self.checkout_status.set("Review the details, then submit.")
        (self.checkout_entries["name"] if action == "Check out" else self.checkout_entries["date"]).focus_set()

    def _submit_checkout_event(self) -> None:
        item = self.checkout_item
        if not item:
            return
        action = self.checkout_action.get()
        transaction_date = self.checkout_entries["date"].get().strip()
        name = self.checkout_entries["name"].get().strip()
        email = self.checkout_entries["email"].get().strip()
        title = self.checkout_entries["title"].get().strip()
        try:
            date.fromisoformat(transaction_date)
        except ValueError:
            messagebox.showerror("Invalid date", "Enter a date in YYYY-MM-DD format.", parent=self)
            return
        if not name or not email:
            messagebox.showerror(
                "Missing contact details",
                "Enter the name and contact email before submitting.",
                parent=self,
            )
            return

        try:
            saved, current_checkout = append_checkout_event(
                action, item["identifier"], title, transaction_date, name, email
            )
        except (csv.Error, OSError, ValueError) as error:
            messagebox.showerror("Could not save transaction", str(error), parent=self)
            return
        if not saved:
            if action == "Check out" and current_checkout:
                message = (
                    f"This {item['type']} is currently checked out by "
                    f"{current_checkout.get('Name of Person Checking Out', '')} on "
                    f"{current_checkout.get('Checkout Date', '')}."
                )
                title_text = "Already checked out"
            else:
                message = f"This {item['type']} is not currently checked out."
                title_text = "Not checked out"
            messagebox.showinfo(title_text, message, parent=self)
            return

        self.checkout_details.grid_remove()
        self.checkout_item = None
        self.checkout_identifier.delete(0, "end")
        self.checkout_status.set(f"{action} recorded for {title}.")
        self._mark_repository_changes_pending()
        self.checkout_identifier.focus_set()

    def _build_media_form(self, page: ttk.Frame, media_type: str) -> None:
        page.columnconfigure(1, weight=1)
        prompt = "Scan or enter ISBN" if media_type == "book" else "Scan or enter vinyl barcode / UPC"
        ttk.Label(page, text=prompt).grid(row=0, column=0, sticky="w", padx=(0, 12), pady=6)
        identifier_entry = ttk.Entry(page)
        identifier_entry.grid(row=0, column=1, sticky="ew", pady=6)
        lookup_button = ttk.Button(
            page,
            text="Look up",
            command=lambda item_type=media_type: self._scan_identifier(item_type),
        )
        lookup_button.grid(row=0, column=2, padx=(8, 0), pady=6)

        def invoke_lookup(_event=None):
            lookup_button.invoke()
            return "break"

        identifier_entry.bind("<Return>", invoke_lookup)

        status = tk.StringVar(value="Enter an ISBN and look it up." if media_type == "book" else "Enter a barcode and look it up.")
        manual_button = ttk.Button(
            page,
            text="Enter manually",
            style="Manual.TButton",
            command=lambda item_type=media_type: self._show_manual_form(item_type),
        )
        manual_button.grid(row=1, column=2, sticky="ew", pady=(0, 4))
        ttk.Label(page, textvariable=status, wraplength=680).grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(12, 6)
        )

        entries: dict[str, tk.Widget] = {"identifier": identifier_entry}
        if media_type == "vinyl":
            page.rowconfigure(3, weight=1)
            details_container = ttk.Frame(page)
            details_container.columnconfigure(0, weight=1)
            details_container.rowconfigure(0, weight=1)
            canvas = tk.Canvas(details_container, highlightthickness=0)
            scrollbar = ttk.Scrollbar(details_container, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=scrollbar.set)
            canvas.grid(row=0, column=0, sticky="nsew")
            scrollbar.grid(row=0, column=1, sticky="ns")
            details_frame = ttk.Frame(canvas)
            details_window = canvas.create_window((0, 0), window=details_frame, anchor="nw")
            details_frame.bind(
                "<Configure>",
                lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
            )
            canvas.bind(
                "<Configure>",
                lambda event: canvas.itemconfigure(details_window, width=event.width),
            )
        else:
            details_frame = ttk.Frame(page)
            details_container = details_frame
        details_frame.columnconfigure(1, weight=1)
        fields = BOOK_FORM_FIELDS if media_type == "book" else VINYL_FIELDS
        track_field_widgets: dict[int, list[tk.Widget]] = {}
        for row, (key, label) in enumerate(fields):
            field_label = ttk.Label(details_frame, text=label)
            field_label.grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=5)
            if media_type == "vinyl" and key == "disk_count":
                widget = ttk.Combobox(details_frame, values=("1", "2", "3", "4"), state="readonly")
                widget.set("1")
                widget.grid(row=row, column=1, sticky="ew", pady=5)
                widget.bind("<<ComboboxSelected>>", self._update_vinyl_track_fields)
            elif key in MULTILINE_FIELDS:
                widget = tk.Text(
                    details_frame,
                    height=5,
                    wrap="word",
                    undo=True,
                    background=SURFACE_WHITE,
                    foreground=GRANITE,
                    insertbackground=GRANITE,
                    selectbackground=DUSTY_OLIVE,
                    selectforeground=FLORAL_WHITE,
                    relief="solid",
                    borderwidth=1,
                    highlightthickness=1,
                    highlightbackground=BORDER_COLOR,
                    highlightcolor=SUNLIT_CLAY,
                )
                widget.grid(row=row, column=1, sticky="nsew", pady=5)
                details_frame.rowconfigure(row, weight=1)
            elif key == "shelf":
                shelf_controls = ttk.Frame(details_frame)
                shelf_controls.grid(row=row, column=1, sticky="ew", pady=5)
                shelf_controls.columnconfigure(0, weight=1)
                widget = ttk.Combobox(
                    shelf_controls,
                    values=("", *(str(number) for number in range(1, 25))),
                    state="readonly",
                )
                widget.grid(row=0, column=0, sticky="ew")
                ttk.Button(
                    shelf_controls,
                    text="Reference Image for Shelf Numbering",
                    command=self._show_shelf_reference,
                ).grid(row=0, column=1, padx=(8, 0))
            elif media_type == "vinyl" and key == "genre":
                widget = ttk.Combobox(details_frame, values=VINYL_GENRES, state="readonly")
                widget.grid(row=row, column=1, sticky="ew", pady=5)
            else:
                widget = ttk.Entry(details_frame)
                widget.grid(row=row, column=1, sticky="ew", pady=5)
            entries[key] = widget
            disk = VINYL_TRACK_FIELD_DISKS.get(key)
            if disk is not None:
                track_field_widgets.setdefault(disk, []).extend((field_label, widget))

        buttons = ttk.Frame(details_frame)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(
            buttons,
            text="Start over",
            command=lambda item_type=media_type: self._clear_form(item_type),
        ).pack(side="left", padx=5)
        add_label = "Add book to library" if media_type == "book" else "Add vinyl to library"
        add_button = ttk.Button(
            buttons,
            text=add_label,
            command=lambda item_type=media_type: self._add_item(item_type),
        )
        add_button.pack(side="left", padx=5)
        self.repository_action_buttons.append(add_button)
        repository_footer = ttk.Frame(page)
        repository_footer.grid(row=4, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        repository_footer.columnconfigure(0, weight=1)
        ttk.Label(repository_footer, textvariable=self.repository_status, wraplength=470).grid(
            row=0, column=0, sticky="w", padx=(0, 12)
        )
        push_button = ttk.Button(
            repository_footer,
            text="Commit & Push Changes",
            style="Submit.TButton",
            command=self._confirm_commit_and_push,
            state="disabled",
        )
        push_button.grid(row=0, column=1, sticky="e")
        self.push_buttons[media_type] = push_button
        self.forms[media_type] = {
            "entries": entries,
            "identifier_entry": identifier_entry,
            "manual_button": manual_button,
            "details_container": details_container,
            "status": status,
            "track_field_widgets": track_field_widgets,
        }
        if media_type == "vinyl":
            self._update_vinyl_track_fields()

    def _update_vinyl_track_fields(self, _event=None) -> None:
        form = self.forms["vinyl"]
        disk_count = self._get_value("vinyl", "disk_count")
        visible_disks = {
            VINYL_TRACK_FIELD_DISKS[key]
            for key in vinyl_track_fields_for_disk_count(disk_count)
        }
        for disk, widgets in form["track_field_widgets"].items():
            for widget in widgets:
                if disk in visible_disks:
                    widget.grid()
                else:
                    widget.grid_remove()

    def _open_entry_app(self, media_type: str) -> None:
        self.start_frame.pack_forget()
        self.library_container.pack(fill="both", expand=True)
        self.notebook.select(self.pages[media_type])
        self.geometry("800x260")
        self.forms[media_type]["identifier_entry"].focus_set()

    def _tab_changed(self, _event=None) -> None:
        if not self.library_container.winfo_manager():
            return
        selected = self.notebook.index(self.notebook.select())
        self.active_type = "book" if selected == 0 else "vinyl"
        self.title("Personal Library — Add a Book" if self.active_type == "book" else "Personal Library — Add Vinyl")
        form = self.forms[self.active_type]
        self.geometry("800x760" if form["details_container"].winfo_manager() else "800x260")

    def _show_shelf_reference(self) -> None:
        window = tk.Toplevel(self)
        window.configure(background=FLORAL_WHITE)
        window.title("Bookshelf Numbering Reference")
        try:
            image = tk.PhotoImage(master=window, file=str(SHELF_IMAGE_FILE))
        except (OSError, tk.TclError) as error:
            window.destroy()
            messagebox.showerror("Reference image unavailable", str(error), parent=self)
            return

        scale = max(1, (image.width() + 999) // 1000, (image.height() + 699) // 700)
        if scale > 1:
            image = image.subsample(scale, scale)
        image_label = ttk.Label(window, image=image)
        image_label.image = image
        image_label.pack(padx=8, pady=8)
        window.resizable(False, False)
        window.update_idletasks()
        width = window.winfo_reqwidth()
        height = window.winfo_reqheight()
        x = max(0, (window.winfo_screenwidth() - width) // 2)
        y = max(0, (window.winfo_screenheight() - height) // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

    def _get_value(self, media_type: str, key: str) -> str:
        widget = self.forms[media_type]["entries"][key]
        if isinstance(widget, tk.Text):
            return widget.get("1.0", "end-1c").strip()
        return widget.get().strip()

    def _set_value(self, media_type: str, key: str, value: str) -> None:
        widget = self.forms[media_type]["entries"][key]
        if isinstance(widget, tk.Text):
            widget.delete("1.0", "end")
            widget.insert("1.0", value)
        elif isinstance(widget, ttk.Combobox):
            widget.set(value)
        else:
            widget.delete(0, "end")
            widget.insert(0, value)

    def _hide_details(self, media_type: str) -> None:
        form = self.forms[media_type]
        if form["details_container"].winfo_manager():
            form["details_container"].grid_remove()
        self.geometry("800x260")

    def _show_details(self, media_type: str) -> None:
        form = self.forms[media_type]
        form["details_container"].grid(row=3, column=0, columnspan=4, sticky="nsew")
        self.geometry("760x760")

    def _show_manual_option(self, media_type: str) -> None:
        form = self.forms[media_type]
        if form["details_container"].winfo_manager():
            form["details_container"].grid_remove()
        self.geometry("760x260")

    def _show_manual_form(self, media_type: str) -> None:
        form = self.forms[media_type]
        for key in form["entries"]:
            if key != "identifier":
                self._set_value(media_type, key, "")
        if media_type == "vinyl":
            self._set_value(media_type, "disk_count", "1")
            self._update_vinyl_track_fields()
        self._show_details(media_type)
        message = "Enter the book details, then add it to the library." if media_type == "book" else "Enter the vinyl details, then add it to the library."
        form["status"].set(message)
        form["entries"]["title"].focus_set()

    def _scan_identifier(self, media_type: str, _event=None) -> None:
        form = self.forms[media_type]
        identifier = clean_isbn(form["identifier_entry"].get())
        valid = bool(re.fullmatch(r"(?:\d{10}|\d{13}|\d{9}X)", identifier)) if media_type == "book" else bool(re.fullmatch(r"\d{8,14}", identifier))
        if not valid:
            prompt = "Enter a valid 10- or 13-character ISBN." if media_type == "book" else "Enter an 8- to 14-digit barcode / UPC."
            form["status"].set(prompt)
            return

        self._set_value(media_type, "identifier", identifier)
        for key in form["entries"]:
            if key != "identifier":
                self._set_value(media_type, key, "")
        self._hide_details(media_type)
        prompt = "Looking up ISBN in Google Books…" if media_type == "book" else "Searching Discogs by barcode…"
        form["status"].set(prompt)
        threading.Thread(target=self._lookup_worker, args=(media_type, identifier), daemon=True).start()

    def _lookup_worker(self, media_type: str, identifier: str) -> None:
        try:
            if media_type == "book":
                item = find_book_by_isbn(identifier)
                if item:
                    item["identifier"] = item.get("isbn", identifier)
                self.after(0, self._show_lookup_result, media_type, item, identifier)
            else:
                candidates = search_discogs_by_barcode(identifier)
                self.after(0, self._show_discogs_matches, candidates, identifier)
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as error:
            self.after(0, self._lookup_failed, media_type, str(error))

    def _show_discogs_matches(self, candidates: list[dict[str, str]], barcode: str) -> None:
        if not candidates:
            self._show_lookup_result("vinyl", None, barcode)
            return
        if len(candidates) == 1:
            release_id = candidates[0]["id"]
        else:
            release_id = self._choose_discogs_match(candidates)
            if release_id is None:
                self._show_manual_option("vinyl")
                self.forms["vinyl"]["status"].set("Lookup cancelled. Choose Enter manually to enter the vinyl details.")
                return
        self.forms["vinyl"]["status"].set("Loading Discogs release details…")
        threading.Thread(
            target=self._discogs_release_worker,
            args=(release_id, barcode),
            daemon=True,
        ).start()

    def _choose_discogs_match(self, candidates: list[dict[str, str]]) -> str | None:
        dialog = tk.Toplevel(self)
        dialog.configure(background=FLORAL_WHITE)
        dialog.title("Choose Discogs match")
        dialog.transient(self)
        dialog.resizable(True, True)
        dialog.geometry("560x340")
        result = {"release_id": None}
        content = ttk.Frame(dialog, padding=14)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="More than one release matched this barcode. Choose the correct one:").pack(anchor="w", pady=(0, 8))
        listbox = tk.Listbox(
            content,
            height=10,
            exportselection=False,
            background=SURFACE_WHITE,
            foreground=GRANITE,
            selectbackground=DUSTY_OLIVE,
            selectforeground=FLORAL_WHITE,
            highlightcolor=SUNLIT_CLAY,
        )
        listbox.pack(fill="both", expand=True)
        for candidate in candidates:
            details = [candidate["title"]]
            if candidate["year"]:
                details.append(candidate["year"])
            if candidate["format"]:
                details.append(candidate["format"])
            if candidate["country"]:
                details.append(candidate["country"])
            listbox.insert("end", " — ".join(details))
        if candidates:
            listbox.selection_set(0)

        def load_selection(_event=None) -> None:
            selected = listbox.curselection()
            if selected:
                result["release_id"] = candidates[selected[0]]["id"]
                dialog.destroy()

        buttons = ttk.Frame(content)
        buttons.pack(anchor="e", pady=(10, 0))
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(buttons, text="Load selection", command=load_selection).pack(side="right")
        listbox.bind("<Double-Button-1>", load_selection)
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.grab_set()
        self.wait_window(dialog)
        return result["release_id"]

    def _discogs_release_worker(self, release_id: str, barcode: str) -> None:
        try:
            item = get_discogs_release(release_id, barcode)
            self.after(0, self._show_lookup_result, "vinyl", item, barcode)
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as error:
            self.after(0, self._lookup_failed, "vinyl", str(error))

    def _lookup_failed(self, media_type: str, error: str) -> None:
        self._show_manual_option(media_type)
        service = "Google Books" if media_type == "book" else "Discogs"
        self.forms[media_type]["status"].set(f"{service} lookup failed ({error}). You can enter the details manually.")

    def _show_lookup_result(self, media_type: str, item: dict[str, str] | None, identifier: str) -> None:
        form = self.forms[media_type]
        if item:
            values = dict(item)
            values["identifier"] = item.get("identifier", item.get("isbn", identifier))
            if media_type == "vinyl":
                detected_disk_count = max(
                    (disk for key, disk in VINYL_TRACK_FIELD_DISKS.items() if values.get(key)),
                    default=1,
                )
                values["disk_count"] = str(
                    max(detected_disk_count, normalize_vinyl_disk_count(values.get("disk_count", "1")))
                )
            for key in form["entries"]:
                self._set_value(media_type, key, values.get(key, ""))
            if media_type == "vinyl":
                self._update_vinyl_track_fields()
            self._show_details(media_type)
            service = "Google Books" if media_type == "book" else "Discogs"
            form["status"].set(f"Found in {service}. Review and edit the details before saving.")
        else:
            self._set_value(media_type, "identifier", identifier)
            self._show_manual_option(media_type)
            service = "Google Books" if media_type == "book" else "Discogs"
            form["status"].set(f"No {service} match found. Choose Enter manually to add the details.")

    def _clear_form(self, media_type: str) -> None:
        form = self.forms[media_type]
        for key in form["entries"]:
            self._set_value(media_type, key, "")
        if media_type == "vinyl":
            self._set_value(media_type, "disk_count", "1")
            self._update_vinyl_track_fields()
        self._hide_details(media_type)
        form["status"].set("Scan or enter an ISBN to look up a book." if media_type == "book" else "Scan or enter a barcode to look up vinyl.")
        form["identifier_entry"].focus_set()

    def _confirm_duplicate_identifier(self, media_type: str) -> bool:
        item_name = "book" if media_type == "book" else "vinyl record"
        dialog = tk.Toplevel(self)
        dialog.configure(background=FLORAL_WHITE)
        dialog.title("Duplicate identifier")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.geometry("460x150")
        result = {"continue": False}

        def continue_adding() -> None:
            result["continue"] = True
            dialog.destroy()

        content = ttk.Frame(dialog, padding=16)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text=f"This {item_name} identifier is already in your library. Add it again?",
            wraplength=420,
        ).pack(fill="x", expand=True)
        buttons = ttk.Frame(content)
        buttons.pack(anchor="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right", padx=(8, 0))
        continue_button = ttk.Button(buttons, text="Continue", command=continue_adding)
        continue_button.pack(side="right")
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind("<Return>", lambda _event: continue_adding())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.grab_set()
        dialog.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - dialog.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - dialog.winfo_height()) // 2
        dialog.geometry(f"+{x}+{y}")
        continue_button.focus_set()
        self.wait_window(dialog)
        return result["continue"]

    def _add_item(self, media_type: str) -> None:
        form = self.forms[media_type]
        values = {key: self._get_value(media_type, key) for key in form["entries"]}
        if not values["title"]:
            item_name = "book title" if media_type == "book" else "album title"
            messagebox.showerror("Missing title", f"Enter a {item_name} before adding it to the library.", parent=self)
            return
        if media_type == "book" and values["pages"] and not values["pages"].isdigit():
            messagebox.showerror("Invalid page length", "Page length must be a whole number or blank.", parent=self)
            return
        if media_type == "vinyl" and values["genre"] not in VINYL_GENRES:
            messagebox.showerror("Genre required", "Select a genre before adding the vinyl record.", parent=self)
            form["entries"]["genre"].focus_set()
            return
        try:
            values["identifier"] = normalize_item_identifier(values["identifier"], media_type)
        except ValueError as error:
            messagebox.showerror("Invalid identifier", str(error), parent=self)
            form["entries"]["identifier"].focus_set()
            return
        try:
            duplicate = bool(values["identifier"]) and csv_contains_identifier(values["identifier"], media_type)
        except (csv.Error, OSError, ValueError) as error:
            form["status"].set(f"Could not check identifier: {error}")
            messagebox.showerror("Could not check identifier", str(error), parent=self)
            return
        if duplicate and not self._confirm_duplicate_identifier(media_type):
            return
        item_name = "book" if media_type == "book" else "vinyl"
        form["status"].set(f"Saving {item_name} to the local catalogue…")
        threading.Thread(target=self._save_worker, args=(media_type, values), daemon=True).start()

    def _save_worker(self, media_type: str, values: dict[str, str]) -> None:
        try:
            append_item_to_csv(media_type, values)
            self.after(0, self._save_success, media_type)
        except (csv.Error, OSError, ValueError) as error:
            self.after(0, self.forms[media_type]["status"].set, f"Could not save item: {error}")
            self.after(0, messagebox.showerror, "Could not save item", str(error))

    def _save_success(self, media_type: str) -> None:
        self._clear_form(media_type)
        item_name = "Book" if media_type == "book" else "Vinyl"
        self.forms[media_type]["status"].set(f"{item_name} added to the local catalog.")
        self._mark_repository_changes_pending()


if __name__ == "__main__":
    LibraryManager().mainloop()

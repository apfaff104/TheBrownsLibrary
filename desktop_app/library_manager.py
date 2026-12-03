"""Scan ISBNs, review book details, and append approved books to Google Sheets."""

from __future__ import annotations

import json
import re
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import urlopen

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SPREADSHEET_ID = "1AinpoXGAt-2ZWYnpDLcWpbaEbFtZJZSzcl99RfH_eL8"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
APP_DIRECTORY = Path(__file__).resolve().parent
CREDENTIALS_FILE = APP_DIRECTORY / "credentials.json"
TOKEN_FILE = APP_DIRECTORY / "token.json"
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


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.strip().lower())


def clean_isbn(value: str) -> str:
    return re.sub(r"[\s-]", "", value).upper()


def find_book_by_isbn(isbn: str) -> dict[str, str] | None:
    url = "https://www.googleapis.com/books/v1/volumes?q=isbn:" + quote(isbn)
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


def column_letter(number: int) -> str:
    result = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(65 + remainder) + result
    return result


def get_sheets_service():
    credentials = None
    try:
        credentials = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    except (GoogleAuthError, OSError, ValueError):
        pass

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
    if not credentials or not credentials.valid:
        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
        credentials = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w", encoding="utf-8") as token_file:
            token_file.write(credentials.to_json())

    return build("sheets", "v4", credentials=credentials, cache_discovery=False)


class LibraryManager(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Personal Library — Add a Book")
        self.geometry("760x760")
        self.minsize(580, 600)
        self.entries: dict[str, tk.Widget] = {}
        self.status = tk.StringVar(value="Scan an ISBN barcode or enter an ISBN, then press Enter.")
        self._build_form()

    def _build_form(self) -> None:
        root = ttk.Frame(self, padding=18)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(2, weight=1)
        root.rowconfigure(7, weight=1)

        ttk.Label(root, text="Scan or enter ISBN").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=6)
        self.isbn_entry = ttk.Entry(root)
        self.isbn_entry.grid(row=0, column=1, sticky="ew", pady=6)
        self.isbn_entry.bind("<Return>", self._scan_isbn)
        self.isbn_entry.focus_set()
        ttk.Button(root, text="Look up", command=self._scan_isbn).grid(row=0, column=2, padx=(8, 0), pady=6)

        for row, (key, label) in enumerate(FIELDS, start=1):
            ttk.Label(root, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=5)
            if key in MULTILINE_FIELDS:
                widget = tk.Text(root, height=5, wrap="word", undo=True)
                widget.grid(row=row, column=1, columnspan=2, sticky="nsew", pady=5)
                root.rowconfigure(row, weight=1)
            else:
                widget = ttk.Entry(root)
                widget.grid(row=row, column=1, columnspan=2, sticky="ew", pady=5)
            self.entries[key] = widget

        ttk.Label(root, textvariable=self.status, wraplength=680).grid(
            row=9, column=0, columnspan=3, sticky="w", pady=(12, 6)
        )
        buttons = ttk.Frame(root)
        buttons.grid(row=10, column=0, columnspan=3, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Clear / enter manually", command=self._clear_form).pack(side="left", padx=5)
        ttk.Button(buttons, text="Add book to library", command=self._add_book).pack(side="left", padx=5)

    def _get_value(self, key: str) -> str:
        widget = self.entries[key]
        if isinstance(widget, tk.Text):
            return widget.get("1.0", "end-1c").strip()
        return widget.get().strip()

    def _set_value(self, key: str, value: str) -> None:
        widget = self.entries[key]
        if isinstance(widget, tk.Text):
            widget.delete("1.0", "end")
            widget.insert("1.0", value)
        else:
            widget.delete(0, "end")
            widget.insert(0, value)

    def _scan_isbn(self, _event=None) -> None:
        isbn = clean_isbn(self.isbn_entry.get())
        if not re.fullmatch(r"(?:\d{10}|\d{13}|\d{9}X)", isbn):
            self.status.set("Enter a valid 10- or 13-character ISBN. You can still fill the form manually.")
            return
        self.isbn_entry.delete(0, "end")
        self.isbn_entry.insert(0, isbn)
        self._set_value("isbn", isbn)
        self.status.set("Looking up ISBN in Google Books…")
        threading.Thread(target=self._lookup_worker, args=(isbn,), daemon=True).start()

    def _lookup_worker(self, isbn: str) -> None:
        try:
            book = find_book_by_isbn(isbn)
            self.after(0, self._show_lookup_result, book, isbn)
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as error:
            self.after(0, self.status.set, f"Google Books lookup failed ({error}). Enter or correct the details manually.")

    def _show_lookup_result(self, book: dict[str, str] | None, isbn: str) -> None:
        if book:
            for key, _label in FIELDS:
                self._set_value(key, book.get(key, ""))
            self.status.set("Book found. Verify or edit these details, then add the bookshelf, notes, and tags before saving.")
        else:
            self._set_value("isbn", isbn)
            self.status.set("ISBN not found in Google Books. Enter the book details manually, then save.")

    def _clear_form(self) -> None:
        self.isbn_entry.delete(0, "end")
        for key, _label in FIELDS:
            self._set_value(key, "")
        self.status.set("Form cleared. Scan an ISBN or enter the details manually.")
        self.isbn_entry.focus_set()

    def _add_book(self) -> None:
        values = {key: self._get_value(key) for key, _label in FIELDS}
        if not values["title"]:
            messagebox.showerror("Missing title", "Enter a book title before adding it to the library.")
            return
        if values["pages"] and not values["pages"].isdigit():
            messagebox.showerror("Invalid page length", "Page length must be a whole number or blank.")
            return
        self.status.set("Connecting to Google Sheets…")
        threading.Thread(target=self._save_worker, args=(values,), daemon=True).start()

    def _save_worker(self, values: dict[str, str]) -> None:
        try:
            service = get_sheets_service()
            metadata = service.spreadsheets().get(
                spreadsheetId=SPREADSHEET_ID,
                fields="sheets.properties(title,sheetId)",
            ).execute()
            sheets = metadata.get("sheets", [])
            if not sheets:
                raise ValueError("The spreadsheet has no worksheets.")
            sheet_title = sheets[0]["properties"]["title"]
            header_range = f"'{sheet_title.replace(chr(39), chr(39) * 2)}'!1:1"
            header_response = service.spreadsheets().values().get(
                spreadsheetId=SPREADSHEET_ID,
                range=header_range,
            ).execute()
            headers = header_response.get("values", [[]])[0]
            columns = {normalize_header(header): index for index, header in enumerate(headers)}
            missing = [label for _key, label in FIELDS if normalize_header(label) not in columns]
            if missing:
                raise ValueError("Missing sheet columns: " + ", ".join(missing))
            row = [""] * len(headers)
            for key, label in FIELDS:
                row[columns[normalize_header(label)]] = values[key]
            end_column = column_letter(len(headers))
            target_range = f"'{sheet_title.replace(chr(39), chr(39) * 2)}'!A:{end_column}"
            service.spreadsheets().values().append(
                spreadsheetId=SPREADSHEET_ID,
                range=target_range,
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": [row]},
            ).execute()
            self.after(0, self._save_success)
        except (GoogleAuthError, HttpError, OSError, ValueError, KeyError) as error:
            self.after(0, self.status.set, f"Could not add book: {error}")
            self.after(0, messagebox.showerror, "Could not add book", str(error))

    def _save_success(self) -> None:
        self.status.set("Book added to the Google Sheet.")
        self._clear_form()
        self.status.set("Book added to the Google Sheet. Scan the next ISBN when ready.")


if __name__ == "__main__":
    LibraryManager().mainloop()

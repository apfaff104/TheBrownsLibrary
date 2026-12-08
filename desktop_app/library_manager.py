"""Scan ISBNs, review book details, and append approved books to the local catalogue."""

from __future__ import annotations

import csv
import json
import re
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

APP_DIRECTORY = Path(__file__).resolve().parent
CREDENTIALS_FILE = APP_DIRECTORY / "credentials.json"
CSV_FILE = APP_DIRECTORY.parent / "Assets" / "thebrowns_library.csv"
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


def normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.strip().lower())


def clean_isbn(value: str) -> str:
    return re.sub(r"[\s-]", "", value).upper()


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


def csv_contains_isbn(isbn: str) -> bool:
    normalized_isbn = clean_isbn(isbn)
    if not normalized_isbn:
        return False

    with CSV_LOCK:
        if not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0:
            return False
        with CSV_FILE.open("r", newline="", encoding="utf-8") as csv_file:
            reader = csv.reader(csv_file)
            headers = next(reader, [])
            columns = {normalize_header(header): index for index, header in enumerate(headers)}
            isbn_index = columns.get(normalize_header("ISBN"))
            if isbn_index is None:
                raise ValueError("The CSV is missing the ISBN column.")
            return any(
                len(row) > isbn_index and clean_isbn(row[isbn_index]) == normalized_isbn
                for row in reader
            )


def append_book_to_csv(values: dict[str, str]) -> None:
    expected_headers = [label for _key, label in FIELDS]
    with CSV_LOCK:
        write_header = not CSV_FILE.exists() or CSV_FILE.stat().st_size == 0
        if write_header:
            headers = expected_headers
        else:
            with CSV_FILE.open("r", newline="", encoding="utf-8") as csv_file:
                headers = next(csv.reader(csv_file), [])

            columns = {normalize_header(header): index for index, header in enumerate(headers)}
            missing = [header for header in expected_headers if normalize_header(header) not in columns]
            if missing:
                raise ValueError("Missing CSV columns: " + ", ".join(missing))

        columns = {normalize_header(header): index for index, header in enumerate(headers)}
        row = [""] * len(headers)
        for key, label in FIELDS:
            row[columns[normalize_header(label)]] = values[key]

        with CSV_FILE.open("a", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            if write_header:
                writer.writerow(headers)
            writer.writerow(row)


class LibraryManager(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Personal Library — Add a Book")
        self.geometry("760x220")
        self.minsize(580, 200)
        self.entries: dict[str, tk.Widget] = {}
        self.status = tk.StringVar(value="Scan an ISBN barcode or enter an ISBN, then press Enter.")
        self._build_form()

    def _build_form(self) -> None:
        root = ttk.Frame(self, padding=18)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(3, weight=1)

        ttk.Label(root, text="Scan or enter ISBN").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=6)
        self.isbn_entry = ttk.Entry(root)
        self.isbn_entry.grid(row=0, column=1, sticky="ew", pady=6)
        self.isbn_entry.bind("<Return>", self._scan_isbn)
        self.isbn_entry.focus_set()
        self.entries["isbn"] = self.isbn_entry
        ttk.Button(root, text="Look up", command=self._scan_isbn).grid(row=0, column=2, padx=(8, 0), pady=6)

        self.manual_button = ttk.Button(root, text="Enter manually", command=self._show_manual_form)
        self.status_label = ttk.Label(root, textvariable=self.status, wraplength=680)
        self.status_label.grid(row=2, column=0, columnspan=3, sticky="w", pady=(12, 6))

        self.details_frame = ttk.Frame(root)
        self.details_frame.columnconfigure(1, weight=1)
        detail_row = 0
        for key, label in FIELDS:
            if key == "isbn":
                continue
            ttk.Label(self.details_frame, text=label).grid(
                row=detail_row, column=0, sticky="nw", padx=(0, 12), pady=5
            )
            if key in MULTILINE_FIELDS:
                widget = tk.Text(self.details_frame, height=5, wrap="word", undo=True)
                widget.grid(row=detail_row, column=1, sticky="nsew", pady=5)
                self.details_frame.rowconfigure(detail_row, weight=1)
            else:
                widget = ttk.Entry(self.details_frame)
                widget.grid(row=detail_row, column=1, sticky="ew", pady=5)
            self.entries[key] = widget
            detail_row += 1

        buttons = ttk.Frame(self.details_frame)
        buttons.grid(row=detail_row, column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="Start over", command=self._clear_form).pack(side="left", padx=5)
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

    def _hide_details(self) -> None:
        if self.details_frame.winfo_manager():
            self.details_frame.grid_remove()
        if self.manual_button.winfo_manager():
            self.manual_button.grid_remove()
        self.geometry("760x220")

    def _show_details(self) -> None:
        if self.manual_button.winfo_manager():
            self.manual_button.grid_remove()
        self.details_frame.grid(row=3, column=0, columnspan=3, sticky="nsew")
        self.geometry("760x760")

    def _show_manual_option(self) -> None:
        if self.details_frame.winfo_manager():
            self.details_frame.grid_remove()
        self.manual_button.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.geometry("760x250")

    def _show_manual_form(self) -> None:
        for key, _label in FIELDS:
            if key != "isbn":
                self._set_value(key, "")
        self._show_details()
        self.status.set("Enter the book details, then add it to the library.")
        self.entries["title"].focus_set()

    def _scan_isbn(self, _event=None) -> None:
        isbn = clean_isbn(self.isbn_entry.get())
        if not re.fullmatch(r"(?:\d{10}|\d{13}|\d{9}X)", isbn):
            self.status.set("Enter a valid 10- or 13-character ISBN.")
            return
        self.isbn_entry.delete(0, "end")
        self.isbn_entry.insert(0, isbn)
        for key, _label in FIELDS:
            if key != "isbn":
                self._set_value(key, "")
        self._hide_details()
        self.status.set("Looking up ISBN in Google Books…")
        threading.Thread(target=self._lookup_worker, args=(isbn,), daemon=True).start()

    def _lookup_worker(self, isbn: str) -> None:
        try:
            book = find_book_by_isbn(isbn)
            self.after(0, self._show_lookup_result, book, isbn)
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as error:
            self.after(0, self._lookup_failed, str(error))

    def _lookup_failed(self, error: str) -> None:
        self._show_manual_option()
        self.status.set(f"Google Books lookup failed ({error}). You can enter the details manually.")

    def _show_lookup_result(self, book: dict[str, str] | None, isbn: str) -> None:
        if book:
            for key, _label in FIELDS:
                self._set_value(key, book.get(key, ""))
            self._show_details()
            self.status.set("Book found. Verify or edit these details, then add it to the library.")
        else:
            self.isbn_entry.delete(0, "end")
            self.isbn_entry.insert(0, isbn)
            self._show_manual_option()
            self.status.set("ISBN not found in Google Books. Choose Enter manually to add the details.")

    def _clear_form(self) -> None:
        for key, _label in FIELDS:
            self._set_value(key, "")
        self._hide_details()
        self.status.set("Form cleared. Scan an ISBN to look up a book.")
        self.isbn_entry.focus_set()

    def _confirm_duplicate_isbn(self) -> bool:
        dialog = tk.Toplevel(self)
        dialog.title("Duplicate ISBN")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.geometry("430x150")
        result = {"continue": False}

        def continue_adding() -> None:
            result["continue"] = True
            dialog.destroy()

        content = ttk.Frame(dialog, padding=16)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text="You have already entered this book. Are you sure you want to enter it again?",
            wraplength=390,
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

    def _add_book(self) -> None:
        values = {key: self._get_value(key) for key, _label in FIELDS}
        if not values["title"]:
            messagebox.showerror("Missing title", "Enter a book title before adding it to the library.")
            return
        if values["pages"] and not values["pages"].isdigit():
            messagebox.showerror("Invalid page length", "Page length must be a whole number or blank.")
            return
        try:
            duplicate = bool(values["isbn"]) and csv_contains_isbn(values["isbn"])
        except (csv.Error, OSError, ValueError) as error:
            self.status.set(f"Could not check ISBN: {error}")
            messagebox.showerror("Could not check ISBN", str(error), parent=self)
            return
        if duplicate and not self._confirm_duplicate_isbn():
            return
        self.status.set("Saving book to the local catalogue…")
        threading.Thread(target=self._save_worker, args=(values,), daemon=True).start()

    def _save_worker(self, values: dict[str, str]) -> None:
        try:
            append_book_to_csv(values)
            self.after(0, self._save_success)
        except (csv.Error, OSError, ValueError) as error:
            self.after(0, self.status.set, f"Could not save book: {error}")
            self.after(0, messagebox.showerror, "Could not save book", str(error))

    def _save_success(self) -> None:
        self._clear_form()
        self.status.set(f"Book added to {CSV_FILE.name}. Scan the next ISBN when ready.")


if __name__ == "__main__":
    LibraryManager().mainloop()

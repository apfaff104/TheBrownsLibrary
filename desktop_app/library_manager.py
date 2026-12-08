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
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

APP_DIRECTORY = Path(__file__).resolve().parent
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
    "Other Sesonal",
    "Film",
    "Dance",
    "Other",
]
VINYL_FIELDS = [
    ("title", "Album title"),
    ("artist", "Artist"),
    ("year", "Year"),
    ("label", "Label"),
    ("format", "Format"),
    ("genre", "Genre"),
    ("discogs_url", "Discogs URL"),
    ("vinyl_cover", "Vinyl cover image"),
    ("shelf", "Bookshelf"),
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
]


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
        headers = CSV_HEADERS + [
            header for header in old_headers if normalize_header(header) not in expected_columns
        ]
        if all(normalize_header(header) in old_columns for header in CSV_HEADERS):
            return old_headers

        temp_file = CSV_FILE.with_name(CSV_FILE.name + ".tmp")
        try:
            with temp_file.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=headers)
                writer.writeheader()
                for old_row in rows:
                    normalized_row = {
                        normalize_header(key): value or "" for key, value in old_row.items() if key
                    }
                    migrated_row = {
                        header: normalized_row.get(normalize_header(header), "")
                        for header in headers
                    }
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
    row_values = {
        "Type": "Book" if item_type == "book" else "Vinyl",
        "Book Title": values.get("title", ""),
        "ISBN": values.get("identifier", ""),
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
    }
    columns = {normalize_header(header): index for index, header in enumerate(headers)}
    row = [""] * len(headers)
    for header, value in row_values.items():
        column = columns.get(normalize_header(header))
        if column is not None:
            row[column] = value

    with CSV_LOCK, CSV_FILE.open("a", newline="", encoding="utf-8") as csv_file:
        csv.writer(csv_file).writerow(row)


class LibraryManager(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Ex Libris the Brown Family — Library Entry")
        self.geometry("620x440")
        self.minsize(520, 380)
        self.configure(background=FLORAL_WHITE)
        self._configure_style()
        self.logo_large = self._load_logo(LOGO_LARGE_FILE)
        self.logo_small = self._load_logo(LOGO_SMALL_FILE)
        self.forms: dict[str, dict] = {}
        self.pages: dict[str, ttk.Frame] = {}
        self.active_type = "book"
        self._build_form()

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
        if self.logo_large:
            ttk.Label(self.start_frame, image=self.logo_large).pack(pady=(0, 8))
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
        ttk.Button(choices, text="Books", command=lambda: self._open_entry_app("book")).pack(
            side="left", padx=10, ipadx=18, ipady=8
        )
        ttk.Button(choices, text="Vinyls", command=lambda: self._open_entry_app("vinyl")).pack(
            side="left", padx=10, ipadx=18, ipady=8
        )

        self.notebook = ttk.Notebook(self)
        book_page = ttk.Frame(self.notebook, padding=16)
        vinyl_page = ttk.Frame(self.notebook, padding=16)
        self.pages = {"book": book_page, "vinyl": vinyl_page}
        self.notebook.add(book_page, text="Books")
        self.notebook.add(vinyl_page, text="Vinyls")
        self._build_media_form(book_page, "book")
        self._build_media_form(vinyl_page, "vinyl")
        self.notebook.bind("<<NotebookTabChanged>>", self._tab_changed)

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
        if self.logo_small:
            ttk.Label(page, image=self.logo_small).grid(row=0, column=3, padx=(12, 0), pady=2, sticky="e")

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
        details_frame = ttk.Frame(page)
        details_frame.columnconfigure(1, weight=1)
        fields = BOOK_FORM_FIELDS if media_type == "book" else VINYL_FIELDS
        for row, (key, label) in enumerate(fields):
            ttk.Label(details_frame, text=label).grid(
                row=row, column=0, sticky="nw", padx=(0, 12), pady=5
            )
            if key in MULTILINE_FIELDS:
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

        buttons = ttk.Frame(details_frame)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(8, 0))
        ttk.Button(
            buttons,
            text="Start over",
            command=lambda item_type=media_type: self._clear_form(item_type),
        ).pack(side="left", padx=5)
        add_label = "Add book to library" if media_type == "book" else "Add vinyl to library"
        ttk.Button(
            buttons,
            text=add_label,
            command=lambda item_type=media_type: self._add_item(item_type),
        ).pack(side="left", padx=5)
        self.forms[media_type] = {
            "entries": entries,
            "identifier_entry": identifier_entry,
            "manual_button": manual_button,
            "details_frame": details_frame,
            "status": status,
        }

    def _open_entry_app(self, media_type: str) -> None:
        self.start_frame.pack_forget()
        self.notebook.pack(fill="both", expand=True)
        self.notebook.select(self.pages[media_type])
        self.geometry("760x260")
        self.forms[media_type]["identifier_entry"].focus_set()

    def _tab_changed(self, _event=None) -> None:
        selected = self.notebook.index(self.notebook.select())
        self.active_type = "book" if selected == 0 else "vinyl"
        self.title("Personal Library — Add a Book" if self.active_type == "book" else "Personal Library — Add Vinyl")
        form = self.forms[self.active_type]
        self.geometry("760x760" if form["details_frame"].winfo_manager() else "760x260")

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
        if form["details_frame"].winfo_manager():
            form["details_frame"].grid_remove()
        self.geometry("760x260")

    def _show_details(self, media_type: str) -> None:
        form = self.forms[media_type]
        form["details_frame"].grid(row=3, column=0, columnspan=4, sticky="nsew")
        self.geometry("760x760")

    def _show_manual_option(self, media_type: str) -> None:
        form = self.forms[media_type]
        if form["details_frame"].winfo_manager():
            form["details_frame"].grid_remove()
        self.geometry("760x260")

    def _show_manual_form(self, media_type: str) -> None:
        form = self.forms[media_type]
        for key in form["entries"]:
            if key != "identifier":
                self._set_value(media_type, key, "")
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
            for key in form["entries"]:
                self._set_value(media_type, key, values.get(key, ""))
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
        self.forms[media_type]["status"].set(
            f"{item_name} added to library. Remember to push changes to GitHub for the additions to be live online."
        )


if __name__ == "__main__":
    LibraryManager().mainloop()

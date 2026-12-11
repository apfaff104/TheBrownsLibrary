# The Browns Library

A static GitHub Pages catalogue backed by [`Assets/thebrowns_library.csv`](./Assets/thebrowns_library.csv), plus a desktop app for adding books and vinyl records to the same file.

> **Public data:** GitHub Pages serves this catalogue publicly. The website displays the CSV's book and vinyl information—including Notes—to anyone who can access the site. The browser password screen is cosmetic only; it does not protect the CSV or source files. Do not put private or sensitive information in the CSV.

## Catalogue CSV

The website and desktop app use [`Assets/thebrowns_library.csv`](./Assets/thebrowns_library.csv). Its first row contains the original book columns, a `Type` column, vinyl metadata columns, and a final `Quantity` column. Column capitalization and order are flexible.

- `Type` (`Book` or `Vinyl`)
- `Book Title` (for vinyl rows, the album title)
- `ISBN` (book ISBN or an optional legacy vinyl barcode / UPC; not the Discogs Catalog#)
- `Book cover image`
- `page length`
- `Bookshelf`
- `Summary`
- `Notes`
- `Tags`
- `Artist`
- `Year`
- `Label`
- `Catalog#` (Discogs catalog number)
- `Format`
- `Genre`
- `Discogs URL`
- `Vinyl cover image`
- `side_A`–`side_H` (vinyl track lists for up to four disks: A/B on disk 1, C/D on disk 2, E/F on disk 3, and G/H on disk 4)
- `checkout_person` (first name only while a book is checked out)
- `checkout_date` (the current checkout date)
- `Quantity` (number of copies; defaults to `1`, and is stored as the final CSV column)

Keep the header row intact. The CSV can be edited directly with a CSV editor or text editor. ISBN and UPC values are kept as text; when using spreadsheet software, import those columns as Text before saving to prevent scientific notation or precision loss. The website reads the local asset file when deployed; changes to the CSV must be published along with the website. The website displays a checked-out banner on checked-out book covers and shows the borrower's first name and checkout date on the book detail page. Available book and vinyl detail pages include **Request to Borrow**; the form opens a prefilled email draft in the visitor's email app, which they can review and send. The site header's **Browse the Library Visually** button opens the visual shelf map. Its Books and Vinyls areas open their respective visual views, numbered shelf regions filter the catalog to that shelf, and genre regions filter the catalog to that vinyl genre.

## Run the desktop library entry app

When opened, the app asks whether you want to add **Books** or **Vinyls**, or use **Check out/ check in**. The opening window centers itself and adjusts to the available screen size, scaling down its logo on shorter displays. The entry screen has tabs so you can switch between Books and Vinyls. Both the entry and check-out/check-in screens have a **Return to Main Menu** button at the upper right and display the logo at the bottom right. Books are looked up by ISBN through Google Books; when an ISBN is already in the library, choose **Edit** to load the saved details, then confirm with **Continue** to overwrite that row. Quantity can be set for both books and vinyl records; the website shows it on item details only when it is 2 or more. On the book tab, **Generate Barcode** adds the ISBN-13 and title to `Assets/brownlibrary_barcodes_FORPRINT.PDF`, using 60 labels per letter-sized page. If an ISBN-10 is entered, it is converted to ISBN-13 and replaces the saved book's ISBN (and the current form value) so scans of the generated barcode match that book. An append-only JSON history in `Assets` lets the app rebuild the PDF without dropping previous labels; generated barcode files are excluded from Git. Vinyl collections can be imported from a Discogs CSV or added manually. Choose vinyl genres manually from the dropdown; a genre is required before saving. Options: Classical, Jazz, Christian Contemporary, Vintage Vocals, Christmas, Other Sesonal, Film, Dance, and Other. The vinyl form also lets you choose one, two, three, or four disks and shows only the corresponding track-list fields. The Bookshelf field is a dropdown for numbers 1–24, with a button to open the shelf-numbering reference image. The Discogs CSV importer uses release IDs for exact duplicate matching, updates matching entries, and leaves existing fields unchanged when the export value is blank. Catalog# is stored separately from the UPC.
The check-out/check-in screen matches exact ISBN / UPC values in the catalogue and records each event in `Assets/checkout_in_brownslibrary.csv`. This log contains borrower names and email addresses, so do not commit or publish it; the website uses only the first name and checkout date stored in the library CSV. When adding a library item, the app reuses the first blank row and removes any other blank rows. For checkout history, it removes blank rows before appending a new event so transaction order stays correct. Keep identifiers as full text values; ISBNs rounded or converted to scientific notation in the catalogue cannot be matched reliably to scanned ISBNs.

### Refresh and publish from the desktop app

The opening screen's **Refresh your Repository** button runs a fast-forward-only Git pull for the current branch. It refuses to pull when there are local changes (except the private checkout history file), and never discards work. After adding an item or completing check-in/check-out, use **Commit & Push Changes** at the bottom of the form. It commits only `Assets/thebrowns_library.csv`; the checkout history and other working-tree files are not included. The push targets the current branch's configured upstream, so merge that branch into the GitHub Pages branch when needed. Git for Windows, a configured branch upstream, and GitHub authentication are required. GitHub Desktop may remain open; the app uses the same Git working tree.

1. Install Python 3.10 or newer.
2. From the repository root, install the app dependencies into the same Python environment used to run it:

   ```powershell
   python -m pip install -r requirements-build.txt
   ```

   This includes ReportLab, which the barcode PDF generator requires. In VS Code, select that same environment as the Python interpreter.
3. Create a Google Books API key in Google Cloud Console, enable the Google Books API for that project, and restrict the key to that API.
4. Save the key in `desktop_app/credentials.json` (the file is gitignored):

   ```json
   {
     "google_books_api_key": "YOUR_GOOGLE_BOOKS_API_KEY"
   }
   ```

5. Run the app from the repository root:

   ```powershell
   python desktop_app/library_manager.py
   ```

### Build a Windows executable

With the project virtual environment available, install the build dependency and run the build script:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\desktop_app\build_exe.ps1
```

This creates `desktop_app/library_manager.exe`, which can run without Python installed. Create a desktop shortcut to that executable. Keep it in `desktop_app` and keep the repository's `Assets` folder in place; the app reads and writes the catalogue there. Keep `desktop_app/credentials.json` beside the executable—credentials are not bundled into the EXE.

The app adds `Type`, `Quantity`, and vinyl metadata columns to the CSV while retaining existing book columns and data. Existing rows receive a quantity of `1` when the schema is migrated. Discogs CSV imports store the album title in `Book Title`, the Discogs catalog number in `Catalog#`, and a release URL in `Discogs URL`; the Discogs `release_id` is used for duplicate matching. Discogs imports do not treat Catalog# as an ISBN or UPC.

## Publish with GitHub Pages

1. Push the repository to GitHub.
2. In the repository's **Settings → Pages**, choose **Deploy from a branch**, select the `main` branch and `/ (root)`, then save.
3. Wait for the Pages deployment. The site is served from `index.html` and reads `Assets/thebrowns_library.csv` directly in the visitor's browser. It uses `Assets/ex libris stamp_green.png` for its fixed logo and background watermark; keep that asset at this path.

The website has separate **Books** and **Vinyls** tabs. It supports search, type-specific sorting, and an item detail view; vinyl details include artist, year, label, catalog number, format, genre, track listings grouped by disk for up to four disks, and a link to Discogs. In the full vinyl catalogue and genre-filtered vinyl catalogues opened through the Visual Library, **Make Playlist Requests** lets visitors select and reorder albums, then opens a prefilled email draft. Browser Back and the detail view's Back button return to the list.

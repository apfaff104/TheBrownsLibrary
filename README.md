# The Browns Library

A static GitHub Pages catalogue backed by [`Assets/thebrowns_library.csv`](./Assets/thebrowns_library.csv), plus a desktop app for adding books and vinyl records to the same file.

> **Public data:** GitHub Pages serves this catalogue publicly. The website displays the CSV's book and vinyl information—including Notes—to anyone who can access the site. The browser password screen is cosmetic only; it does not protect the CSV or source files. Do not put private or sensitive information in the CSV.

## Catalogue CSV

The website and desktop app use [`Assets/thebrowns_library.csv`](./Assets/thebrowns_library.csv). Its first row contains the original book columns plus a `Type` column and vinyl metadata columns. Column capitalization and order are flexible.

- `Type` (`Book` or `Vinyl`)
- `Book Title` (for vinyl rows, the album title)
- `ISBN` (for vinyl rows, the scanned barcode / UPC)
- `Book cover image`
- `page length`
- `Bookshelf`
- `Summary`
- `Notes`
- `Tags`
- `Artist`
- `Year`
- `Label`
- `Format`
- `Genre`
- `Discogs URL`
- `Vinyl cover image`

Keep the header row intact. The CSV can be edited directly with a CSV editor or text editor. The website reads the local asset file when deployed; changes to the CSV must be published along with the website.

## Run the desktop library entry app

When opened, the app asks whether you want to add **Books** or **Vinyls**. The entry screen has tabs so you can switch between the two types. Books are looked up by ISBN through Google Books; vinyl records are searched by barcode / UPC through Discogs. If a barcode has multiple Discogs matches, choose the correct release. If no match is found or the lookup fails, choose **Enter manually**. Choose vinyl genres manually from the dropdown; a genre is required before saving. Options: Classical, Jazz, Christian Contemporary, Vintage Vocals, Christmas, Other Sesonal, Film, Dance, and Other. The Bookshelf field is a dropdown for numbers 1–24, with a button to open the shelf-numbering reference image.

1. Install Python 3.10 or newer. The app uses only Python's standard library; no packages need to be installed.
2. Create a Google Books API key in Google Cloud Console, enable the Google Books API for that project, and restrict the key to that API.
3. Generate a Discogs personal access token from your Discogs developer settings.
4. Save both credentials in `desktop_app/credentials.json` (the file is gitignored). Add the Discogs token without removing your Google Books key:

   ```json
   {
     "google_books_api_key": "YOUR_GOOGLE_BOOKS_API_KEY",
     "discogs_user_token": "YOUR_DISCOGS_PERSONAL_ACCESS_TOKEN"
   }
   ```

5. Run the app from the repository root:

   ```powershell
   python desktop_app/library_manager.py
   ```

The app adds `Type` and vinyl metadata columns to the CSV while retaining the original book columns and data. Vinyl rows store the album title in `Book Title` and barcode / UPC in `ISBN`. Before saving, the app checks for a duplicate identifier of the same type and asks you to confirm.

## Publish with GitHub Pages

1. Push the repository to GitHub.
2. In the repository's **Settings → Pages**, choose **Deploy from a branch**, select the `main` branch and `/ (root)`, then save.
3. Wait for the Pages deployment. The site is served from `index.html` and reads `Assets/thebrowns_library.csv` directly in the visitor's browser. It uses `Assets/ex libris stamp_green.png` for its fixed logo and background watermark; keep that asset at this path.

The website has separate **Books** and **Vinyls** tabs. It supports search, type-specific sorting, and an item detail view; vinyl details include artist, year, label, format, genre, and a link to Discogs. Browser Back and the detail view's Back button return to the list.

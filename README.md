# The Browns Library

A static GitHub Pages catalogue backed by [`Assets/thebrowns_library.csv`](./Assets/thebrowns_library.csv), plus a small desktop ISBN-entry tool that appends books to the same file.

> **Public data:** GitHub Pages serves this catalogue publicly. The website displays the CSV's book information—including Notes—to anyone who can access the site. Do not put private or sensitive information in the CSV.

## Catalogue CSV

The website and desktop app use [`Assets/thebrowns_library.csv`](./Assets/thebrowns_library.csv). Its first row must contain these columns (capitalization and column order are flexible):

- `Book Title`
- `ISBN`
- `Book cover image`
- `page length`
- `Bookshelf`
- `Summary`
- `Notes`
- `Tags`

Keep the header row intact. The CSV can be edited directly with a CSV editor or text editor. The website reads the local asset file when deployed; changes to the CSV must be published along with the website.

## Run the desktop ISBN entry app

The app initially shows only the ISBN lookup. Scan or type an ISBN and press Enter (most scanners can be configured to send Enter after each scan). When Google Books recognizes it, the book fields appear filled in for review. If it is not found or lookup fails, choose **Enter manually** to show the fields and enter the details yourself.

1. Install Python 3.10 or newer. The app uses only Python's standard library; no packages need to be installed.
2. Create a Google Books API key in Google Cloud Console, enable the Google Books API for that project, and restrict the key to that API.
3. Save the key in `desktop_app/credentials.json` using this format (the file is gitignored):

   ```json
   {
     "google_books_api_key": "YOUR_API_KEY"
   }
   ```

4. Run the app from the repository root:

   ```powershell
   python desktop_app/library_manager.py
   ```

The app reads the key when looking up an ISBN, then appends a row containing all eight columns to `Assets/thebrowns_library.csv`. It writes the header row automatically if the CSV is empty or does not yet exist. Before saving, it checks the CSV for the ISBN and asks you to confirm if that ISBN is already present.

## Publish with GitHub Pages

1. Push the repository to GitHub.
2. In the repository's **Settings → Pages**, choose **Deploy from a branch**, select the `main` branch and `/ (root)`, then save.
3. Wait for the Pages deployment. The site is served from `index.html` and reads `Assets/thebrowns_library.csv` directly in the visitor's browser.

The website supports text search across title, ISBN, bookshelf, summary, notes, and tags; sorting by title, bookshelf, or page length; and a detail view for each book. Browser Back and the detail view's Back button return to the list.

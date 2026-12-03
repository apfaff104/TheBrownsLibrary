# The Browns Library

A static GitHub Pages catalogue backed by a Google Sheet, plus a small desktop ISBN-entry tool.

> **Public data:** GitHub Pages serves this catalogue publicly. The page downloads the sheet as CSV, so every displayed field—including Notes—is visible to anyone who can access the site. The sheet must allow public viewing for the website to load. Do not put private or sensitive information in the sheet.

## Google Sheet setup

The site and desktop app use spreadsheet ID `1AinpoXGAt-2ZWYnpDLcWpbaEbFtZJZSzcl99RfH_eL8`. The first worksheet must have these headers (capitalization is flexible):

- `Book Title`
- `ISBN`
- `Book cover image`
- `page length`
- `Bookshelf`
- `Summary`
- `Notes`
- `Tags`

To make the catalogue readable by the public site, set the spreadsheet's General access to **Anyone with the link — Viewer**. In [app.js](./app.js), set `SHEET_GID` to the numeric `gid` from the URL of the worksheet to display (the default is `0`). Keep the header row in the worksheet.

## Run the desktop ISBN entry app

The scanner works as a keyboard input device: click/focus the ISBN field, scan, then press Enter (most scanners can be configured to send Enter after each scan). You can also type an ISBN. Google Books fills the available title, cover URL, page count, and description; verify and edit them, and enter the bookshelf, notes, and tags before saving. If no exact ISBN match is found, enter the details manually.

1. Install Python 3.10 or newer.
2. From the repository root, create a virtual environment and install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. In Google Cloud Console, create a project, enable the **Google Sheets API**, and create an OAuth client ID with application type **Desktop app**. Download its JSON file to `desktop_app/credentials.json` (do not commit it; it is gitignored).
4. Share the spreadsheet with the Google account you will use in the OAuth sign-in flow, with Editor access.
5. Run the app from the repository root:

   ```powershell
   python desktop_app/library_manager.py
   ```

   The first run opens a browser for Google authorization. The refresh token is stored locally in `desktop_app/token.json`, which is also gitignored.

The app appends rows to the first worksheet and maps values by header name, so the column order can vary. If headers are missing, it reports which ones need adding. Keep `credentials.json` and `token.json` private.

## Publish with GitHub Pages

1. Push the repository to GitHub.
2. In the repository's **Settings → Pages**, choose **Deploy from a branch**, select the `main` branch and `/ (root)`, then save.
3. Wait for the Pages deployment. The site is served from `index.html` and reads the Google Sheet directly in the visitor's browser.

The website supports text search across title, ISBN, bookshelf, summary, notes, and tags; sorting by title, bookshelf, or page length; and a detail view for each book. Browser Back and the detail view's Back button return to the list.

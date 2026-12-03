const SHEET_ID = "1AinpoXGAt-2ZWYnpDLcWpbaEbFtZJZSzcl99RfH_eL8";
const SHEET_GID = "0";
const CSV_URL = `https://docs.google.com/spreadsheets/d/${SHEET_ID}/export?format=csv&gid=${SHEET_GID}`;

const fields = [
  ["title", "Book Title"],
  ["isbn", "ISBN"],
  ["cover", "Book cover image"],
  ["pages", "page length"],
  ["shelf", "Bookshelf"],
  ["summary", "Summary"],
  ["notes", "Notes"],
  ["tags", "Tags"],
];

const listView = document.querySelector("#library-view");
const detailView = document.querySelector("#detail-view");
const list = document.querySelector("#book-list");
const searchInput = document.querySelector("#search-input");
const sortSelect = document.querySelector("#sort-select");
const statusMessage = document.querySelector("#status-message");
const bookCount = document.querySelector("#book-count");
const bookDetail = document.querySelector("#book-detail");
const backButton = document.querySelector("#back-button");
let books = [];

function parseCsv(text) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;

  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        cell += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ",") {
      row.push(cell);
      cell = "";
    } else if (char === "\n" || char === "\r") {
      if (char === "\r" && text[i + 1] === "\n") i += 1;
      row.push(cell);
      if (row.some((value) => value.trim() !== "")) rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += char;
    }
  }
  row.push(cell);
  if (row.some((value) => value.trim() !== "")) rows.push(row);
  return rows;
}

function normalizeHeader(value) {
  return value.replace(/^\uFEFF/, "").trim().toLowerCase().replace(/[^a-z0-9]/g, "");
}

function readBooks(csv) {
  const [headerRow, ...rows] = parseCsv(csv);
  if (!headerRow) throw new Error("The sheet is empty or has no header row.");
  const indexes = new Map(headerRow.map((header, index) => [normalizeHeader(header), index]));
  const missing = fields.filter(([, label]) => !indexes.has(normalizeHeader(label)));
  if (missing.length) throw new Error(`Missing sheet columns: ${missing.map(([, label]) => label).join(", ")}`);
  return rows.map((row) => Object.fromEntries(fields.map(([key, label]) => [key, (row[indexes.get(normalizeHeader(label))] || "").trim()])))
    .filter((book) => book.title);
}

function bookIndexFromUrl() {
  const value = new URLSearchParams(window.location.search).get("book");
  if (value === null || !/^\d+$/.test(value)) return null;
  const index = Number(value);
  return Number.isSafeInteger(index) && index < books.length ? index : null;
}

function makeImage(src, className, title) {
  const image = document.createElement("img");
  image.className = className;
  image.alt = `Cover of ${title}`;
  image.loading = "lazy";
  image.src = src || "";
  image.addEventListener("error", () => { image.hidden = true; }, { once: true });
  if (!src) image.hidden = true;
  return image;
}

function renderList() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const searchableFields = ["title", "isbn", "shelf", "summary", "notes", "tags"];
  const filtered = books.map((book, index) => ({ book, index })).filter(({ book }) =>
    searchableFields.some((key) => book[key].toLocaleLowerCase().includes(query)));

  const sortBy = sortSelect.value;
  filtered.sort((left, right) => {
    if (sortBy.startsWith("title")) {
      const result = left.book.title.localeCompare(right.book.title, undefined, { sensitivity: "base" });
      return sortBy === "title-desc" ? -result : result;
    }
    if (sortBy.startsWith("shelf")) return left.book.shelf.localeCompare(right.book.shelf, undefined, { numeric: true, sensitivity: "base" });
    const difference = (Number(left.book.pages) || 0) - (Number(right.book.pages) || 0);
    return sortBy === "pages-desc" ? -difference : difference;
  });

  list.replaceChildren();
  for (const { book, index } of filtered) {
    const item = document.createElement("li");
    item.className = "book-card";
    const link = document.createElement("a");
    link.className = "book-link";
    link.href = `?book=${index}`;
    link.dataset.bookIndex = String(index);
    link.append(makeImage(book.cover, "book-cover", book.title));
    const title = document.createElement("span");
    title.className = "book-title";
    title.textContent = book.title;
    link.append(title);
    item.append(link);
    list.append(item);
  }
  statusMessage.textContent = filtered.length ? `Showing ${filtered.length} of ${books.length} books.` : "No books match your search.";
  bookCount.textContent = `${books.length} ${books.length === 1 ? "book" : "books"}`;
}

function addDetailField(container, label, value) {
  if (!value) return;
  const field = document.createElement("p");
  field.className = "detail-field";
  const name = document.createElement("span");
  name.className = "detail-label";
  name.textContent = label;
  const content = document.createElement("span");
  content.textContent = value;
  field.append(name, content);
  container.append(field);
}

function renderDetail(index) {
  const book = books[index];
  if (!book) return false;
  const cover = makeImage(book.cover, "detail-cover", book.title);
  const copy = document.createElement("div");
  const title = document.createElement("h1");
  title.textContent = book.title;
  copy.append(title);
  addDetailField(copy, "ISBN", book.isbn);
  addDetailField(copy, "Page length", book.pages);
  addDetailField(copy, "Bookshelf", book.shelf);
  addDetailField(copy, "Summary", book.summary);
  addDetailField(copy, "Notes", book.notes);
  addDetailField(copy, "Tags", book.tags);
  bookDetail.replaceChildren(cover, copy);
  listView.hidden = true;
  detailView.hidden = false;
  document.title = `${book.title} · My Library`;
  window.scrollTo(0, 0);
  return true;
}

function syncRoute() {
  const index = bookIndexFromUrl();
  if (index !== null && renderDetail(index)) return;
  detailView.hidden = true;
  listView.hidden = false;
  document.title = "My Library";
  renderList();
}

list.addEventListener("click", (event) => {
  const link = event.target.closest("a[data-book-index]");
  if (!link) return;
  event.preventDefault();
  window.history.pushState({ libraryDetail: true }, "", link.href);
  syncRoute();
});
searchInput.addEventListener("input", renderList);
sortSelect.addEventListener("change", renderList);
backButton.addEventListener("click", () => {
  if (window.history.state?.libraryDetail) {
    window.history.back();
  } else {
    window.history.replaceState({}, "", window.location.pathname);
    syncRoute();
  }
});
window.addEventListener("popstate", syncRoute);

async function loadLibrary() {
  try {
    const response = await fetch(CSV_URL, { cache: "no-store" });
    if (!response.ok) throw new Error(`Google Sheets returned HTTP ${response.status}.`);
    books = readBooks(await response.text());
    syncRoute();
  } catch (error) {
    console.error(error);
    bookCount.textContent = "Library unavailable";
    statusMessage.textContent = `Couldn't load the library. ${error.message} Check that the sheet is shared for public viewing and that its first tab has the expected headers.`;
  }
}

loadLibrary();

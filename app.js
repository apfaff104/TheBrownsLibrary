const CSV_URL = "Assets/thebrowns_library.csv";
const SITE_NAME = "Ex Libris the Brown Family";
const PASSWORD_SHA256 = "5ad6e73146ad977a7e29f5eb42280781866ee24a4ee3ea2e24a6a5ab51cc1397";

const requiredFields = [
  ["title", "Book Title"],
  ["isbn", "ISBN"],
  ["cover", "Book cover image"],
  ["pages", "page length"],
  ["shelf", "Bookshelf"],
  ["summary", "Summary"],
  ["notes", "Notes"],
  ["tags", "Tags"],
];
const bookSortOptions = [
  ["title-asc", "Title (A–Z)"],
  ["title-desc", "Title (Z–A)"],
  ["shelf-asc", "Bookshelf"],
  ["pages-desc", "Page length (longest)"],
  ["pages-asc", "Page length (shortest)"],
];
const vinylSortOptions = [
  ["title-asc", "Album (A–Z)"],
  ["title-desc", "Album (Z–A)"],
  ["artist-asc", "Artist"],
  ["year-desc", "Year (newest)"],
  ["year-asc", "Year (oldest)"],
];

const listView = document.querySelector("#library-view");
const detailView = document.querySelector("#detail-view");
const list = document.querySelector("#book-list");
const searchInput = document.querySelector("#search-input");
const sortSelect = document.querySelector("#sort-select");
const statusMessage = document.querySelector("#status-message");
const bookCount = document.querySelector("#book-count");
const libraryHeading = document.querySelector("#library-heading");
const collectionTabs = [...document.querySelectorAll("[data-collection]")];
const bookDetail = document.querySelector("#book-detail");
const backButton = document.querySelector("#back-button");
const requestView = document.querySelector("#request-view");
const requestBackButton = document.querySelector("#request-back-button");
const requestItemDescription = document.querySelector("#request-item-description");
const borrowRequestForm = document.querySelector("#borrow-request-form");
const requestNameInput = document.querySelector("#request-name");
const requestEmailInput = document.querySelector("#request-email");
const passwordGate = document.querySelector("#password-gate");
const passwordForm = document.querySelector("#password-form");
const passwordInput = document.querySelector("#password-input");
const passwordError = document.querySelector("#password-error");
const librarySite = document.querySelector("#library-site");
let items = [];
let activeType = "book";
let currentRequestIndex = null;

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

function readItems(csv) {
  const [headerRow, ...rows] = parseCsv(csv);
  if (!headerRow) throw new Error("The CSV is empty or has no header row.");
  const indexes = new Map(headerRow.map((header, index) => [normalizeHeader(header), index]));
  const missing = requiredFields.filter(([, label]) => !indexes.has(normalizeHeader(label)));
  if (missing.length) throw new Error(`Missing CSV columns: ${missing.map(([, label]) => label).join(", ")}`);

  const value = (row, header) => {
    const index = indexes.get(normalizeHeader(header));
    return index === undefined ? "" : (row[index] || "").trim();
  };
  return rows.map((row) => {
    const type = value(row, "Type").toLowerCase() === "vinyl" ? "vinyl" : "book";
    return {
      type,
      title: value(row, "Book Title"),
      isbn: value(row, "ISBN"),
      cover: type === "vinyl" ? value(row, "Vinyl cover image") || value(row, "Book cover image") : value(row, "Book cover image"),
      pages: value(row, "page length"),
      shelf: value(row, "Bookshelf"),
      summary: value(row, "Summary"),
      notes: value(row, "Notes"),
      tags: value(row, "Tags"),
      artist: value(row, "Artist"),
      year: value(row, "Year"),
      label: value(row, "Label"),
      format: value(row, "Format"),
      genre: value(row, "Genre"),
      discogsUrl: value(row, "Discogs URL"),
      checkoutPerson: value(row, "checkout_person"),
      checkoutDate: value(row, "checkout_date"),
    };
  }).filter((item) => item.title);
}

function itemIndexFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const value = params.get("item") ?? params.get("book");
  if (value === null || !/^\d+$/.test(value)) return null;
  const index = Number(value);
  return Number.isSafeInteger(index) && index < items.length ? index : null;
}

function requestIndexFromUrl() {
  const value = new URLSearchParams(window.location.search).get("request");
  if (value === null || !/^\d+$/.test(value)) return null;
  const index = Number(value);
  return Number.isSafeInteger(index) && index < items.length ? index : null;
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

function isItemCheckedOut(item) {
  return Boolean(item.checkoutPerson || item.checkoutDate);
}

function makeBorrowRequestButton(index) {
  const panel = document.createElement("div");
  panel.className = "borrow-request-panel";
  const button = document.createElement("button");
  button.className = "request-borrow-button";
  button.type = "button";
  button.textContent = "Request to Borrow";
  button.addEventListener("click", () => {
    window.history.pushState({ libraryRequest: true }, "", `?request=${index}`);
    syncRoute();
  });
  panel.append(button);
  return panel;
}

function renderList() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const searchableFields = activeType === "vinyl"
    ? ["title", "isbn", "artist", "year", "label", "format", "genre", "shelf", "notes", "tags"]
    : ["title", "isbn", "shelf", "summary", "notes", "tags"];
  const collection = items.map((item, index) => ({ item, index })).filter(({ item }) => item.type === activeType);
  const filtered = collection.filter(({ item }) =>
    searchableFields.some((key) => item[key].toLocaleLowerCase().includes(query)));

  const sortBy = sortSelect.value;
  filtered.sort((left, right) => {
    if (sortBy.startsWith("title")) {
      const result = left.item.title.localeCompare(right.item.title, undefined, { sensitivity: "base" });
      return sortBy === "title-desc" ? -result : result;
    }
    if (sortBy === "artist-asc") {
      return left.item.artist.localeCompare(right.item.artist, undefined, { sensitivity: "base" });
    }
    if (sortBy.startsWith("year")) {
      const difference = (Number(left.item.year) || 0) - (Number(right.item.year) || 0);
      return sortBy === "year-desc" ? -difference : difference;
    }
    if (sortBy.startsWith("shelf")) return left.item.shelf.localeCompare(right.item.shelf, undefined, { numeric: true, sensitivity: "base" });
    const difference = (Number(left.item.pages) || 0) - (Number(right.item.pages) || 0);
    return sortBy === "pages-desc" ? -difference : difference;
  });

  list.replaceChildren();
  for (const { item: libraryItem, index } of filtered) {
    const card = document.createElement("li");
    card.className = "book-card";
    const link = document.createElement("a");
    link.className = "book-link";
    link.href = `?item=${index}`;
    link.dataset.itemIndex = String(index);
    const coverFrame = document.createElement("span");
    coverFrame.className = "book-cover-frame";
    coverFrame.append(makeImage(libraryItem.cover, "book-cover", libraryItem.title));
    if (libraryItem.type === "book" && isItemCheckedOut(libraryItem)) {
      const checkoutBanner = document.createElement("img");
      checkoutBanner.className = "checkout-banner";
      checkoutBanner.src = "Assets/checkedout.png";
      checkoutBanner.alt = "Checked out";
      checkoutBanner.loading = "lazy";
      checkoutBanner.addEventListener("error", () => { checkoutBanner.hidden = true; }, { once: true });
      coverFrame.append(checkoutBanner);
    }
    link.append(coverFrame);
    const title = document.createElement("span");
    title.className = "book-title";
    title.textContent = activeType === "vinyl" && libraryItem.artist
      ? `${libraryItem.artist} — ${libraryItem.title}`
      : libraryItem.title;
    link.append(title);
    card.append(link);
    list.append(card);
  }

  const name = activeType === "vinyl" ? "vinyl record" : "book";
  const totalLabel = `${collection.length} ${name}${collection.length === 1 ? "" : "s"}`;
  statusMessage.textContent = filtered.length
    ? `Showing ${filtered.length} of ${totalLabel}.`
    : `No ${activeType === "vinyl" ? "vinyl records" : "books"} match your search.`;
  bookCount.textContent = totalLabel;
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

function makeCheckoutStatus(item) {
  const panel = document.createElement("aside");
  panel.className = "checkout-status-panel";
  panel.setAttribute("aria-label", "Checkout status");
  const banner = document.createElement("img");
  banner.className = "checkout-status-banner";
  banner.src = "Assets/checkedout.png";
  banner.alt = "Checked out";
  panel.append(banner);
  addDetailField(panel, "Checked-out by:", item.checkoutPerson);
  addDetailField(panel, "On:", item.checkoutDate);
  return panel;
}

function renderDetail(index) {
  const item = items[index];
  if (!item) return false;
  const cover = makeImage(item.cover, "detail-cover", item.title);
  const copy = document.createElement("div");
  copy.className = "detail-copy";
  const title = document.createElement("h1");
  title.textContent = item.title;
  copy.append(title);

  if (item.type === "vinyl") {
    addDetailField(copy, "Artist", item.artist);
    addDetailField(copy, "Year", item.year);
    addDetailField(copy, "Label", item.label);
    addDetailField(copy, "Format", item.format);
    addDetailField(copy, "Genre", item.genre);
    addDetailField(copy, "Barcode / UPC", item.isbn);
    addDetailField(copy, "Bookshelf", item.shelf);
    addDetailField(copy, "Notes", item.notes);
    addDetailField(copy, "Tags", item.tags);
    if (item.discogsUrl) {
      const link = document.createElement("a");
      link.href = item.discogsUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "View on Discogs";
      copy.append(link);
    }
  } else {
    addDetailField(copy, "ISBN", item.isbn);
    addDetailField(copy, "Page length", item.pages);
    addDetailField(copy, "Bookshelf", item.shelf);
    addDetailField(copy, "Summary", item.summary);
    addDetailField(copy, "Notes", item.notes);
    addDetailField(copy, "Tags", item.tags);
  }

  const coverColumn = document.createElement("div");
  coverColumn.className = "detail-cover-column";
  coverColumn.append(cover);
  if (isItemCheckedOut(item)) {
    if (item.type === "book") coverColumn.append(makeCheckoutStatus(item));
  } else {
    coverColumn.append(makeBorrowRequestButton(index));
  }
  const detailContent = [coverColumn, copy];
  bookDetail.replaceChildren(...detailContent);
  currentRequestIndex = null;
  listView.hidden = true;
  requestView.hidden = true;
  detailView.hidden = false;
  document.title = `${item.title} · ${SITE_NAME}`;
  window.scrollTo(0, 0);
  return true;
}

function renderRequest(index) {
  const item = items[index];
  if (!item || isItemCheckedOut(item)) return false;
  currentRequestIndex = index;
  requestItemDescription.textContent = `${item.type === "vinyl" ? "Vinyl" : "Book"}: ${item.title} — Identifier: ${item.isbn || "Not available"}`;
  requestNameInput.value = "";
  requestEmailInput.value = "";
  listView.hidden = true;
  detailView.hidden = true;
  requestView.hidden = false;
  document.title = `Request to Borrow · ${SITE_NAME}`;
  window.scrollTo(0, 0);
  requestNameInput.focus();
  return true;
}

function setCollection(type) {
  activeType = type === "vinyl" ? "vinyl" : "book";
  for (const tab of collectionTabs) {
    const selected = tab.dataset.collection === activeType;
    tab.classList.toggle("is-active", selected);
    tab.setAttribute("aria-pressed", String(selected));
  }
  libraryHeading.textContent = activeType === "vinyl" ? "Vinyl records" : "Books";

  const options = activeType === "vinyl" ? vinylSortOptions : bookSortOptions;
  const previousValue = sortSelect.value;
  sortSelect.replaceChildren(...options.map(([value, label]) => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    return option;
  }));
  sortSelect.value = options.some(([value]) => value === previousValue) ? previousValue : options[0][0];
}

function changeCollection(type) {
  setCollection(type);
  if (!detailView.hidden || !requestView.hidden) {
    window.history.replaceState({}, "", window.location.pathname);
    detailView.hidden = true;
    requestView.hidden = true;
    currentRequestIndex = null;
  }
  listView.hidden = false;
  document.title = SITE_NAME;
  renderList();
}

function syncRoute() {
  const requestIndex = requestIndexFromUrl();
  if (requestIndex !== null) {
    setCollection(items[requestIndex].type);
    if (renderRequest(requestIndex)) return;
    if (renderDetail(requestIndex)) return;
  }

  const index = itemIndexFromUrl();
  if (index !== null) {
    setCollection(items[index].type);
    if (renderDetail(index)) return;
  }
  currentRequestIndex = null;
  detailView.hidden = true;
  requestView.hidden = true;
  listView.hidden = false;
  document.title = SITE_NAME;
  renderList();
}

list.addEventListener("click", (event) => {
  const link = event.target.closest("a[data-item-index]");
  if (!link) return;
  event.preventDefault();
  window.history.pushState({ libraryDetail: true }, "", link.href);
  syncRoute();
});
for (const tab of collectionTabs) {
  tab.addEventListener("click", () => changeCollection(tab.dataset.collection));
}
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
requestBackButton.addEventListener("click", () => {
  if (window.history.state?.libraryRequest) {
    window.history.back();
  } else if (currentRequestIndex !== null) {
    window.history.replaceState({ libraryDetail: true }, "", `?item=${currentRequestIndex}`);
    syncRoute();
  }
});
function makeBorrowRequestMailto(item, name, email) {
  const subject = `Request for library borrow: ${item.title}`;
  const body = [
    `Book/Vinyl title: ${item.title}`,
    `Identifier number: ${item.isbn || "Not available"}`,
    `Person requesting to borrow: ${name}`,
    `Contact email: ${email}`,
  ].join("\n");
  return `mailto:philip.andrea.brown@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}
borrowRequestForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const item = items[currentRequestIndex];
  if (!item || isItemCheckedOut(item)) {
    syncRoute();
    return;
  }

  const name = requestNameInput.value.trim();
  const email = requestEmailInput.value.trim();
  window.location.href = makeBorrowRequestMailto(item, name, email);
});
window.addEventListener("popstate", syncRoute);
setCollection("book");

async function loadLibrary() {
  try {
    const response = await fetch(CSV_URL, { cache: "no-store" });
    if (!response.ok) throw new Error(`CSV request returned HTTP ${response.status}.`);
    items = readItems(await response.text());
    syncRoute();
  } catch (error) {
    console.error(error);
    bookCount.textContent = "Library unavailable";
    statusMessage.textContent = `Couldn't load the library. ${error.message} Check that Assets/thebrowns_library.csv exists and has the expected headers.`;
  }
}

function openLibrary() {
  passwordGate.hidden = true;
  librarySite.hidden = false;
  passwordInput.value = "";
  try {
    sessionStorage.setItem("libraryUnlocked", "true");
  } catch {
    // The gate still works for this page view if session storage is unavailable.
  }
  loadLibrary();
}

passwordForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  passwordError.textContent = "";
  try {
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(passwordInput.value));
    const enteredHash = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
    if (enteredHash === PASSWORD_SHA256) {
      openLibrary();
      return;
    }
  } catch {
    passwordError.textContent = "Password check is unavailable in this browser.";
    return;
  }
  passwordInput.value = "";
  passwordError.textContent = "Incorrect password.";
});

let alreadyUnlocked = false;
try {
  alreadyUnlocked = sessionStorage.getItem("libraryUnlocked") === "true";
} catch {
  alreadyUnlocked = false;
}
if (alreadyUnlocked) openLibrary();

const CSV_URL = "Assets/thebrowns_library.csv";
const SITE_NAME = "Ex Libris the Brown Family";
const PASSWORD_SHA256 = "5ad6e73146ad977a7e29f5eb42280781866ee24a4ee3ea2e24a6a5ab51cc1397";

const phoneViewport = window.matchMedia("(max-width: 560px)");
function updatePhoneZoom() {
  document.documentElement.style.zoom = phoneViewport.matches ? "75%" : "";
}

updatePhoneZoom();
phoneViewport.addEventListener("change", updatePhoneZoom);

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
const shelfRegions = [
  { shelf: 1, x: 800, y: 420, width: 553, height: 256 },
  { shelf: 2, x: 800, y: 725, width: 553, height: 253 },
  { shelf: 3, x: 800, y: 1025, width: 553, height: 261 },
  { shelf: 4, x: 800, y: 1330, width: 553, height: 202 },
  { shelf: 5, x: 800, y: 1576, width: 553, height: 200 },
  { shelf: 6, x: 800, y: 1819, width: 553, height: 340 },
  { shelf: 7, x: 1475, y: 420, width: 553, height: 208 },
  { shelf: 8, x: 1475, y: 680, width: 553, height: 214 },
  { shelf: 9, x: 1475, y: 945, width: 553, height: 336 },
  { shelf: 10, x: 1475, y: 1330, width: 553, height: 256 },
  { shelf: 11, x: 1475, y: 1627, width: 553, height: 256 },
  { shelf: 12, x: 1475, y: 1924, width: 553, height: 235 },
  { shelf: 13, x: 2142, y: 420, width: 553, height: 256 },
  { shelf: 14, x: 2142, y: 725, width: 553, height: 253 },
  { shelf: 15, x: 2142, y: 1025, width: 553, height: 261 },
  { shelf: 16, x: 2142, y: 1330, width: 553, height: 310 },
  { shelf: 17, x: 2142, y: 1684, width: 553, height: 193 },
  { shelf: 18, x: 2142, y: 1924, width: 553, height: 235 },
  { shelf: 19, x: 2814, y: 420, width: 553, height: 307 },
  { shelf: 20, x: 2814, y: 776, width: 553, height: 202 },
  { shelf: 21, x: 2814, y: 1022, width: 553, height: 261 },
  { shelf: 22, x: 2814, y: 1330, width: 553, height: 256 },
  { shelf: 23, x: 2814, y: 1633, width: 553, height: 256 },
  { shelf: 24, x: 2814, y: 1927, width: 553, height: 235 },
];
const genreRegions = [
  { genre: "Christmas", x: 1141, y: 370, width: 546, height: 187 },
  { genre: "Other Seasonal", x: 1735, y: 473, width: 546, height: 187 },
  { genre: "Other", x: 1141, y: 578, width: 546, height: 187 },
  { genre: "Vintage Vocals", x: 1735, y: 677, width: 546, height: 187 },
  { genre: "Christian Contemporary", x: 1141, y: 780, width: 546, height: 187 },
  { genre: "Film", x: 2376, y: 370, width: 546, height: 187 },
  { genre: "Dance", x: 2970, y: 473, width: 546, height: 187 },
  { genre: "Jazz", x: 2376, y: 578, width: 546, height: 187 },
  { genre: "Classical", x: 2970, y: 677, width: 546, height: 187 },
];

const listView = document.querySelector("#library-view");
const detailView = document.querySelector("#detail-view");
const list = document.querySelector("#book-list");
const searchInput = document.querySelector("#search-input");
const sortSelect = document.querySelector("#sort-select");
const statusMessage = document.querySelector("#status-message");
const bookCount = document.querySelector("#book-count");
const libraryHeading = document.querySelector("#library-heading");
const playlistModeButton = document.querySelector("#playlist-mode-button");
const playlistPanel = document.querySelector("#playlist-panel");
const playlistItemsList = document.querySelector("#playlist-items");
const playlistEmailButton = document.querySelector("#playlist-email-button");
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

function updatePasswordGateBackground() {
  const now = new Date();
  const hour = now.getHours();
  const isDaytime = hour >= 6 && hour < 17;
  passwordGate.style.setProperty(
    "--password-gate-image",
    `url("Assets/library_${isDaytime ? "day" : "night"}.png")`,
  );

  const nextChange = new Date(now);
  if (hour < 6 || hour >= 17) {
    if (hour >= 17) nextChange.setDate(nextChange.getDate() + 1);
    nextChange.setHours(6, 0, 0, 0);
  } else {
    nextChange.setHours(17, 0, 0, 0);
  }
  window.setTimeout(updatePasswordGateBackground, nextChange.getTime() - now.getTime());
}

updatePasswordGateBackground();
const passwordInput = document.querySelector("#password-input");
const passwordError = document.querySelector("#password-error");
const librarySite = document.querySelector("#library-site");
const visualToggleButton = document.querySelector("#visual-toggle-button");
const visualBackButton = document.querySelector("#visual-back-button");
const visualLibraryView = document.querySelector("#visual-library-view");
const visualLibraryStage = document.querySelector(".visual-library-stage");
const visualImageFrame = document.querySelector("#visual-image-frame");
const visualLibraryImage = document.querySelector("#visual-library-image");
const visualVinylHotspot = document.querySelector("#visual-vinyl-hotspot");
const visualBooksHotspot = document.querySelector("#visual-books-hotspot");

function trackVisualHotspotPointer(button) {
  button.addEventListener("pointermove", (event) => {
    const bounds = button.getBoundingClientRect();
    button.style.setProperty("--glow-x", `${event.clientX - bounds.left}px`);
    button.style.setProperty("--glow-y", `${event.clientY - bounds.top}px`);
  });
}

trackVisualHotspotPointer(visualVinylHotspot);
trackVisualHotspotPointer(visualBooksHotspot);
const shelfHotspots = shelfRegions.map((region) => {
  const button = document.createElement("button");
  button.className = "visual-map-hotspot";
  button.type = "button";
  trackVisualHotspotPointer(button);
  button.setAttribute("aria-label", `Browse books on shelf ${region.shelf}`);
  button.title = `Shelf ${region.shelf}`;
  button.hidden = true;
  button.addEventListener("click", () => openShelfCatalog(region.shelf));
  visualImageFrame.append(button);
  return { button, region };
});
const genreHotspots = genreRegions.map((region) => {
  const button = document.createElement("button");
  button.className = "visual-map-hotspot";
  button.type = "button";
  trackVisualHotspotPointer(button);
  button.setAttribute("aria-label", `Browse ${region.genre} vinyls`);
  button.title = region.genre;
  button.hidden = true;
  button.addEventListener("click", () => openGenreCatalog(region.genre));
  visualImageFrame.append(button);
  return { button, region };
});
let items = [];
let activeType = "book";
let activeShelf = null;
let activeGenre = null;
let isShelfCatalogMode = false;
let isGenreCatalogMode = false;
let currentRequestIndex = null;
let isVisualMode = false;
let visualSubview = null;
let isPlaylistMode = false;
let playlistSelection = [];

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

function normalizeIdentifier(value) {
  const compact = value.replace(/\s/g, "").toUpperCase();
  const match = compact.match(/^(\d+(?:\.\d+)?)[E]([+-]?\d+)$/);
  if (!match) return compact.replace(/-/g, "");

  const exponent = Number(match[2]);
  if (!Number.isSafeInteger(exponent) || Math.abs(exponent) > 20) return compact;
  const [integerPart, fractionPart = ""] = match[1].split(".");
  const digits = integerPart + fractionPart;
  const decimalPosition = integerPart.length + exponent;
  if (decimalPosition <= 0) return /^0+$/.test(digits) ? "0" : compact;
  if (/[1-9]/.test(digits.slice(decimalPosition))) return compact;
  const wholeNumber = (digits.slice(0, decimalPosition) + "0".repeat(Math.max(0, decimalPosition - digits.length)))
    .replace(/^0+(?=\d)/, "");
  return wholeNumber || "0";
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
      isbn: normalizeIdentifier(value(row, "ISBN")),
      quantity: value(row, "Quantity") || "1",
      cover: type === "vinyl" ? value(row, "Vinyl cover image") || value(row, "Book cover image") : value(row, "Book cover image"),
      pages: value(row, "page length"),
      shelf: value(row, "Bookshelf"),
      summary: value(row, "Summary"),
      notes: value(row, "Notes"),
      tags: value(row, "Tags"),
      artist: value(row, "Artist"),
      year: value(row, "Year"),
      label: value(row, "Label"),
      catalogNumber: value(row, "Catalog#"),
      format: value(row, "Format"),
      genre: value(row, "Genre"),
      discogsUrl: value(row, "Discogs URL"),
      sideA: value(row, "side_A"),
      sideB: value(row, "side_B"),
      sideC: value(row, "side_C") || value(row, "side_2A"),
      sideD: value(row, "side_D") || value(row, "side_2B"),
      sideE: value(row, "side_E") || value(row, "side_3A"),
      sideF: value(row, "side_F") || value(row, "side_3B"),
      sideG: value(row, "side_G"),
      sideH: value(row, "side_H"),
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

function normalizeGenre(value) {
  const genre = value.trim().toLocaleLowerCase().replace(/[^a-z0-9]/g, "");
  return genre === "othersesonal" ? "otherseasonal" : genre;
}

function updatePlaylistPanel() {
  playlistItemsList.replaceChildren();
  const selectedItems = playlistSelection
    .map((itemIndex) => ({ item: items[itemIndex], itemIndex }))
    .filter(({ item }) => item);

  if (!selectedItems.length) {
    const emptyMessage = document.createElement("li");
    emptyMessage.className = "playlist-empty-message";
    emptyMessage.textContent = "Choose records to add them to your playlist.";
    playlistItemsList.append(emptyMessage);
  }

  for (const [position, { item, itemIndex }] of selectedItems.entries()) {
    const row = document.createElement("li");
    row.className = "playlist-item";
    const title = document.createElement("span");
    title.className = "playlist-item-title";
    title.textContent = item.title;

    const actions = document.createElement("div");
    actions.className = "playlist-item-actions";
    for (const [label, symbol, offset] of [["Move up", "↑", -1], ["Move down", "↓", 1]]) {
      const button = document.createElement("button");
      button.className = "playlist-move-button";
      button.type = "button";
      button.textContent = symbol;
      button.setAttribute("aria-label", `${label}: ${item.title}`);
      button.disabled = position + offset < 0 || position + offset >= selectedItems.length;
      button.addEventListener("click", () => {
        const newPosition = position + offset;
        [playlistSelection[position], playlistSelection[newPosition]] = [
          playlistSelection[newPosition],
          playlistSelection[position],
        ];
        updatePlaylistPanel();
      });
      actions.append(button);
    }
    row.append(title, actions);
    playlistItemsList.append(row);
  }

  playlistEmailButton.disabled = selectedItems.length === 0;
}

function updatePlaylistModeUI() {
  if (activeType !== "vinyl" || isShelfCatalogMode) isPlaylistMode = false;
  const canRequestPlaylist = activeType === "vinyl" && !isShelfCatalogMode;
  playlistModeButton.hidden = !canRequestPlaylist;
  playlistModeButton.textContent = isPlaylistMode ? "Back" : "Make Playlist Requests";
  playlistModeButton.setAttribute("aria-pressed", String(isPlaylistMode));
  listView.classList.toggle("is-playlist-mode", isPlaylistMode);
  playlistPanel.hidden = !isPlaylistMode;
  if (isPlaylistMode) updatePlaylistPanel();
}

function makePlaylistRequestMailto() {
  const titles = playlistSelection.map((itemIndex) => items[itemIndex]?.title).filter(Boolean);
  const subject = "Playlist Request for my Visit!";
  const body = titles.join("\n");
  return `mailto:philip.andrea.brown@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}

function renderList() {
  list.classList.toggle("vinyl-list", activeType === "vinyl");
  const query = searchInput.value.trim().toLocaleLowerCase();
  const searchableFields = activeType === "vinyl"
    ? ["title", "isbn", "artist", "year", "label", "catalogNumber", "format", "genre", "shelf", "notes", "tags"]
    : ["title", "isbn", "shelf", "summary", "notes", "tags"];
  const collection = items.map((item, index) => ({ item, index })).filter(({ item }) => item.type === activeType);
  const shelfCollection = activeShelf === null
    ? collection
    : collection.filter(({ item }) => item.shelf.trim() === String(activeShelf));
  const genreCollection = activeGenre === null
    ? shelfCollection
    : shelfCollection.filter(({ item }) => normalizeGenre(item.genre) === normalizeGenre(activeGenre));
  const filtered = genreCollection.filter(({ item }) =>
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
    if (activeType === "vinyl" && isPlaylistMode) {
      const selectionLabel = document.createElement("label");
      selectionLabel.className = "playlist-checkbox";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = playlistSelection.includes(index);
      checkbox.setAttribute("aria-label", `Add ${libraryItem.title} to playlist`);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked && !playlistSelection.includes(index)) playlistSelection.push(index);
        else if (!checkbox.checked) playlistSelection = playlistSelection.filter((selected) => selected !== index);
        updatePlaylistPanel();
      });
      selectionLabel.append(checkbox);
      card.append(selectionLabel);
    }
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
      link.append(checkoutBanner);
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
  const filterLabel = activeShelf !== null
    ? ` on shelf ${activeShelf}`
    : activeGenre !== null
      ? ` in ${activeGenre}`
      : "";
  const totalLabel = `${genreCollection.length} ${name}${genreCollection.length === 1 ? "" : "s"}${filterLabel}`;
  statusMessage.textContent = filtered.length
    ? `Showing ${filtered.length} of ${totalLabel}.`
    : activeShelf !== null
      ? `No books on shelf ${activeShelf} match your search.`
      : activeGenre !== null
        ? `No ${activeGenre} vinyl records match your search.`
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

function makeVinylTrackTable(item) {
  const disks = [
    { number: 1, labels: ["Side A", "Side B"], tracks: [item.sideA, item.sideB] },
    { number: 2, labels: ["Side C", "Side D"], tracks: [item.sideC, item.sideD] },
    { number: 3, labels: ["Side E", "Side F"], tracks: [item.sideE, item.sideF] },
    { number: 4, labels: ["Side G", "Side H"], tracks: [item.sideG, item.sideH] },
  ].map((disk) => ({
    ...disk,
    sides: disk.tracks.map((tracks) =>
      tracks.split("-").map((track) => track.trim()).filter(Boolean)),
  }));
  const displayedDisks = disks.filter(({ sides }) => sides.some((tracks) => tracks.length));
  if (!displayedDisks.length) return null;

  const wrapper = document.createElement("div");
  wrapper.className = "vinyl-track-table-wrap";
  const heading = document.createElement("h2");
  heading.className = "vinyl-track-title";
  heading.textContent = "Track List";
  const table = document.createElement("table");
  table.className = "vinyl-track-table";
  table.setAttribute("aria-label", `Track listing for ${item.title}`);
  for (const disk of displayedDisks) {
    const diskBody = document.createElement("tbody");
    const diskHeaderRow = document.createElement("tr");
    const diskHeader = document.createElement("th");
    diskHeader.className = "vinyl-disk-heading";
    diskHeader.colSpan = 2;
    diskHeader.scope = "rowgroup";
    diskHeader.textContent = `Disk ${disk.number}`;
    diskHeaderRow.append(diskHeader);
    diskBody.append(diskHeaderRow);

    const sideHeaderRow = document.createElement("tr");
    for (const side of disk.labels) {
      const sideHeader = document.createElement("th");
      sideHeader.className = "vinyl-side-heading";
      sideHeader.scope = "col";
      sideHeader.textContent = side;
      sideHeaderRow.append(sideHeader);
    }
    diskBody.append(sideHeaderRow);

    const trackRow = document.createElement("tr");
    for (const tracks of disk.sides) {
      const cell = document.createElement("td");
      if (tracks.length) {
        const trackList = document.createElement("ul");
        trackList.className = "vinyl-track-list";
        for (const track of tracks) {
          const trackItem = document.createElement("li");
          trackItem.textContent = track;
          trackList.append(trackItem);
        }
        cell.append(trackList);
      }
      trackRow.append(cell);
    }
    diskBody.append(trackRow);
    table.append(diskBody);
  }
  wrapper.append(heading, table);
  return wrapper;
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
    addDetailField(copy, "Catalog number", item.catalogNumber);
    addDetailField(copy, "Format", item.format);
    addDetailField(copy, "Genre", item.genre);
    addDetailField(copy, "Barcode / UPC", item.isbn);
    addDetailField(copy, "Bookshelf", item.shelf);
    addDetailField(copy, "Notes", item.notes);
    addDetailField(copy, "Tags", item.tags);
    const trackTable = makeVinylTrackTable(item);
    if (trackTable) copy.append(trackTable);
    if (item.discogsUrl) {
      const link = document.createElement("a");
      link.href = item.discogsUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "View on Discogs";
      copy.append(link);
    }
    if (Number(item.quantity) >= 2) addDetailField(copy, "Quantity", item.quantity);
  } else {
    addDetailField(copy, "ISBN", item.isbn);
    addDetailField(copy, "Page length", item.pages);
    addDetailField(copy, "Bookshelf", item.shelf);
    addDetailField(copy, "Summary", item.summary);
    addDetailField(copy, "Notes", item.notes);
    addDetailField(copy, "Tags", item.tags);
    if (Number(item.quantity) >= 2) addDetailField(copy, "Quantity", item.quantity);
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
  libraryHeading.textContent = activeType === "vinyl" ? "Vinyl Records" : "Books";

  const options = activeType === "vinyl"
    ? vinylSortOptions
    : isShelfCatalogMode
      ? bookSortOptions.filter(([value]) => value !== "shelf-asc")
      : bookSortOptions;
  const previousValue = sortSelect.value;
  sortSelect.replaceChildren(...options.map(([value, label]) => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    return option;
  }));
  sortSelect.value = options.some(([value]) => value === previousValue) ? previousValue : options[0][0];
  updatePlaylistModeUI();
}

function changeCollection(type) {
  if (isShelfCatalogMode || isGenreCatalogMode) {
    isShelfCatalogMode = false;
    isGenreCatalogMode = false;
    activeShelf = null;
    activeGenre = null;
    visualToggleButton.textContent = "Browse the Library Visually";
    visualBackButton.textContent = "Back";
    visualBackButton.hidden = true;
    window.history.replaceState({}, "", window.location.pathname);
  }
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

function fitVisualImage() {
  if (!isVisualMode || !visualLibraryImage.naturalWidth || !visualLibraryImage.naturalHeight) return;
  const availableWidth = visualLibraryStage.clientWidth;
  const availableHeight = visualLibraryStage.clientHeight;
  if (!availableWidth || !availableHeight) return;

  const scale = Math.min(
    availableWidth / visualLibraryImage.naturalWidth,
    availableHeight / visualLibraryImage.naturalHeight,
  );
  visualImageFrame.style.width = `${visualLibraryImage.naturalWidth * scale}px`;
  visualImageFrame.style.height = `${visualLibraryImage.naturalHeight * scale}px`;
  const regions = [
    [visualVinylHotspot, { x: 55, y: 1705, width: 583, height: 550 }],
    [visualBooksHotspot, { x: 679, y: 53, width: 2820, height: 2200 }],
    ...shelfHotspots.map(({ button, region }) => [button, region]),
    ...genreHotspots.map(({ button, region }) => [button, region]),
  ];
  for (const [hotspot, region] of regions) {
    hotspot.style.left = `${(region.x / visualLibraryImage.naturalWidth) * 100}%`;
    hotspot.style.top = `${(region.y / visualLibraryImage.naturalHeight) * 100}%`;
    hotspot.style.width = `${(region.width / visualLibraryImage.naturalWidth) * 100}%`;
    hotspot.style.height = `${(region.height / visualLibraryImage.naturalHeight) * 100}%`;
  }
}

function setShelfHotspotsVisible(visible) {
  for (const { button } of shelfHotspots) button.hidden = !visible;
}

function setGenreHotspotsVisible(visible) {
  for (const { button } of genreHotspots) button.hidden = !visible;
}

function showBaseVisual() {
  visualSubview = null;
  visualLibraryImage.src = "Assets/visuallib.png";
  visualLibraryImage.alt = "Visual map of the library";
  visualVinylHotspot.hidden = false;
  visualBooksHotspot.hidden = false;
  setShelfHotspotsVisible(false);
  setGenreHotspotsVisible(false);
  visualBackButton.textContent = "Back";
  visualBackButton.hidden = true;
  requestAnimationFrame(fitVisualImage);
}

function showVinylVisual() {
  if (!isVisualMode || visualSubview === "vinyls") return;
  visualSubview = "vinyls";
  visualLibraryImage.src = "Assets/visuallib_vinyls.png";
  visualLibraryImage.alt = "Visual map of the vinyl collection";
  visualVinylHotspot.hidden = true;
  visualBooksHotspot.hidden = true;
  setShelfHotspotsVisible(false);
  setGenreHotspotsVisible(true);
  visualBackButton.textContent = "Back";
  visualBackButton.hidden = false;
  requestAnimationFrame(fitVisualImage);
}

function showBooksVisual() {
  if (!isVisualMode || visualSubview === "books") return;
  visualSubview = "books";
  visualLibraryImage.src = "Assets/visuallib_books.png";
  visualLibraryImage.alt = "Visual map of the book collection";
  visualVinylHotspot.hidden = false;
  visualBooksHotspot.hidden = true;
  setShelfHotspotsVisible(true);
  setGenreHotspotsVisible(false);
  visualBackButton.textContent = "Back";
  visualBackButton.hidden = false;
  requestAnimationFrame(fitVisualImage);
}

function openShelfCatalog(shelfNumber) {
  if (!isVisualMode || visualSubview !== "books") return;
  isVisualMode = false;
  isShelfCatalogMode = true;
  isGenreCatalogMode = false;
  activeShelf = String(shelfNumber);
  activeGenre = null;
  librarySite.classList.remove("is-visual-mode");
  visualToggleButton.textContent = "Return to FULL Catalog View";
  visualBackButton.textContent = "Back to Visual Library";
  visualBackButton.hidden = false;
  visualLibraryView.hidden = true;
  visualVinylHotspot.hidden = true;
  visualBooksHotspot.hidden = true;
  setShelfHotspotsVisible(false);
  setGenreHotspotsVisible(false);
  listView.hidden = false;
  detailView.hidden = true;
  requestView.hidden = true;
  currentRequestIndex = null;
  window.history.replaceState({}, "", window.location.pathname);
  setCollection("book");
  libraryHeading.textContent = `Books on Shelf ${activeShelf}`;
  document.title = `Shelf ${activeShelf} · ${SITE_NAME}`;
  renderList();
}

function openGenreCatalog(genre) {
  if (!isVisualMode || visualSubview !== "vinyls") return;
  isVisualMode = false;
  isShelfCatalogMode = false;
  isGenreCatalogMode = true;
  activeShelf = null;
  activeGenre = genre;
  librarySite.classList.remove("is-visual-mode");
  visualToggleButton.textContent = "Return to FULL Catalog View";
  visualBackButton.textContent = "Back to Visual Library";
  visualBackButton.hidden = false;
  visualLibraryView.hidden = true;
  visualVinylHotspot.hidden = true;
  visualBooksHotspot.hidden = true;
  setShelfHotspotsVisible(false);
  setGenreHotspotsVisible(false);
  listView.hidden = false;
  detailView.hidden = true;
  requestView.hidden = true;
  currentRequestIndex = null;
  window.history.replaceState({}, "", window.location.pathname);
  setCollection("vinyl");
  libraryHeading.textContent = `Vinyls — ${genre}`;
  document.title = `${genre} Vinyls · ${SITE_NAME}`;
  renderList();
}

function returnToVisualLibrary() {
  if (!isShelfCatalogMode && !isGenreCatalogMode) return;
  const returnSubview = isGenreCatalogMode ? "vinyls" : "books";
  isShelfCatalogMode = false;
  isGenreCatalogMode = false;
  activeShelf = null;
  activeGenre = null;
  isVisualMode = true;
  visualSubview = null;
  librarySite.classList.add("is-visual-mode");
  visualToggleButton.textContent = "Return to Catalog View";
  visualBackButton.textContent = "Back";
  visualBackButton.hidden = false;
  listView.hidden = true;
  detailView.hidden = true;
  requestView.hidden = true;
  visualLibraryView.hidden = false;
  window.history.replaceState({}, "", window.location.pathname);
  document.title = `Visual Library · ${SITE_NAME}`;
  if (returnSubview === "vinyls") showVinylVisual();
  else showBooksVisual();
}

function returnToFullCatalogView() {
  if (!isShelfCatalogMode && !isGenreCatalogMode) return;
  const returnCollection = isGenreCatalogMode ? "vinyl" : "book";
  isShelfCatalogMode = false;
  isGenreCatalogMode = false;
  activeShelf = null;
  activeGenre = null;
  isVisualMode = false;
  visualSubview = null;
  librarySite.classList.remove("is-visual-mode");
  visualToggleButton.textContent = "Browse the Library Visually";
  visualBackButton.textContent = "Back";
  visualBackButton.hidden = true;
  visualLibraryView.hidden = true;
  searchInput.value = "";
  visualVinylHotspot.hidden = false;
  visualBooksHotspot.hidden = false;
  setShelfHotspotsVisible(false);
  setGenreHotspotsVisible(false);
  listView.hidden = false;
  detailView.hidden = true;
  requestView.hidden = true;
  currentRequestIndex = null;
  window.history.replaceState({}, "", window.location.pathname);
  setCollection(returnCollection);
  document.title = SITE_NAME;
  renderList();
}

function enterVisualMode() {
  isShelfCatalogMode = false;
  isGenreCatalogMode = false;
  activeShelf = null;
  activeGenre = null;
  isVisualMode = true;
  librarySite.classList.add("is-visual-mode");
  visualToggleButton.textContent = "Return to Catalog View";
  listView.hidden = true;
  detailView.hidden = true;
  requestView.hidden = true;
  visualLibraryView.hidden = false;
  document.title = `Visual Library · ${SITE_NAME}`;
  showBaseVisual();
}

function returnToCatalogView() {
  isVisualMode = false;
  isShelfCatalogMode = false;
  isGenreCatalogMode = false;
  activeShelf = null;
  activeGenre = null;
  visualSubview = null;
  librarySite.classList.remove("is-visual-mode");
  visualToggleButton.textContent = "Browse the Library Visually";
  visualLibraryView.hidden = true;
  visualBackButton.textContent = "Back";
  visualBackButton.hidden = true;
  visualVinylHotspot.hidden = false;
  visualBooksHotspot.hidden = false;
  setShelfHotspotsVisible(false);
  setGenreHotspotsVisible(false);
  setCollection(activeType);
  syncRoute();
}

visualToggleButton.addEventListener("click", () => {
  if (isVisualMode) returnToCatalogView();
  else if (isShelfCatalogMode || isGenreCatalogMode) returnToFullCatalogView();
  else enterVisualMode();
});
playlistModeButton.addEventListener("click", () => {
  isPlaylistMode = !isPlaylistMode;
  updatePlaylistModeUI();
  renderList();
});
playlistEmailButton.addEventListener("click", () => {
  if (!playlistSelection.length) return;
  window.location.href = makePlaylistRequestMailto();
});
visualBackButton.addEventListener("click", () => {
  if (isShelfCatalogMode || isGenreCatalogMode) returnToVisualLibrary();
  else showBaseVisual();
});
visualVinylHotspot.addEventListener("click", showVinylVisual);
visualBooksHotspot.addEventListener("click", showBooksVisual);
visualLibraryImage.addEventListener("load", fitVisualImage);
window.addEventListener("resize", fitVisualImage);
const visualStageObserver = new ResizeObserver(fitVisualImage);
visualStageObserver.observe(visualLibraryStage);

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

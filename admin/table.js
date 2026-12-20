// Filters and sorting on every column of the main table, in the browser.
// loadRows (admin.js) fetches the tab's whole list, up to the route's largest
// page; this file narrows and orders it, and the "main" pager (pagination.js)
// pages what is left. Mixed into admin().
//
// A column's filter is a select (✓ / ✗) for a flag column, otherwise text:
// a piece of the cell as shown, or a comparison such as `>30`, `<=2.5`, `=7`,
// and for dates `>2026-12-01` or `<1/12/2026 10:00`. A column's `filter` in
// resources.js is its default, which is how deactivated rows start hidden.

// Columns whose filter is a select rather than text.
const FLAG_FORMATS = ["bool", "present"];

// Columns sorted by the text shown, which reads the lookups, not the raw id.
const SHOWN_FORMATS = ["utente", "apiario", "arnia", "coordinate"];

const COLLATOR = new Intl.Collator("it", { numeric: true, sensitivity: "base" });

function tableMixin() {
  return {
    // The tab's whole list as loaded, and what its filters and sort leave.
    allRows: [],
    visible: [],
    // Column name → filter text ("" = none), and the sort: dir 1 up, -1 down.
    columnFilters: {},
    sort: { col: "", dir: 1 },

    // The rows of the page shown.
    get pageRows() {
      return this.paged("main", this.visible); // pagination.js
    },

    get columnFiltered() {
      return (this.resource.columns || []).some((c) => (this.columnFilters[c.name] ?? "") !== "");
    },

    // The filters and sort a tab starts with: the columns' defaults, unless
    // the URL names them (url.js writes `c.<column>` and `ordina`).
    initTable(query) {
      this.columnFilters = {};
      for (const c of this.resource.columns || []) {
        const key = `c.${c.name}`;
        this.columnFilters[c.name] = query.has(key) ? query.get(key) : (c.filter ?? "");
      }
      const by = query.get("ordina") || "";
      const col = by.replace(/^-/, "");
      const known = (this.resource.columns || []).some((c) => c.name === col);
      this.sort = known ? { col, dir: by.startsWith("-") ? -1 : 1 } : { col: "", dir: 1 };
    },

    isFlag(c) {
      return FLAG_FORMATS.includes(c.fmt);
    },

    filterHint(c) {
      if (c.fmt === "date") return "Testo, oppure >2026-12-01, <1/12/2026 10:00";
      return "Testo contenuto, oppure >30, <=2.5, =7";
    },

    // A header click: up, then down, then the API's own order.
    sortBy(c) {
      if (this.sort.col !== c.name) this.sort = { col: c.name, dir: 1 };
      else if (this.sort.dir === 1) this.sort = { col: c.name, dir: -1 };
      else this.sort = { col: "", dir: 1 };
      this.tableChanged(false);
    },

    sortMark(c) {
      if (this.sort.col !== c.name) return "";
      return this.sort.dir === 1 ? " ▲" : " ▼";
    },

    sortAria(c) {
      if (this.sort.col !== c.name) return "none";
      return this.sort.dir === 1 ? "ascending" : "descending";
    },

    // No column filter at all, defaults included: every loaded row.
    clearColumnFilters() {
      for (const name of Object.keys(this.columnFilters)) this.columnFilters[name] = "";
      this.tableChanged(false);
    },

    // A filter or the sort changed: back to page 1, and a new URL. Typing
    // corrects the current history entry rather than adding one per key.
    tableChanged(typing) {
      this.resetPage("main"); // pagination.js
      this.writeUrl(typing); // url.js
      this.applyTable();
    },

    // Recomputes `visible`: once per change, not on every render.
    applyTable() {
      const cols = this.resource.columns || [];
      const tests = cols
        .filter((c) => (this.columnFilters[c.name] ?? "") !== "")
        .map((c) => this.matcher(c, this.columnFilters[c.name]));
      let list = tests.length ? this.allRows.filter((row) => tests.every((t) => t(row))) : [...this.allRows];
      const col = cols.find((c) => c.name === this.sort.col);
      if (col) {
        const dir = this.sort.dir;
        list = list
          .map((row) => [this.sortKey(row, col), row])
          .sort(([a], [b]) => compareKeys(a, b, dir))
          .map(([, row]) => row);
      }
      this.visible = list;
    },

    // A test for one column's filter text.
    matcher(c, text) {
      if (this.isFlag(c)) {
        const want = text === "1";
        return (row) => flagOf(row[c.name], c) === want;
      }
      const m = text.trim().match(/^(<=|>=|<|>|=)\s*(.+)$/);
      if (m) {
        const [, op, rhs] = m;
        const target = c.fmt === "date" ? parseDate(rhs) : toNumber(rhs.replace(",", "."));
        if (target != null) {
          return (row) => {
            const v = c.fmt === "date" ? Date.parse(row[c.name]) : toNumber(row[c.name]);
            return v != null && !Number.isNaN(v) && compare(v, op, target);
          };
        }
      }
      const needle = text.trim().toLowerCase();
      return (row) => String(this.cell(row, c)).toLowerCase().includes(needle);
    },

    sortKey(row, c) {
      const v = row[c.name];
      if (this.isFlag(c)) return flagOf(v, c) ? 1 : 0;
      if (v == null || v === "") return null;
      if (c.fmt === "date") return Date.parse(v);
      if (SHOWN_FORMATS.includes(c.fmt)) return String(this.cell(row, c));
      return toNumber(v) ?? String(v);
    },
  };
}

function flagOf(v, c) {
  return c.fmt === "present" ? v != null : !!v;
}

// A number, or null: the API sends decimals such as weights as strings too.
function toNumber(v) {
  if (typeof v === "number") return v;
  if (typeof v === "string" && /^\s*-?\d+(\.\d+)?\s*$/.test(v)) return Number(v);
  return null;
}

// "2026-12-01", "2026-12-01T10:00" or the Italian "1/12/2026 10:00".
function parseDate(text) {
  const it = text.trim().match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:[ ,]+(\d{1,2}):(\d{2}))?$/);
  if (it) {
    const [, d, mo, y, h = "0", mi = "0"] = it;
    return new Date(+y, +mo - 1, +d, +h, +mi).getTime();
  }
  const t = Date.parse(text.trim());
  return Number.isNaN(t) ? null : t;
}

function compare(v, op, target) {
  switch (op) {
    case "<":
      return v < target;
    case "<=":
      return v <= target;
    case ">":
      return v > target;
    case ">=":
      return v >= target;
    default:
      return v === target;
  }
}

// Empty values last whichever the direction; numbers as numbers, text in
// Italian order with the digits in it compared as numbers.
function compareKeys(a, b, dir) {
  if (a == null || Number.isNaN(a)) return b == null || Number.isNaN(b) ? 0 : 1;
  if (b == null || Number.isNaN(b)) return -1;
  const order = typeof a === "number" && typeof b === "number" ? a - b : COLLATOR.compare(String(a), String(b));
  return order * dir;
}

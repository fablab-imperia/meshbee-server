# `admin/` — admin page

*[Versione italiana](README.it.md)*

A small **static page for administrators**, served by the API at `/admin/`
([#41](https://github.com/fablab-imperia/meshbee-server/issues/41)). It covers:

- an overview: counts, and the active nodes silent for 24 hours;
- users, apiaries, hives and nodes: list, create, edit and deactivate;
- every table filtered and sorted on any column, deactivated rows hidden to start;
- assigning a node's owner and moving a hive to another apiary of its owner;
- resetting a password;
- readings, as a table or as charts, and activities;
- who an apiary is shared with, and pending invitations to emails with no account yet;
- a hive's photo: see it, upload or replace it, remove it
  ([#3](https://github.com/fablab-imperia/meshbee-server/issues/3));
- readings by hand: insert one, correct one, delete one at a time or a selection
  ([#42](https://github.com/fablab-imperia/meshbee-server/issues/42),
  [#21](https://github.com/fablab-imperia/meshbee-server/issues/21)).

Swagger UI at `/docs` remains the full fallback.

It is **a client of the API, not a second one**:

- It logs in through `/api/auth/login`, refuses a non-admin account after
  `/api/auth/me`, and from then on calls the same routes as any other client with the
  bearer token.
- It adds no route, no session and no logic. Soft deletes, password hashing, node
  transfers and validation all happen in the services, and on a 4xx the page shows the
  API's own `detail`.
- It reads the value lists (`ruolo`, the apiary roles, `tipo_attivita`) from
  `/openapi.json`, so they stay declared once, in `meshbee_core/limits.py`.

## Contents

| File | What it is |
|---|---|
| `index.html` | The markup, with [Alpine.js](https://alpinejs.dev) bindings. |
| `resources.js` | `RESOURCES`: for each tab, its route, columns, form fields and row actions. A new admin operation is usually one entry here. |
| `admin.js` | The core of the one Alpine component: login, requests, the table and the generic form that `RESOURCES` drives. `admin()` merges the feature files below into it. |
| `overview.js`, `charts.js`, `shares.js`, `photos.js`, `pagination.js`, `url.js`, `table.js` | One feature each, with its own state: the Panoramica tab, the readings charts, an apiary's sharing panel, a hive's photo panel, the pager under each table, the view kept in the URL, and the main table's column filters and sort. A new feature with state of its own gets a file like these, not more branches in `admin.js`. |
| `admin.css` | The little that [Pico CSS](https://picocss.com) does not cover. |
| `vendor/` | Alpine.js and Pico CSS, **vendored** with the version in the file name. See [Gotchas](#gotchas) for upgrading. |

## How it is served

The page has no server of its own. `api/main.py` mounts this directory at `/admin` with
`StaticFiles` (`ADMIN_DIR`), so the page shares the API's origin. That is why it calls
`/api/...` and `/openapi.json` as plain paths and needs no CORS setup or API URL.

- In development, `docker-compose.yml` bind-mounts `./admin` into the `api` container,
  so an edit shows on the next request. No restart, and `--reload` isn't involved.
- `api/Dockerfile` copies `admin/` into the image, next to `api/`.
- Without a Caddy proxy, the page is at <http://localhost:8000/admin/>. With
  [`just certs`](../README.md#local-https), it is also at <https://localhost:8443/admin/>.

This directory also holds **`reset-password.html`** and **`reset-password.js`**, the
public page a password-reset email links to (#54). The API serves it at
`/reset-password` (`no-store`, `no-referrer`), and it borrows this page's stylesheet.
It is plain script without Alpine. With a `#token=…` fragment it asks for the new
password twice; without one it asks for an email and requests a link. The admin login
links to it. See [`api/`](../api/README.md#password-reset).

**`invite.html`** and **`invite.js`** are the same kind of page for an invitation email
(#55), served at `/invite`: name, surname and a password, then the account exists. The
sharing panel marks pending invitations and can send one again ("Reinvia"). See
[`api/`](../api/README.md#invitations).

**`home.html`** is the page at `/` (#77): the server's name, version and description,
and whether its database answers. The API fills it in (`string.Template`, values
HTML-escaped) and serves it `no-store`, so it has no script. It is not in `openapi.json`.

## Features

- **A hive picked on the readings or activities tab** switches the list to the
  hive-scoped `/api/user/arnie/{id_arnia}/…` route. That is the route with the date
  filters, and admins pass its checks.
- **Deleting a hive's readings over a period:**
  1. Filter by hive and dates.
  2. Tick the header checkbox.
  3. Press **Seleziona tutte**.
  4. Delete the selection.

  The header checkbox covers only the page shown. Seleziona tutte takes every row the
  filters and column filters leave, up to 10000, which is the most a bulk delete takes.
- **The main table filters, sorts and pages in the browser** (`table.js`).
  - A tab loads its whole list in one request: the route's largest page, 1000 rows,
    or 10000 readings. The filters above the table (hive, dates, type) still go to the
    API, which is how to reach readings past the newest 10000.
  - When [`X-Total-Count`](../api/README.md#paging) says the route holds more than
    that, a note under the table says so: the column filters and the sort then cover
    only the rows loaded.
  - A header click sorts up, then down, then back to the API's order. Numbers sort as
    numbers, the user, apiary and hive columns by the name shown, empty cells last.
  - Under the headers, one filter per column. A ✓/✗ column has a select. Any other
    takes a piece of the cell as shown, or a comparison: `>30`, `<=2.5`, `=7`, and on
    dates `>2026-12-01` or `<1/12/2026 10:00`.
  - A column's `filter` in `resources.js` is its default. The Attivo/Attiva columns
    start on ✓, so deactivated users, hives and nodes are hidden until the filter is
    changed or **Mostra tutto** clears every column filter.
  - The pager pages what the filters leave, 25 rows to start. A filter or sort change
    goes back to page 1; Aggiorna and a save keep the page.
- **An apiary's Condivisioni** use the owner's
  `/api/user/apiari/{id_apiario}/condivisioni` routes, which admins pass too. There are
  no admin copies of them. A hive's **Sposta** works the same way, through
  `PUT /api/user/arnie/{id_arnia}/apiario`.
- **A hive's Foto** opens a panel on `/api/user/arnie/{id_arnia}/foto`, which admins
  pass too. The Arnie table's Foto column shows which hives have one.
  - An `<img src>` cannot send the bearer token, so the panel fetches the photo like
    any other request and shows it from an object URL, released when the panel closes.
  - The upload goes as `FormData`, so the browser sets the multipart header itself.
    The page sends the file as it is: the API scales it, strips its metadata and
    enforces the 5 MB limit, and the panel shows its message on a 400 or 413.
- **The charts** load their own readings, in the picked period rather than the
  table's newest.
  - They draw the picked hive's readings in the picked period (the last year without
    dates), up to the newest 10000.
  - They are inline SVG, with no chart library.
  - A missing value breaks the line, so a measurement the ingest nulled shows as a gap.
- **The Panoramica tab** is computed from the lists every tab already loads. It makes no
  request of its own.
- **The URL hash names the view**: the tab, its filters, the main table's column
  filters (`c.<column>`), sort (`ordina`, `-` for down), page and size, and the charts
  toggle. For example: `#/letture?id_arnia=3&c.peso=%3E40&ordina=-peso&page=2&grafico=1`.
  Only what differs from the defaults is written; a cleared default is written empty.
  - Each step is a history entry, so Back undoes it.
  - A reload or a copied link opens the same view after the login.
  - This is about thirty lines in `url.js`, with no router library. The tabs share one
    table, so per-route templates would have nothing to hold.
- **The token lives in `sessionStorage`**, so it is gone when the tab closes. The page
  keeps only the access token and does not use `/api/auth/refresh`
  ([#16](https://github.com/fablab-imperia/meshbee-server/issues/16)): when the token
  expires, the next request gets a 401 and the page asks for the login again.

## Development

**There is no build step and no npm.** Edit the files and reload the browser.

The checks run with the rest of the suite:

```bash
docker-compose exec api pytest tests/unit/admin
```

`tests/unit/admin/test_admin_page.py` checks three things:

- the page is served;
- every local asset `index.html` references is served;
- no page file inserts markup (see [Gotchas](#gotchas)).

Anything else needs a browser. Log in with the admin account from `.env`.

## Gotchas

- **Data reaches the DOM only through `x-text`**, which escapes it. Users type the
  names; `x-html` or `innerHTML` would let a name run script with the admin's token.
  The test fails on either, in `index.html` or in any `*.js` here.
- **Upgrading a vendored library:** replace the file under `vendor/` and its reference
  in `index.html`. The version in the file name is deliberate: no CDN, so the page
  works on a LAN with no internet. The asset test catches a reference left pointing at
  the old name.
- **Every pager is one `<template id="pager">`**, which `pager(name, count)` in
  `pagination.js` copies into each `<nav class="pager">`. Alpine walks the nav's
  (still empty) children before that component's `init()` runs, so `init()`
  initialises the copy itself with `Alpine.initTree`.
- **An SVG `viewBox` must be written literally.** The HTML parser lowercases a bound
  `:viewBox`, and SVG then ignores it. The charts' numbers are `CHART_W` × `CHART_H`
  in `charts.js`.
- **A route the page uses changes with the API.** The page and the API ship in one
  image, so they never run different versions. A change to a route's shape still means
  checking this page in the same PR.

## Related

- [`api/`](../api/README.md): the routes this page calls, and the mount that serves it.
- [`meshbee_core/`](../meshbee_core/README.md): where every rule the page relies on
  lives.
- [`tests/`](../tests/README.md): how to run the suite.
- Main [README](../README.md): the stack as a whole.

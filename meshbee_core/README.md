# `meshbee_core/` — shared library

*[Versione italiana](README.it.md)*

**A library, not a service.** It has no `main`, no port and no container of its own.
Both entry points — [`api/`](../api/README.md) and
[`mqtt_handler/`](../mqtt_handler/README.md) — and the scripts in `scripts/` import it,
which is the whole point: a reading arriving over MQTT and one posted to the REST API
go through the *same* validation and the *same* INSERT.

It is installed into both images with `pip install -e .` from `pyproject.toml`
(distribution name `meshbee-core`), which is why both Dockerfiles build from the repo
root rather than from their own directory.

```
api/  ──┐
        ├──▶ meshbee_core ──▶ PostgreSQL
mqtt_handler/ ──┘
scripts/ ───────┘
```

## Contents

| Path | What it is |
|---|---|
| `config.py` | `CoreSettings` — the database fields and the error-reporting switch, which every process needs. |
| `db.py` | The SQLAlchemy engine, `get_session()`, and `integrity_errors()`. |
| `limits.py` | Every bound and value set, declared once. Read by `models.py` and by `mqtt_handler/contract.py`. |
| `paging.py` | `Paging` (which window of a list, and whether to count it) and `Page` (its rows, and the total). |
| `models.py` | The data model, declared once: each table and its API shapes (`XBase`, `XCreate`, `XUpdate`, `XResponse`) as one SQLModel family, plus the API-only models (login, tokens, series, messages). The source Alembic migrates from. |
| `migrations/` | Alembic: `env.py`, `upgrade()`, and the revisions. See [`database/`](../database/README.md#changing-the-schema). |
| `security.py` | Password hashing and verification, token hashing, and `new_token()` for emailed links. Framework-free. |
| `errors.py` | `NotFound`, `Conflict`, `InvalidData`, `Unavailable` — the vocabulary services raise. |
| `mail.py` | Outgoing email over any SMTP server (`SmtpConfig`, `Mailer`). Standard library only; every failure becomes `Unavailable`. The API builds the config from its own settings. Skips recipients on reserved domains or unknown TLDs (`is_deliverable_domain`). |
| `data/` | `tlds-alpha-by-domain.txt`, IANA's list of top-level domains, read by `mail.py`. A verbatim copy, dated in its first line; refresh it with `curl -o meshbee_core/data/tlds-alpha-by-domain.txt https://data.iana.org/TLD/tlds-alpha-by-domain.txt`. |
| `emails.py` | The text of each email the server sends, as subject and body. Plain Italian strings. |
| `reporting/` | Provider-neutral error reporting: `setup_reporting()`, `report_exception()`, a logging bridge, and the backends (`rollbar.py`), found by entry point. Infrastructure, like `mail.py`. The entry points call it; services and repositories never do. See [Error reporting](../README.md#error-reporting). |
| `storage.py` | Where uploaded files live: the `Storage` protocol, `LocalStorage` (a directory), and the hooks that tie a file to the transaction recording it. See [Stored files](#stored-files). |
| `images.py` | `process_photo`: an uploaded image decoded, turned upright, scaled down and re-encoded as WebP without metadata (Pillow). Every failure becomes `InvalidData`. |
| `repository/` | SQL. One module per table. |
| `services/` | Business decisions. One module per domain area. |

### `repository/` — tables and queries, nothing else

| Module | Covers |
|---|---|
| `utenti.py` | `utenti`. `get_credentials_by_email` is the only projection that includes `password_hash`. |
| `nodi.py` | `nodi`, including `register_if_absent` for the ingest path and `set_proprietario`. |
| `arnie.py` | `arnie`, and `STATO`: each hive with its node's name, its apiary and latest reading; `with_accesso` adds what a given user may do on it. `update` uses an `UNSET` sentinel so `attiva` is only touched when explicitly passed. |
| `apiari.py` | `apiari`: a user's own and those shared with them, and how many active hives one still holds. |
| `letture.py` | `letture`. `insert` is the single INSERT both entry points reach; `series` whitelists the column name. |
| `attivita.py` | `log_attivita`, with ownership-scoped update and delete. |
| `accessi.py` | `utenti_apiari` — the shares — and a user's access (`owner`, a role, or none) to an apiary or a hive. |
| `inviti.py` | `inviti_apiari`: pending shares to emails with no account (#40). `take_for_email` deletes and returns them in one statement. |
| `sessioni.py` | `token_sessione`: refresh tokens, found by their SHA-256. |
| `token_monouso.py` | `token_monouso`: single-use emailed tokens. `spend` is one conditional UPDATE, so a token cannot be used twice even concurrently. |
| `allegati.py` | `allegati`: the records of stored files. |

### `services/` — decisions

| Module | Covers |
|---|---|
| `auth.py` | Authentication, and authorization: `ROLE_ACTIONS`, what each role allows, and `can_on_arnia` / `can_on_apiario`. |
| `utenti.py` | Account lifecycle, including the refusal to deactivate yourself; every new account gets its `Default` apiary. |
| `nodi.py` | Nodes, and assigning one to an owner — its hives follow. |
| `arnie.py` | Hives: which ones a user sees, where a new one goes, moving one between its owner's apiaries, and their photo. |
| `allegati.py` | Stored files, whatever they belong to: process and store an image, remove one, find one's file. |
| `apiari.py` | Apiaries: every user's `Default`, and the rules for deleting one. |
| `letture.py` | Readings, the default one-year window, range validation. |
| `attivita.py` | The activity log. |
| `accessi.py` | Sharing an apiary: granting, changing and revoking roles; pending invitations for emails with no account, and turning them into shares when the account appears (#40). |
| `ingest.py` | The MQTT path: register the node, resolve or create the hive, store the reading. |
| `invitations.py` | Apiary invitations by email (#55): the invitation token on sharing, resending, the per-sender cap, and accepting (which creates the account). |
| `password_reset.py` | Password reset by email: who gets a token, the per-account cap, spending it. Hands the token back; the caller sends the email. |

## Layer rules

The layering is the reason this package exists, and it is worth stating flatly:

- **`repository/` = tables and queries**, written against the models in `models.py`.
  No decisions, no validation, no errors beyond what the database raises. Every
  function takes a `session` as its first argument, flushes what it writes, and
  returns plain dicts — never a model instance tied to the session. A list function
  takes a `Paging` and returns a `Page` of them, through `repository.fetch_page`; its
  ORDER BY ends on a unique column, so pages neither repeat nor skip rows.
- **`services/` = Meshbee decisions.** They call the repository and raise
  `errors.NotFound` / `Conflict` / `InvalidData`. **Never `HTTPException`** — a service
  does not know it is being called over HTTP, and the MQTT handler calls the same code.
- **Entry points and scripts** validate their input, call *one* service, and translate
  the outcome into whatever their protocol says (a status code, a log line).

So: new business logic goes in a service; new SQL goes in a repository; a new route or
a new topic is a thin call into an existing service. **SQL appearing in `api/`,
`mqtt_handler/` or `scripts/` means it went to the wrong place.**

## Session lifecycle

**The caller owns the transaction.** Services and repositories take a session and
never open one.

```python
with get_session() as session:  # one block == one transaction
    utenti_service.create_utente(session, user)
```

`get_session()` opens a SQLModel session on the shared engine and on the way out
**commits on a clean exit, rolls back and re-raises on an exception**, always returning
the connection to the pool.

A service that needs a constraint violation to *mean* something wraps the write in
`integrity_errors()`, naming the domain error for each kind:

```python
with integrity_errors(unique=Conflict("Email già registrata")):
    utenti.update(session, id_utente, updates)
```

Unmapped violations — a CHECK, say — propagate unchanged. Services never import the
driver.

Two consequences worth internalising:

- **Several service calls in one block are one atomic unit.** That is the mechanism to
  reach for when two writes must both happen or neither.
- **Returning quietly instead of raising will commit a partial write.** This is why
  `ingest.register_node_and_resolve_arnia` raises `NotFound` rather than returning
  `None` — a quiet return would have persisted the node registration it had just done.

The pool is opened by each process at startup with its own size:
`init_db_pool(settings, maxconn=...)` — 20 for the API, 10 for the handler, 2 for the
seed. The pool is SQLAlchemy's `QueuePool`, which is thread-safe: the API's routes are
plain `def` and run in FastAPI's threadpool. The library never picks its own configuration; settings are always passed in.

### Stored files

A file is not part of any transaction, so the services tie it to the session that
records it (`storage.py`):

- **a new file** is written before its row, and `discard_on_rollback` removes it if the
  transaction rolls back;
- **a replaced or deleted file** stays until the transaction has committed, and
  `delete_after_commit` removes it then.

A failed request therefore never leaves a row pointing at a missing file. A crash
between commit and delete can leave a file with no row: wasted space, never a broken
photo. Keys are new for every upload (`arnie/<id>/<uuid>.webp`), so a file is never
overwritten while a client may be reading it.

`allegati` does not say what a file belongs to. The owner points at it with a foreign
key of its own (`arnie.id_foto`, `ON DELETE SET NULL`). The next kind of attachment, a
profile photo say, is one more such column plus a few lines in its service around
`services/allegati.py`. The storage directory is the caller's to choose: the API passes
a `Storage` built from `STORAGE_DIR`.

## Configuration

`CoreSettings` holds **only** what every process needs: the database, and error
reporting, since every process reports. The reporting fields are all optional:

| Variable | Type | Default |
|---|---|---|
| `DB_HOST` | str | `localhost` (compose: `postgres`) |
| `DB_PORT` | int | `5432` |
| `DB_NAME` | str | `beehive_iot` |
| `DB_USER` | str | `beehive_user` |
| `DB_PASSWORD` | secret | **required** |
| `ERROR_REPORTING_ENABLED` | bool | `false` |
| `ERROR_REPORTER` | str | unset |
| `ERROR_REPORTER_ENVIRONMENT` | str | `development` |

A backend's own settings (`ROLLBAR_ACCESS_TOKEN`) live in its module, read only when it
is selected, so adding a provider never touches `CoreSettings`.

Each entry point subclasses it with its own extras: `api/config.py` adds the JWT and
CORS fields, `mqtt_handler/config.py` the `MQTT_*` fields, `scripts/seed.py` the two
initial passwords.

**Put a new field in the narrowest class that needs it.** A required field added to
`CoreSettings` must be present in the environment of *every* service in
`docker-compose.yml`, or that service crashes on import — the `seed` container, for
instance, is never given `JWT_SECRET_KEY` because it has no use for one.

Secrets are `SecretStr`, so they do not leak into a log line or a traceback; read them
with `.get_secret_value()`. `get_core_settings()` is `lru_cache`d — the test suite
clears that cache between tests, which is what makes settings testable at all.

## Validation

The ranges are validated by the models in `models.py`, with the bounds from `limits.py`:

| Field | Range | Where else |
|---|---|---|
| `temperatura` | −50 to 100 °C | CHECK `valid_temperatura`, MQTT contract |
| `umidita` | 0 to 100 % | CHECK `valid_umidita`, MQTT contract |
| `peso` | ≥ 0 kg | CHECK `valid_peso`, MQTT contract |
| `latitudine` | −90 to 90 | CHECK `apiari_valid_latitudine` |
| `longitudine` | −180 to 180 | CHECK `apiari_valid_longitudine` |
| password | 8 chars min, **72 bytes** max | — |
| `ruolo` | `user`, `admin` | CHECK on `utenti.ruolo` |
| apiary roles | `viewer`, `collaborator`, `manager` | CHECK on `utenti_apiari.ruolo` |
| `tipo_attivita` | 8 values | CHECK on `log_attivita.tipo_attivita` |

**Every bound and value set is declared once, in `limits.py`.** The validators on the
API shapes, the CHECK constraints on the tables (both in `models.py`) and the JSON Schema keywords in
`mqtt_handler/contract.py` all read the same constants, so changing a number changes
all three — and the database follows through a migration (autogenerate misses CHECKs;
see [`database/`](../database/README.md#changing-the-schema)).
`tests/integration/core/test_schemas.py` still asserts against a real database that a
value refused here is refused there too.

Two more validation notes:

- **`UserLogin.email` is normalised but not format-checked.** A malformed email at
  login must produce a **401**, not a 422 — a validation error would tell an attacker
  which of the two fields was wrong. `UserBase.email` (creating an account) *is*
  checked.
- **The password limit is 72 bytes, not 72 characters.** That is bcrypt's, not ours: it
  truncates silently past 72 bytes, so a longer password would have characters that
  make no difference. Under UTF-8 an emoji costs four.

## Security

`security.py` is deliberately tiny and depends on nothing: bcrypt at **cost 12**,
`get_password_hash` and `verify_password`. Verification returns `False` on *any*
exception (a malformed hash in the database is a failed login, not a 500).

The API and `scripts/seed.py` both use it, which is why a seeded account and one
created through the admin API are indistinguishable.

## Development

The package is bind-mounted into every container, so an edit is live for the API
(uvicorn `--reload`) and needs a restart for the handler.

```bash
docker-compose exec api pytest tests/unit/core tests/integration/core
```

Tests mirror the source layout: `meshbee_core/config.py` →
`tests/unit/core/test_config.py`. **Anything whose substance is SQL belongs in
`tests/integration/`** — a fake session only proves we built a statement, not that the
statement is right.
See [`tests/`](../tests/README.md).

## Gotchas

- **Adding a required field to `CoreSettings` can break services that never use it.**
  Narrowest class wins.
- **`nodi.ultimo_messaggio` is set by `services/ingest.py` only.** It means "last MQTT
  message received", in server time; a reading entered any other way must not touch it
  — see [`database/`](../database/README.md#no-views-no-triggers).
- **`repository/letture.py::series` whitelists the column name.** It is the one place a
  column name comes from a caller, so it is compared against `SERIES_FIELDS` and raises
  on anything else. Do not "simplify" it into an f-string.
- **`arnie.update` uses an `UNSET` sentinel, not `None`.** `None` is a legitimate value
  to write; the sentinel is how "the caller said nothing about this column" is kept
  distinct, which is what stops a user-facing update from silently retiring a hive.
- **An unknown action raises** rather than returning `False` — a typo fails loudly
  instead of quietly reading as "owner only".

## Related

- [`api/`](../api/README.md) — how these errors become status codes.
- [`mqtt_handler/`](../mqtt_handler/README.md) — the other caller, and `services/ingest.py`.
- [`database/`](../database/README.md) — the tables the repository layer talks to.
- [`tests/`](../tests/README.md) — the two tiers and where a new test belongs.
- Main [README](../README.md) — the stack as a whole.

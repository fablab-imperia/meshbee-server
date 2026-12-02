# `mqtt_handler/` — MQTT ingest

*[Versione italiana](README.it.md)*

The **MQTT entry point**: a headless subscriber that listens to the broker, decodes
what the nodes publish and stores it. It has no HTTP surface, no port and no clients —
it is a loop between Mosquitto and PostgreSQL.

```
ESP32 nodes ──MQTT──▶ Mosquitto ──▶ mqtt-handler ──▶ PostgreSQL ◀── FastAPI
                       :1883         (this package)                 (api)
```

Like the API it is **thin**: `payload.py` decodes, `handler.py` opens a session and
calls one service. The writing itself is `meshbee_core.services.ingest`, which is why
a reading arriving over MQTT and one posted to `/api/admin/letture` produce the same
row. It is also the only place that sets `nodi.ultimo_messaggio`, the receipt time of
a node's last message, and it creates the nodes and hives it has not seen before.

It is **the only part of the server that speaks MQTT**. It logs in as `MQTT_USER`
(see the broker's [accounts](../mosquitto/README.md#accounts)). The API only reads the
database. So if the handler is down or cannot log in, the API and the app keep working
but show no new readings. And the readings published in the meantime are lost: the
handler subscribes at QoS 0 with a clean session, so the broker keeps nothing for it.

- **No hot reload**: after a code change, `docker-compose restart mqtt-handler`.
- **A `.env` change** (e.g. `MQTT_PASSWORD`) needs `docker-compose up -d mqtt-handler`;
  `restart` does not reread it.
- **Is it connected?** `docker-compose logs --tail=20 mqtt-handler` shows
  `Connesso al broker MQTT …` and `Sottoscritto al topic: beehive/+/data`.

## Contents

| Path | What it is |
|---|---|
| `handler.py` | Broker plumbing: connect, subscribe, the `on_message` callback, signal handling. |
| `payload.py` | Decoding what a node actually put on the wire. No broker, no database — the testable part. |
| `contract.py` | The wire format as a pydantic model. Nothing validates against it at runtime; it exists to generate the schema. |
| `mqtt-payload.schema.json` | The generated JSON Schema. Committed — see [Schema](#schema). |
| `config.py` | `Settings(CoreSettings)` — the `MQTT_*` fields and `DEDUP_WINDOW_SECONDS` on top of the DB fields. |
| `__main__.py` | `python -m mqtt_handler` → `handler.main()`. |
| `Dockerfile` | Image for the `mqtt-handler` service. Build context is the repo root. |
| `requirements.txt` | `paho-mqtt` only — everything else comes from `meshbee_core`. |

## The topic

The handler subscribes to **`beehive/+/data`** (`MQTT_TOPIC`). Nodes publish to
`beehive/<id_nodo>/data`.

`+` is **one** level of wildcard. A node publishing to `beehive/NODE001/sensors/data`
connects happily, gets no error from the broker, and is silently ignored — this is the
failure mode to check first when a node "works" but nothing lands in the database.

## Payload

The payload is a **JSON object**. Anything else — an array, a bare number, invalid
UTF-8, malformed JSON — is logged and dropped. The table below is the readable form of
the contract; [Schema](#schema) is the machine-readable one.

| Field | Type | Required | Notes |
|---|---|---|---|
| `id_nodo` | string | see below | Falls back to the topic. |
| `id_sensore` | string | no | Identifies the hive on that node. Unknown value → a hive is created. |
| `timestamp` | string | no | ISO 8601. Absent or unparseable → server time. |
| `temperatura` | number | no | °C, **−50 to 100**. |
| `umidita` | number | no | %, **0 to 100**. |
| `peso` | number | no | kg, **≥ 0**. |
| `bat` | number | no | Battery voltage, V, **0 to 5**. Stored as `letture.batteria`. |
| `dati_raw` | object | no | Stored verbatim as JSONB — RSSI, whatever else the firmware wants to keep. |

```json
{
  "id_sensore": "SENSOR01",
  "timestamp": "2026-08-05T14:30:00Z",
  "temperatura": 34.5,
  "umidita": 65.2,
  "peso": 42.35,
  "bat": 4.01,
  "dati_raw": {"rssi": -67}
}
```

Four details that are easy to get wrong:

- **The node id may come from either place, and the payload wins.** `id_nodo` in the
  payload overrides the topic segment. A message is only rejected when neither
  supplies one.
- **A bad clock never costs a measurement.** `Z` is rewritten to `+00:00` (the ESP32
  firmware sends the Zulu suffix, which `fromisoformat` rejected before Python 3.11);
  a value that still will not parse is logged as a warning and the reading is stored
  with the **server's** time. Silence is worse than a slightly wrong timestamp.
- **Every measurement is optional, and one bad value doesn't cost the others.** A
  payload with only `peso` is valid. A `temperatura` of 200 (or `"n/a"`) is stored as
  null, the rest of the reading is kept, and the discarded value is recorded as text in
  `dati_raw.discarded` and logged as a warning. The API's manual insert refuses the same
  value with a 422 instead: a person can correct it, a node can't. The limits are the
  same in both paths and exist as CHECK constraints in the schema — see
  [`database/`](../database/README.md).
- **`timestamp` is the reading's time, not the node's "last heard from".** Every stored
  message stamps `nodi.ultimo_messaggio` with the time it was *received*, so a node with
  a wrong clock still shows as alive, and replayed old readings cannot rewind it.

## Schema

The table above is prose; [`mqtt-payload.schema.json`](mqtt-payload.schema.json) is the
same contract as **JSON Schema (draft 2020-12)**, for the consumers that cannot read a
table — the firmware, the app, a code generator.

| Where | What it is |
|---|---|
| `contract.py` | The source of truth: a pydantic model, one field per wire field. |
| `mqtt-payload.schema.json` | The generated artifact, committed like `api/openapi.json`. |
| <https://raw.githubusercontent.com/fablab-imperia/meshbee-server/main/mqtt_handler/mqtt-payload.schema.json> | The same file served raw off `main`, and what its own `$id` points at. Reference **that** URL — a relative path only resolves for someone who has this repo checked out. |

Moving or renaming `mqtt-payload.schema.json` therefore breaks every `$ref` written
against it. Treat the path as part of the contract.

**`contract.py` is not in the code path.** `parse_message` does not validate against it
and never will: a node with one broken sensor must still get its other measurements
stored, so decoding stays lenient and the ranges are enforced once, later, in
`meshbee_core`. The model exists to be exported, not to run.

Which means only the tests keep the two honest.
`tests/unit/mqtt_handler/test_contract.py` asserts that the model's fields are exactly
the keys `parse_message` returns, that the committed JSON is what the model generates,
and that the example above validates — in both languages.
Its ranges are not its own: they are imported from `meshbee_core/limits.py`, the
constants `LetturaBase` and the CHECK constraints are built from, and
`tests/integration/core/test_schemas.py` checks the published values against a real
database.

**Regenerate it after any change to the payload shape** — nothing does it automatically:

```bash
docker-compose exec api python -m scripts.export_mqtt_schema
```

The output is sorted and indented, so regenerating an unchanged contract leaves an empty
diff. `pytest` fails until you have.

## Auto-provisioning

A node may start transmitting before anybody registers it, so the ingest path creates
what it needs instead of refusing the reading (`meshbee_core/services/ingest.py`):

1. The node is registered if it is not already known (`Nodo <id_nodo>`), **unassigned**:
   nobody owns it until an admin assigns it, and until then only admins see it.
2. With an `id_sensore`: the matching hive is used, or **a new one is created**
   (`Arnia <id_nodo>-<id_sensore>`) — in the node owner's `Default` apiary, or
   unassigned like its node.
3. Without an `id_sensore`: the node's **first** hive is used.
4. If the node has no hive at all and sent no `id_sensore`, the reading is dropped with
   `NotFound` — raising rather than returning quietly, because the caller's session
   commits on a clean exit and a silent return would leave the node registration
   behind.

**`POST /api/admin/letture` deliberately does not do any of this** — it answers 404 for
an unknown arnia. Provisioning is a property of the ingest path, not of the shared
layer. Everything that must stay identical between the two paths is pinned by
`tests/integration/test_ingest_parity.py`, which compares every column but
`id_lettura`.

## Duplicates

One measurement reaches the broker several times. The sender transmits every reading
**4 times**, about a second apart, to make up for a LoRa link with no acknowledgement,
and every receiver in range forwards its own copy. The copies carry no message id and
often no timestamp, so nothing in them says they are the same reading.

Ingest therefore keeps **one reading per hive within `DEDUP_WINDOW_SECONDS`** (default
300, i.e. 5 minutes). A reading within the window of one the hive already has,
in either direction, is dropped. The reference time is the node's `timestamp`, or the
time of receipt when the node sent none. A dropped copy still updates the node's
`ultimo_messaggio`, because the node *was* heard, and it is logged at `INFO` as
`Lettura duplicata ignorata per arnia …` with the node, sensor, timestamp and
measurements it carried and the id and time of the reading it matched, so the duplicate
rate stays visible and retransmissions (seconds apart) can be told from a node that
reports faster than the window (minutes apart).

It is **best effort**, by decision (#4): a node reporting more often than the window
loses readings, and two handler instances running at once could both store a copy.
Neither matters for hive data, and the firmware is left alone. `0` turns it off. To change it, set `DEDUP_WINDOW_SECONDS` in `.env` and run `docker-compose up -d mqtt-handler` (a `restart` keeps the old environment).
**The API never deduplicates**: a reading posted to `/api/admin/letture` is stored
however close it is to the last one.

## Configuration

`Settings` extends `CoreSettings` (the database fields — see
[`meshbee_core/`](../meshbee_core/README.md#configuration)) with:

| Variable | Default | Set by compose to |
|---|---|---|
| `MQTT_BROKER` | `localhost` | `mosquitto` |
| `MQTT_PORT` | `1883` | `1883` |
| `MQTT_TOPIC` | `beehive/+/data` | `beehive/+/data` |
| `MQTT_CLIENT_ID` | `beehive-mqtt-handler` | — |
| `MQTT_USER` | none | `${MQTT_USER:-beehive}` |
| `MQTT_PASSWORD` | none | `${MQTT_PASSWORD}` |
| `DEDUP_WINDOW_SECONDS` | `300` | `${DEDUP_WINDOW_SECONDS:-300}` (see [Duplicates](#duplicates)) |

Credentials are only sent when **both** are set; with either missing the client
connects anonymously, which the broker refuses (`allow_anonymous false`). The password
must match the hash in `mosquitto/config/passwd` — regenerate it with `just mqtt-passwd --force`
whenever you change `MQTT_PASSWORD`.

## Development

**There is no hot reload.** Editing a file here changes nothing until the process
restarts — this is the single most common way to spend ten minutes debugging code that
is not running:

```bash
docker-compose restart mqtt-handler
docker-compose logs -f mqtt-handler
```

Publish a test reading from inside the broker container, so no client install is needed:

```bash
set -a; . ./.env; set +a
docker-compose exec -T mosquitto mosquitto_pub \
  -h localhost -u "$MQTT_USER" -P "$MQTT_PASSWORD" \
  -t beehive/NODE001/data \
  -m '{"id_sensore":"SENSOR01","temperatura":34.5,"umidita":65,"peso":42.35,"bat":4.01}'
```

The handler logs one line per stored reading. Confirm it landed:

```bash
docker-compose exec postgres psql -U beehive_user -d beehive_iot \
  -c 'SELECT id_lettura, id_arnia, timestamp, temperatura, batteria FROM letture ORDER BY id_lettura DESC LIMIT 3;'
```

Tests live in `tests/unit/mqtt_handler/` (payload decoding and the contract, no broker
needed) and `tests/integration/test_ingest_parity.py` — see [`tests/`](../tests/README.md).

## Gotchas

- **No hot reload** — `docker-compose restart mqtt-handler` after every edit.
- **A rejected reading is dropped, not retried.** A `CoreError` is logged as
  `Lettura scartata` with no traceback and the message is gone: the broker got its
  acknowledgement before the handler ever looked at the payload. There is no
  dead-letter queue.
- **A reading that fails to save is lost too, but reported.** A database error while
  storing a valid message is logged with its traceback and, with
  [error reporting](../README.md#error-reporting) on, sent with the topic and node id.
  A rejected or malformed message is never reported: that is the node's problem, not
  the server's.
- **`beehive/+/data` matches exactly one level** — see [The topic](#the-topic).
- **`contract.py` is documentation, not validation.** Editing it changes no behaviour;
  editing `payload.py` changes no contract. A payload-shape change is both, plus
  `just contract`.
- **Every node shares one credential.** A compromised node cannot be revoked
  individually, and any account that authenticates can publish to any topic (no ACLs).
  See [`mosquitto/`](../mosquitto/README.md).
- **The pool here is 10 connections**, against the API's 20 — one process consuming one
  message at a time does not need more.

## Related

- [`mosquitto/`](../mosquitto/README.md) — the broker: credentials, persistence, ACLs.
- [`meshbee_core/`](../meshbee_core/README.md) — `services/ingest.py`, where the reading is actually written.
- [`api/`](../api/README.md) — the other writer, and `POST /api/admin/letture`.
- [`database/`](../database/README.md) — `letture`, `nodi`, `arnie`, and why there is no trigger.
- [The published contract](https://fablab-imperia.github.io/meshbee/contract/mqtt-payload/) — the same payload, documented for the firmware and the app.
- Main [README](../README.md) — the stack as a whole.

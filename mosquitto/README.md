# `mosquitto/` — MQTT broker

*[Versione italiana](README.it.md)*

This directory is the **state directory of the Mosquitto broker**, bind-mounted
straight into the `eclipse-mosquitto:2.1-alpine` container. It holds no application
code: the broker is an off-the-shelf image, and everything here is its
configuration and runtime data.

## Contents

| Path | What it is | In git |
|---|---|---|
| `config/mosquitto.conf` | Broker configuration. The only source file here. | **tracked** |
| `config/passwd` | Broker credentials, hashed (sha512-pbkdf2) by `mosquitto_passwd`. Owned by uid 1883. | ignored — it is a secret |
| `data/mosquitto.db` | Persistence: retained messages and queued QoS 1/2 messages for offline subscribers. | ignored — runtime state |

`docker-compose.yml` mounts the first two:

```yaml
volumes:
  - ./mosquitto/config:/mosquitto/config
  - ./mosquitto/data:/mosquitto/data
```

There is deliberately **no log mount** — the broker logs to stdout and Docker
rotates it. Read it with `docker-compose logs -f mosquitto`.

> If you have a leftover `mosquitto/log/` directory from an older checkout,
> nothing writes to it any more and it can be deleted.

## How it fits the system

```
ESP32 nodes ──MQTT──▶ Mosquitto ──▶ mqtt-handler ──▶ PostgreSQL ◀── FastAPI ◀── app
                       :1883         (subscriber)                    (api)
```

The broker is the **entry point for sensor data**. Nodes publish to
`beehive/<id_nodo>/data`; the `mqtt-handler` service subscribes to
`beehive/+/data`, decodes the payload and stores it through `meshbee_core`.

A broker is a relay. **Publishers** send a message to a *topic*, **subscribers** say
which topics they want, and the broker hands each message to whoever subscribed to
it. It does not read the content and keeps no readings. With a broker in the middle,
the gateways and the server never connect to each other. Each side knows only the
broker's address, so either can restart or move without the other noticing. MQTT is
also light and copes with flaky links, which suits an ESP32 in the field better than
HTTP. Each side logs in with its own [account](#accounts).

**If the broker is down, no reading reaches the server.** Whether a gateway keeps
what it couldn't send is up to its firmware. The API and the app keep working, but
show no new readings.

Two things to keep in mind:

- **The API never touches MQTT.** It reads the same database, but it is not a
  broker client. Restarting the broker does not affect the REST API.
- **Mosquitto stores nothing of ours.** `data/` only holds broker-level
  bookkeeping. The readings live in PostgreSQL. Deleting `data/` loses at most
  undelivered retained/QoS messages, never stored readings.

Ports: **1883** (MQTT, used) and **9001** (WebSockets, configured but unused —
it exists for a future browser client).

## Setup

The broker runs with `allow_anonymous false`, so **it will not start without
`config/passwd`**. This is the single most common cause of a failing stack.

```bash
just mqtt-passwd           # generates config/passwd from MQTT_USER / MQTT_PASSWORD in .env
just mqtt-passwd --force   # replaces an existing one
```

`just setup` does this for you on a fresh clone. **Regenerate it with `--force`
whenever `MQTT_PASSWORD` changes in `.env`** — the file holds a hash, so it does
not follow the variable automatically, and the handler will start failing
authentication. Without `--force` the recipe refuses to touch an existing file:
the new one holds only `MQTT_USER`, so any other account in it would be lost.

The password check is Mosquitto's **password-file plugin**
(`global_plugin` + `plugin_opt_password_file` in `mosquitto.conf`), which
replaces the `password_file` option deprecated in 2.1. The file is the same one
`mosquitto_passwd` always wrote.

**On Linux the file must belong to uid 1883.** Since 2.1 the broker reads it
after dropping to its `mosquitto` user, so a root-owned `0600` file stops the
broker with `Unable to open pwfile`. `just mqtt-passwd` sets the owner. For a
file made some other way: `sudo chown 1883:1883 mosquitto/config/passwd`.
(macOS bind mounts ignore ownership, so this never shows up in development.)

## Accounts

The broker has two kinds of client, and each has its own account in `config/passwd`:

| Account | Used by | Does | Password lives in |
|---|---|---|---|
| `MQTT_USER` (default `beehive`) | `mqtt-handler`, and the broker healthcheck | Subscribes to `beehive/+/data` | `.env` as `MQTT_PASSWORD`, and its hash in `passwd` |
| The gateway account | The ESP32 gateways in the field | Publishes to `beehive/<id_nodo>/data` | The gateway firmware, and its hash in `passwd` |

`just mqtt-passwd` creates only the first one: in development, test readings are
published with `MQTT_USER` too. A deployment with real gateways adds the gateway account
by hand (`mosquitto_passwd` without `-c`). Both accounts are allowed the same things
(there are no ACLs, see [Gotchas](#gotchas)); what differs is who uses each one, and
what else has to change with its password.

### Changing a password

On a server with both accounts, change the one you need **in place**.
`just mqtt-passwd --force` and `mosquitto_passwd -c` rewrite the file with `MQTT_USER`
only, and lock the gateways out.

```bash
docker compose exec mosquitto mosquitto_passwd /mosquitto/config/passwd <user>   # prompts for it
sudo chown 1883:1883 mosquitto/config/passwd   # mosquitto_passwd leaves it owned by root
sudo cut -d: -f1 mosquitto/config/passwd       # every account is still there
docker compose restart mosquitto
```

- **`MQTT_USER`**: put the same value in `.env` as `MQTT_PASSWORD`, then
  `docker compose up -d mqtt-handler mosquitto` (`restart` does not reread `.env`). The
  gateways are not affected.
- **The gateway account**: every gateway must be flashed with the new password, and is
  refused until it is, so no readings arrive. Have the firmware ready first.

Skipping the `chown` stops the broker at start: `docker compose ps` shows
`Restarting (13)` and the log says `Unable to open pwfile`.

### Checking it works

1. `docker compose ps mosquitto` shows `healthy`. The healthcheck logs in as
   `MQTT_USER` with the password in `.env`, every 30 s.
2. `docker compose logs --tail=50 mosquitto` has no `Unable to open pwfile`. A
   `not authorised` line names a client still on the old password.
3. `docker compose logs --tail=20 mqtt-handler` shows `Connesso al broker MQTT …` and
   `Sottoscritto al topic: beehive/+/data`, not `Connessione fallita con codice: Not authorized`.
4. The gateways still get through: `nodi.ultimo_messaggio` moves only when an MQTT
   message arrives, so if `SELECT max(ultimo_messaggio) FROM nodi;` keeps advancing
   after a publish interval, the whole chain (gateway → broker → handler → database) works.

## Development

Publish a test reading (from inside the broker container, so no client install
is needed):

```bash
set -a; . ./.env; set +a
docker-compose exec -T mosquitto mosquitto_pub \
  -h localhost -u "$MQTT_USER" -P "$MQTT_PASSWORD" \
  -t beehive/NODE001/data \
  -m '{"id_sensore":"SENSOR01","temperatura":34.5,"umidita":65,"peso":42.35}'
```

Watch every topic live — useful to confirm a node is actually transmitting:

```bash
docker-compose exec mosquitto mosquitto_sub \
  -h localhost -u "$MQTT_USER" -P "$MQTT_PASSWORD" -t 'beehive/#' -v
```

Follow the broker and the handler side by side:

```bash
docker-compose logs -f mosquitto
docker-compose logs -f mqtt-handler
```

Confirm authentication is really enforced — this must be refused:

```bash
docker-compose exec -T mosquitto mosquitto_pub -h localhost -t beehive/X/data -m '{}'
# Error: The connection was refused.
```

After editing `mosquitto.conf`, restart and **read the log** — a bad directive
makes the broker exit and restart in a loop, which `docker-compose ps` alone
will not make obvious:

```bash
docker-compose up -d --force-recreate mosquitto
docker-compose logs --tail=20 mosquitto
```

## Gotchas

- **`max_packet_size` does not accept `0`.** It is the modern replacement for
  the deprecated `message_size_limit 0`, but passing `0` makes the broker refuse
  to start. No limit is already the default, so the directive is simply absent.
- **No ACLs.** Any account that authenticates can publish and subscribe to any
  topic. With a single shared node credential that is the current design; an
  `acl_file` would be the way to restrict a node to its own topic.
- **The handler subscribes to `beehive/+/data`** — one level of wildcard. A node
  publishing to `beehive/NODE001/sensors/data` will connect happily and be
  silently ignored. See `MQTT_TOPIC` in `mqtt_handler/config.py`.
- **Gateway credentials are shared.** Every gateway uses the same
  [gateway account](#accounts), so a compromised gateway cannot be revoked individually.
- **The image tag is `2.1-alpine`.** 2.1 has no plain tag, so Dependabot only
  follows the `-alpine` line. The tag lives only in `docker-compose.yml`:
  `just mqtt-passwd` and CI run the compose service.
- **`unhealthy` is real.** The healthcheck reads a `$SYS` message with
  `MQTT_USER`/`MQTT_PASSWORD`, so `docker-compose ps` shows `unhealthy` when the
  broker is down *or* `passwd` no longer matches `.env`.
- **`mosquitto_passwd -c` no longer overwrites** an existing file in 2.1; the
  recipe deletes it first.
- **`acl_file` is deprecated too.** If ACLs come (#38), use the acl-file plugin
  or dynamic security instead.

## Related

- [`mqtt_handler/`](../mqtt_handler/README.md) — the subscriber: `payload.py` decodes, `handler.py` stores, and the payload format.
- `docker-compose.yml` — the `mosquitto` and `mqtt-handler` services.
- Main [README](../README.md) — the stack as a whole.

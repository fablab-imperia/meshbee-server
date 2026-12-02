# `mosquitto/` — broker MQTT

*[English version](README.md)*

Questa directory è la **directory di stato del broker Mosquitto**, montata
direttamente dentro il container `eclipse-mosquitto:2.1-alpine`. Non contiene codice
applicativo: il broker è un'immagine pronta all'uso, e qui c'è soltanto la sua
configurazione e i suoi dati di runtime.

## Contenuto

| Percorso | Cos'è | In git |
|---|---|---|
| `config/mosquitto.conf` | Configurazione del broker. L'unico file sorgente qui. | **versionato** |
| `config/passwd` | Credenziali del broker, con hash (sha512-pbkdf2) generato da `mosquitto_passwd`. Di proprietà dell'uid 1883. | ignorato — è un segreto |
| `data/mosquitto.db` | Persistenza: messaggi retained e code QoS 1/2 per i subscriber offline. | ignorato — stato di runtime |

`docker-compose.yml` monta i primi due:

```yaml
volumes:
  - ./mosquitto/config:/mosquitto/config
  - ./mosquitto/data:/mosquitto/data
```

**Non c'è alcun mount per i log**, di proposito: il broker scrive su stdout e
Docker si occupa della rotazione. Si leggono con
`docker-compose logs -f mosquitto`.

> Se ti resta una directory `mosquitto/log/` da un checkout precedente, non ci
> scrive più nessuno e può essere cancellata.

## Come si inserisce nel sistema

```
Nodi ESP32 ──MQTT──▶ Mosquitto ──▶ mqtt-handler ──▶ PostgreSQL ◀── FastAPI ◀── app
                      :1883         (subscriber)                    (api)
```

Il broker è il **punto d'ingresso dei dati dei sensori**. I nodi pubblicano su
`beehive/<id_nodo>/data`; il servizio `mqtt-handler` si sottoscrive a
`beehive/+/data`, decodifica il payload e lo salva passando per `meshbee_core`.

Un broker è un ripetitore. I **publisher** mandano un messaggio a un *topic*, i
**subscriber** dicono quali topic vogliono, e il broker consegna ogni messaggio a chi
si è sottoscritto. Non ne legge il contenuto e non conserva letture. Con un broker in
mezzo, i gateway e il server non si collegano mai fra loro. Ognuno conosce solo
l'indirizzo del broker, quindi ciascuno può riavviarsi o spostarsi senza che l'altro se
ne accorga. MQTT è anche leggero e regge i collegamenti instabili, cosa che si adatta a
un ESP32 sul campo meglio di HTTP. Ogni lato si collega con il proprio
[account](#account).

**Se il broker è giù, nessuna lettura arriva al server.** Se un gateway conservi ciò
che non è riuscito a inviare dipende dal suo firmware. L'API e l'app continuano a
funzionare, ma non mostrano letture nuove.

Due cose da tenere a mente:

- **L'API non tocca MQTT.** Legge lo stesso database, ma non è un client del
  broker. Riavviare il broker non ha effetti sull'API REST.
- **Mosquitto non conserva dati nostri.** In `data/` c'è solo contabilità
  interna del broker. Le letture stanno in PostgreSQL. Cancellare `data/` fa
  perdere al massimo messaggi retained/QoS non ancora consegnati, mai letture
  già salvate.

Porte: **1883** (MQTT, in uso) e **9001** (WebSocket, configurata ma non
utilizzata — è lì per un futuro client browser).

## Setup

Il broker gira con `allow_anonymous false`, quindi **non parte senza
`config/passwd`**. È di gran lunga la causa più frequente di stack che non si
avvia.

```bash
just mqtt-passwd           # genera config/passwd da MQTT_USER / MQTT_PASSWORD in .env
just mqtt-passwd --force   # sostituisce quello esistente
```

`just setup` lo fa già su un clone nuovo. **Va rigenerato con `--force` ogni
volta che `MQTT_PASSWORD` cambia** in `.env`: il file contiene un hash, quindi
non segue automaticamente la variabile, e l'handler comincerebbe a fallire
l'autenticazione. Senza `--force` la ricetta si rifiuta di toccare un file
esistente: quello nuovo contiene solo `MQTT_USER`, quindi ogni altro account
andrebbe perso.

Il controllo della password è il **plugin password-file** di Mosquitto
(`global_plugin` + `plugin_opt_password_file` in `mosquitto.conf`), che
sostituisce l'opzione `password_file`, deprecata nella 2.1. Il file è lo stesso
che `mosquitto_passwd` ha sempre scritto.

**Su Linux il file deve appartenere all'uid 1883.** Dalla 2.1 il broker lo legge
dopo essere passato al suo utente `mosquitto`, quindi un file `0600` di root
ferma il broker con `Unable to open pwfile`. `just mqtt-passwd` imposta il
proprietario. Per un file creato in altro modo:
`sudo chown 1883:1883 mosquitto/config/passwd`. (I bind mount di macOS ignorano
il proprietario, quindi in sviluppo il problema non si vede mai.)

## Account

Il broker ha due tipi di client, e ognuno ha il proprio account in `config/passwd`:

| Account | Usato da | Fa | La password sta in |
|---|---|---|---|
| `MQTT_USER` (default `beehive`) | `mqtt-handler` e l'healthcheck del broker | Si sottoscrive a `beehive/+/data` | `.env` come `MQTT_PASSWORD`, e il suo hash in `passwd` |
| L'account dei gateway | I gateway ESP32 sul campo | Pubblica su `beehive/<id_nodo>/data` | Il firmware del gateway, e il suo hash in `passwd` |

`just mqtt-passwd` crea solo il primo: in sviluppo anche le letture di prova si
pubblicano con `MQTT_USER`. Un'installazione con gateway reali aggiunge a mano l'account
dei gateway (`mosquitto_passwd` senza `-c`). I due account possono fare le stesse cose
(non ci sono ACL, vedi [Trappole](#trappole)); cambia chi usa ciascuno, e cos'altro va
cambiato insieme alla sua password.

### Cambiare una password

Su un server con entrambi gli account, cambia quello che serve **sul posto**.
`just mqtt-passwd --force` e `mosquitto_passwd -c` riscrivono il file con il solo
`MQTT_USER`, e lasciano fuori i gateway.

```bash
docker compose exec mosquitto mosquitto_passwd /mosquitto/config/passwd <utente>   # la chiede
sudo chown 1883:1883 mosquitto/config/passwd   # mosquitto_passwd lo lascia di root
sudo cut -d: -f1 mosquitto/config/passwd       # ci sono ancora tutti gli account
docker compose restart mosquitto
```

- **`MQTT_USER`**: metti lo stesso valore in `.env` come `MQTT_PASSWORD`, poi
  `docker compose up -d mqtt-handler mosquitto` (`restart` non rilegge `.env`). I
  gateway non ne risentono.
- **L'account dei gateway**: ogni gateway va riprogrammato con la nuova password, e
  finché non lo è viene rifiutato, quindi non arrivano letture. Prepara prima il firmware.

Se salti il `chown` il broker si ferma all'avvio: `docker compose ps` mostra
`Restarting (13)` e il log dice `Unable to open pwfile`.

### Verificare che funzioni

1. `docker compose ps mosquitto` mostra `healthy`. L'healthcheck si collega come
   `MQTT_USER` con la password di `.env`, ogni 30 s.
2. `docker compose logs --tail=50 mosquitto` non contiene `Unable to open pwfile`. Una
   riga `not authorised` indica un client ancora con la vecchia password.
3. `docker compose logs --tail=20 mqtt-handler` mostra `Connesso al broker MQTT …` e
   `Sottoscritto al topic: beehive/+/data`, non `Connessione fallita con codice: Not authorized`.
4. I gateway passano ancora: `nodi.ultimo_messaggio` si aggiorna solo quando arriva un
   messaggio MQTT, quindi se `SELECT max(ultimo_messaggio) FROM nodi;` continua ad
   avanzare dopo un intervallo di pubblicazione, tutta la catena (gateway → broker →
   handler → database) funziona.

## Sviluppo

Pubblicare una lettura di prova (dall'interno del container del broker, così non
serve installare alcun client):

```bash
set -a; . ./.env; set +a
docker-compose exec -T mosquitto mosquitto_pub \
  -h localhost -u "$MQTT_USER" -P "$MQTT_PASSWORD" \
  -t beehive/NODE001/data \
  -m '{"id_sensore":"SENSOR01","temperatura":34.5,"umidita":65,"peso":42.35}'
```

Osservare tutti i topic in tempo reale — utile per capire se un nodo sta
davvero trasmettendo:

```bash
docker-compose exec mosquitto mosquitto_sub \
  -h localhost -u "$MQTT_USER" -P "$MQTT_PASSWORD" -t 'beehive/#' -v
```

Seguire broker e handler affiancati:

```bash
docker-compose logs -f mosquitto
docker-compose logs -f mqtt-handler
```

Verificare che l'autenticazione sia davvero attiva — questo deve essere
rifiutato:

```bash
docker-compose exec -T mosquitto mosquitto_pub -h localhost -t beehive/X/data -m '{}'
# Error: The connection was refused.
```

Dopo aver modificato `mosquitto.conf`, riavvia e **leggi il log**: una direttiva
sbagliata fa uscire il broker che poi riparte in loop, cosa che
`docker-compose ps` da solo non rende evidente.

```bash
docker-compose up -d --force-recreate mosquitto
docker-compose logs --tail=20 mosquitto
```

## Trappole

- **`max_packet_size` non accetta `0`.** È il sostituto moderno del deprecato
  `message_size_limit 0`, ma passandogli `0` il broker si rifiuta di partire.
  Nessun limite è già il default, quindi la direttiva è semplicemente assente.
- **Nessuna ACL.** Qualunque account autenticato può pubblicare e sottoscrivere
  qualsiasi topic. Con un'unica credenziale condivisa fra i nodi è il design
  attuale; un `acl_file` sarebbe il modo per limitare ogni nodo al proprio topic.
- **L'handler si sottoscrive a `beehive/+/data`** — un solo livello di wildcard.
  Un nodo che pubblica su `beehive/NODE001/sensors/data` si connette senza errori
  e viene ignorato in silenzio. Vedi `MQTT_TOPIC` in `mqtt_handler/config.py`.
- **Le credenziali dei gateway sono condivise.** Tutti i gateway usano lo stesso
  [account dei gateway](#account), quindi un gateway compromesso non può essere
  revocato singolarmente.
- **Il tag dell'immagine è `2.1-alpine`.** La 2.1 non ha un tag semplice, quindi
  Dependabot segue solo la linea `-alpine`. Il tag compare solo in
  `docker-compose.yml`: `just mqtt-passwd` e la CI usano il servizio compose.
- **`unhealthy` è reale.** L'healthcheck legge un messaggio `$SYS` con
  `MQTT_USER`/`MQTT_PASSWORD`, quindi `docker-compose ps` mostra `unhealthy` se il
  broker è giù *oppure* se `passwd` non corrisponde più a `.env`.
- **`mosquitto_passwd -c` non sovrascrive più** un file esistente nella 2.1; la
  ricetta lo cancella prima.
- **Anche `acl_file` è deprecato.** Se arriveranno le ACL (#38), usare il plugin
  acl-file o la dynamic security.

## Collegamenti

- [`mqtt_handler/`](../mqtt_handler/README.it.md) — il subscriber: `payload.py` decodifica, `handler.py` salva, e il formato del payload.
- `docker-compose.yml` — i servizi `mosquitto` e `mqtt-handler`.
- [README](../README.it.md) principale — lo stack nel suo insieme.

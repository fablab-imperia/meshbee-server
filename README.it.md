# 🐝 Meshbee Backend

[![Ultima release](https://img.shields.io/github/v/release/fablab-imperia/meshbee-server?sort=semver)](https://github.com/fablab-imperia/meshbee-server/releases/latest)
[![Qualità del codice](https://sonarcloud.io/api/project_badges/measure?project=fablab-imperia_meshbee-server&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=fablab-imperia_meshbee-server)
[![Copertura dei test](https://sonarcloud.io/api/project_badges/measure?project=fablab-imperia_meshbee-server&metric=coverage)](https://sonarcloud.io/component_measures?id=fablab-imperia_meshbee-server&metric=coverage)
[![Manutenibilità](https://sonarcloud.io/api/project_badges/measure?project=fablab-imperia_meshbee-server&metric=sqale_rating)](https://sonarcloud.io/component_measures?id=fablab-imperia_meshbee-server&metric=sqale_rating)
[![Affidabilità](https://sonarcloud.io/api/project_badges/measure?project=fablab-imperia_meshbee-server&metric=reliability_rating)](https://sonarcloud.io/component_measures?id=fablab-imperia_meshbee-server&metric=reliability_rating)
[![Sicurezza](https://sonarcloud.io/api/project_badges/measure?project=fablab-imperia_meshbee-server&metric=security_rating)](https://sonarcloud.io/component_measures?id=fablab-imperia_meshbee-server&metric=security_rating)

*[English version](README.md)*

Questo è il codice del **backend** del [progetto Meshbee](https://github.com/fablab-imperia/meshbee). Implementa l'API REST FastAPI, l'handler MQTT, il broker Mosquitto e PostgreSQL, tramite Docker Compose.

Le altre parti del progetto Meshbee:

| Repository | Cos'è |
|---|---|
| **[meshbee](https://github.com/fablab-imperia/meshbee)**  | Repo ombrello: documentazione, architettura e contratto MQTT/API versionato. |
| **[meshbee-firmware](https://github.com/fablab-imperia/meshbee-firmware)** | Firmware ESP32 per i nodi sensore e gateway (Meshtastic + MQTT). |
| **[meshbee-server](https://github.com/fablab-imperia/meshbee-server)** (questo) | Backend: API REST FastAPI, handler MQTT, broker Mosquitto e PostgreSQL, tramite Docker Compose. |
| **[meshbee-app](https://github.com/fablab-imperia/meshbee-app)** | App mobile in React Native / Expo — dashboard, grafici e notifiche push. |
| **[meshbee-hardware](https://github.com/fablab-imperia/meshbee-hardware)** | Progettazione hardware: schemi PCB e contenitori stampati in 3D. |

📖 **Documentazione:** <https://fablab-imperia.github.io/meshbee/>

🛠️ **Realizzato da:** [Fablab Imperia APS](https://www.fablabimperia.org)

## Indice

- [Panoramica](#panoramica)
- [Come stanno insieme](#come-stanno-insieme)
- [Requisiti](#requisiti)
- [Installazione](#installazione)
- [Configurazione](#configurazione)
- [Sviluppo](#sviluppo)
- [Produzione](#produzione)
- [Troubleshooting](#troubleshooting)
- [Licenza](#licenza)
- [Versioning e contributi](#versioning-e-contributi)

## Panoramica

La parte server di Meshbee: riceve le letture delle arnie via MQTT, le archivia e le
serve all'app mobile tramite un'API REST.

Cosa fa:

- **Riceve** le letture via MQTT, registrando al volo nodi e arnie sconosciuti.
- **Archivia** in PostgreSQL, con i limiti delle misure verificati due volte —
  nell'applicazione e nello schema.
- **Espone** un'API REST con autenticazione JWT, proprietà delle arnie con ruoli condivisi
  per apiario, ed endpoint
  storici dimensionati per i grafici.
- **Registra** il lavoro dell'apicoltore: ispezioni, trattamenti, raccolte.
- Gira interamente in Docker Compose.

Chi produce le letture e chi le consuma sono documentati nei rispettivi repository —
vedi [Come stanno insieme](#come-stanno-insieme).

## Come stanno insieme

Tutto quello che ha una barra finale è una directory di **questo** repository; i due
capi della catena vivono in repository fratelli.

```
nodi ESP32 ──MQTT──▶ mosquitto/ ──▶ mqtt_handler/ ──┐
                                                    │
                                                    ├──▶ meshbee_core/ ──▶ database/
                                                    │
app mobile ──HTTPS──▶ caddy/ ─────▶ api/ ───────────┘
                                     ▲
browser ──▶ admin/ (servita da api/) ┘
```

| Nel diagramma | Cos'è | Dove vive |
|---|---|---|
| nodi ESP32 | Nodi sensore e gateway. Pubblicano le letture su `beehive/<id_nodo>/data`. | [meshbee-firmware](https://github.com/fablab-imperia/meshbee-firmware) |
| `mosquitto/` | Configurazione e stato del broker MQTT. Immagine standard, nessun codice nostro. | [mosquitto/](mosquitto/README.it.md) |
| `mqtt_handler/` | Si sottoscrive al broker, decodifica il payload, archivia la lettura. | [mqtt_handler/](mqtt_handler/README.it.md) |
| `caddy/` | Reverse proxy che termina l'HTTPS davanti all'API: su `:8443` con un certificato locale in sviluppo (opzionale), con Let's Encrypt in produzione. | [HTTPS locale](#https-locale), [Produzione](#produzione) |
| `api/` | L'API REST FastAPI. L'unico pezzo con cui parla l'app. | [api/](api/README.it.md) |
| `admin/` | La pagina admin statica che l'API serve su `/admin/`, un client delle sue rotte. | [admin/](admin/README.it.md) |
| `meshbee_core/` | La libreria condivisa che entrambi gli entry point importano: schemi, service e tutto l'SQL. | [meshbee_core/](meshbee_core/README.it.md) |
| `database/` | Documentazione dello schema PostgreSQL, che `meshbee_core/models.py` definisce e Alembic applica. | [database/](database/README.it.md) |
| app mobile | Dashboard, grafici e avvisi. Consuma l'API REST. | [meshbee-app](https://github.com/fablab-imperia/meshbee-app) |

Due directory non stanno su quel percorso: [`tests/`](tests/README.it.md), l'unica suite
pytest che copre tutto, e `scripts/`, i job one-shot — `migrate.py` porta lo schema
all'ultima revisione, `seed.py` crea gli account iniziali, `export_openapi.py` ed `export_mqtt_schema.py` rigenerano i due artefatti del
contratto.

> L'architettura dell'**intero** progetto Meshbee, questo repository compreso, è
> documentata su <https://fablab-imperia.github.io/meshbee/architecture/>.

Due fatti spiegano quasi tutta la struttura.

**Due processi, una libreria.** `api` e `mqtt-handler` sono container separati con cicli
di vita separati — riavviare il broker non tocca l'API REST, e l'API non è un client
MQTT. Ma scrivono sullo stesso database, quindi devono essere d'accordo su cosa sia una
lettura valida e su come archiviarla. Quell'accordo è `meshbee_core`: una libreria,
importata da entrambi, mai deployata da sola. `tests/integration/test_ingest_parity.py`
dimostra che i due percorsi producono righe identiche.

**Tre livelli, una direzione.** L'SQL sta in `meshbee_core/repository/`; le decisioni
stanno in `meshbee_core/services/`, che sollevano i propri errori e non sanno nulla di
HTTP; gli entry point validano l'input, chiamano *un solo* service e traducono il
risultato in uno status code o in una riga di log. La logica nuova va in un service,
l'SQL nuovo in un repository, e una rotta nuova è una chiamata sottile a un service che
esiste già. **Se compare dell'SQL in `api/`, `mqtt_handler/` o `scripts/`, è finito nel
posto sbagliato.**

Porte:

| Porta | Servizio | Note |
|---|---|---|
| 8000 | `api` | HTTP. `/admin/`, `/docs`, `/redoc`, `/openapi.json`. |
| 8443 | `caddy` | HTTPS. Solo dopo `just certs`. Si cambia con `HTTPS_PORT`. |
| 1883 | `mosquitto` | MQTT. Autenticazione obbligatoria. |
| 9001 | `mosquitto` | MQTT su WebSocket. Configurata ma non usata. |
| 5432 | `postgres` | Esposta per `psql` e i client grafici. |

Sono le porte di sviluppo. Un'installazione di produzione ne pubblica meno; vedi
[Produzione](#produzione).

## Requisiti

Docker e Docker Compose. Opzionalmente git e
[mkcert](https://github.com/FiloSottile/mkcert) se vuoi l'HTTPS locale.

[just](https://just.systems) esegue le scorciatoie qui sotto (`brew install just`,
`apt install just`, …); `just` da solo le elenca. Ognuna è poche righe nel `justfile`,
quindi senza di esso puoi eseguirle a mano.

## Installazione

```bash
git clone https://github.com/fablab-imperia/meshbee-server.git
cd meshbee-server
cp .env.example .env
```

**1. Compila il `.env`.** Ogni valore è una credenziale e vanno cambiate tutte:

```bash
POSTGRES_PASSWORD=...      # database
JWT_SECRET_KEY=...         # firma dei token — openssl rand -hex 32
MQTT_PASSWORD=...          # broker
ADMIN_PASSWORD=...         # admin@beehive.local, creato dal seed (passo 5)
USER_PASSWORD=...          # utente@test.local, creato dal seed (passo 5)
```

`ADMIN_PASSWORD` e `USER_PASSWORD` sono **obbligatorie e di almeno 8 caratteri**. Se ne
manca una il servizio `seed` si ferma con un errore esplicito, invece di creare un
account amministratore funzionante con password vuota.

**2. Genera il file password del broker.** Il broker gira con `allow_anonymous false`,
quindi **senza questo passo Mosquitto non parte**:

```bash
just mqtt-passwd
```

Rieseguilo come `just mqtt-passwd --force` ogni volta che cambi `MQTT_PASSWORD`: il
file contiene un hash, quindi non segue la variabile. Senza `--force` si rifiuta di
sostituire un file esistente.

**3. (Opzionale) Abilita l'HTTPS.** Richiede mkcert; gira sull'host e tocca il trust
store di sistema:

```bash
just certs
```

Se lo salti, Caddy stampa un avviso ed esce con 0. Il resto dello stack, e l'HTTP su
`:8000`, continuano a funzionare.

**4. Avvia.**

```bash
docker-compose up -d       # oppure: just start
docker-compose ps
```

> **Scorciatoia:** `just setup` esegue in sequenza la copia del `.env`,
> `just mqtt-passwd` (solo se `passwd` non esiste ancora) e l'avvio. Non genera i certificati e non esegue il seed.

**5. Seed (solo al primo avvio).** Il servizio `seed` sta dietro il profilo compose
`seed`, quindi un semplice `up` lo salta. Eseguilo una volta per creare gli account
iniziali e i dati di esempio:

```bash
docker-compose --profile seed up -d seed
```

È idempotente: gli account esistenti mantengono le loro password, e i dati di esempio
entrano solo in un database senza arnie. Saltalo su un'installazione che ha già i suoi
account.

**6. Verifica.**

- HTTP: <http://localhost:8000/docs>
- HTTPS: <https://localhost:8443/docs> (solo dopo `just certs`)
- Pagina admin: <http://localhost:8000/admin/> — accedi con l'account admin
  ([dettagli](admin/README.it.md))

```bash
curl -s localhost:8000/health | python3 -m json.tool
```

> `meshbee-migrate` applica le migrazioni dello schema a ogni avvio e `meshbee-seed` crea
> gli account iniziali quando lo esegui; poi entrambi terminano. Vederli come
> **`Exited (0)` è normale**: sono job one-shot, non servizi andati in crash.

Dopo il seed di un database nuovo trovi i due account qui sopra, un nodo di esempio con due arnie e
qualche lettura. **Cambia quelle password prima di esporre qualsiasi cosa.**

## Configurazione

Tutto sta nel `.env`. Compose passa i valori ai servizi come variabili d'ambiente, che
hanno la precedenza sul file — il `.env` viene letto direttamente solo quando esegui un
processo fuori da Docker.

| Variabile | Usata da | Note |
|---|---|---|
| `POSTGRES_PASSWORD` | postgres, migrate, api, mqtt-handler, seed | Arriva anche come `DB_PASSWORD`. **Applicata solo su un volume nuovo.** |
| `JWT_SECRET_KEY` | api | Firma dei token. Cambiarla invalida tutti i token emessi. |
| `MQTT_USER` | mosquitto, mqtt-handler | Default `beehive`. |
| `MQTT_PASSWORD` | mosquitto, mqtt-handler | Deve corrispondere a `mosquitto/config/passwd`. |
| `ADMIN_PASSWORD` | seed | ≥ 8 caratteri. |
| `USER_PASSWORD` | seed | ≥ 8 caratteri. |
| `HTTPS_PORT` | caddy | Porta host per l'HTTPS. Default `8443`. Solo in sviluppo. |
| `COMPOSE_FILE` | compose | Solo in produzione: `docker-compose.yml:docker-compose.prod.yml`. |
| `MESHBEE_DOMAIN` | caddy, api | Solo in produzione: il nome host pubblico. |
| `ACME_EMAIL` | caddy | Solo in produzione: indirizzo di contatto per Let's Encrypt. |
| `SMTP_*`, `MAIL_FROM`, `PUBLIC_BASE_URL` | api | Email in uscita, opzionale; vedi [sotto](#email-in-uscita). |
| `ERROR_REPORTING_ENABLED`, `ERROR_REPORTER`, `ERROR_REPORTER_ENVIRONMENT`, `ROLLBAR_ACCESS_TOKEN` | api, mqtt-handler, migrate, seed | Segnalazione degli errori, opzionale; vedi [sotto](#segnalazione-degli-errori). |

Le impostazioni sono **divise per servizio**: `CoreSettings` in
`meshbee_core/config.py` tiene i campi del database, e ogni entry point la estende con i
propri — JWT e CORS per l'API, `MQTT_*` per l'handler, le due password iniziali per il
seed. Il README di ogni componente elenca i suoi campi.

**Metti un campo nuovo nella classe più stretta che ne ha bisogno.** Un campo
obbligatorio su `CoreSettings` deve esistere nell'ambiente di *ogni* servizio in
`docker-compose.yml`, altrimenti quel servizio va in crash all'import.

### Email in uscita

L'API può inviare email tramite **qualsiasi server SMTP**: un provider (Resend, Brevo,
Mailgun, SES, …), il server di posta dell'organizzazione o un relay sullo stesso host.
È **spenta finché `SMTP_HOST` non è impostata**, e per un'installazione che la lascia
vuota non cambia nulla. Solo il servizio `api` legge queste variabili; l'handler MQTT
non invia nulla.

| Variabile | Default | Note |
|---|---|---|
| `SMTP_HOST` | non impostata | Non impostata = email disattivata. |
| `SMTP_SECURITY` | `starttls` | `ssl` (TLS implicito, di solito 465), `starttls` (di solito 587) o `none` (solo per un relay locale o Mailpit). |
| `SMTP_PORT` | secondo la sicurezza | Non impostata = 465 / 587 / 25 per `ssl` / `starttls` / `none`. |
| `SMTP_USER` | non impostata | Non impostata = nessun login, per i relay che non lo chiedono. |
| `SMTP_PASSWORD` | non impostata | Obbligatoria con `SMTP_USER`. Mai scritta nei log. |
| `SMTP_TIMEOUT` | `10` | Secondi, per connessione. |
| `MAIL_FROM` | non impostata | Obbligatoria con `SMTP_HOST`, es. `Meshbee <noreply@example.org>`. Usa un indirizzo su un dominio verificato dal provider. |
| `PUBLIC_BASE_URL` | non impostata | Dove si raggiunge l'app, es. `https://meshbee.example.org`. Serve per i link nelle email. |
| `MAIL_CHECK_RECIPIENTS` | `true` | Salta i destinatari il cui dominio non può ricevere posta. `false` solo con Mailpit. |

Con l'email attiva e `PUBLIC_BASE_URL` impostata, gli utenti possono **reimpostare da
soli una password dimenticata** su `/reset-password`, e condividere un apiario invia un
avviso, o un invito a registrarsi su `/invite` per chi non ha ancora un account.
Impostazioni e limiti sono in [`api/`](api/README.it.md#reimpostare-la-password) e
[`api/`](api/README.it.md#inviti).

Una configurazione a metà (un host senza `MAIL_FROM`, un utente senza password) ferma
l'API all'avvio invece di fallire alla prima email. Le route inviano la posta dopo la
risposta, così un server lento non blocca mai una richiesta. Un invio fallito finisce
nel log con la risposta del server, ma mai con la password o il corpo del messaggio.

**Gli indirizzi che non possono ricevere posta vengono saltati.** Prima di connettersi,
il mailer controlla offline il dominio del destinatario: i nomi riservati (`.local`,
`.test`, `.example`, `.invalid`, `.localhost`, `.internal`, `.lan`, `.onion`,
`home.arpa`, `example.com/.net/.org`) e i domini di primo livello assenti dalla
[lista IANA](https://data.iana.org/TLD/tlds-alpha-by-domain.txt) (come `.paponi`) non
ricevono nulla, e il log lo dice. Così la quota del provider e la reputazione del
mittente non si consumano in rimbalzi certi. Non fa interrogazioni DNS, quindi un
errore di battitura sotto un TLD reale (`gmial.com`) parte comunque. Ciò che ha causato
l'email (una richiesta di reset, un invito) resta comunque registrato e conta nei suoi
limiti. Con Mailpit imposta `MAIL_CHECK_RECIPIENTS=false`, così gli indirizzi `.local`
degli utenti del seed ricevono la posta.

**Verifica una configurazione** inviando un messaggio:

```bash
docker-compose up -d api        # rilegge le modifiche al .env
docker-compose exec api python -m scripts.send_test_mail tu@example.org
```

**In locale, senza provider:** [Mailpit](https://mailpit.axllent.org/) intercetta
tutto e lo mostra in una casella web su <http://localhost:8025/>.

```bash
docker-compose --profile mail up -d mailpit
# nel .env:
SMTP_HOST=mailpit
SMTP_PORT=1025
SMTP_SECURITY=none
MAIL_FROM=Meshbee <noreply@meshbee.local>
MAIL_CHECK_RECIPIENTS=false
```

**Esempio: Resend.** È una delle opzioni possibili, scelta qui perché è un inizio facile
per un'installazione piccola. Il piano gratuito permette 3.000 email al mese (al massimo
100 al giorno) e include l'SMTP. Crea un account, aggiungi un dominio di invio (o un
sottodominio come `mail.example.org`) e pubblica i record SPF/DKIM che mostra, poi crea
una API key con il solo permesso di *invio*:

```bash
SMTP_HOST=smtp.resend.com
SMTP_SECURITY=ssl              # porta 465; oppure starttls su 587, e 2465/2587 se quelle sono bloccate
SMTP_USER=resend
SMTP_PASSWORD=re_...           # la API key
MAIL_FROM=Meshbee <noreply@mail.example.org>
```

### Segnalazione degli errori

Ogni servizio può segnalare le eccezioni **inattese** a un servizio di tracciamento
degli errori, che le raggruppa e avvisa i manutentori (email, Slack, …) con lo stack
trace. Il codice chiama un'unica interfaccia indipendente dal fornitore
(`meshbee_core/reporting/`). Il fornitore è un backend scelto per nome. Quello incluso è
**Rollbar**.

| Variabile | Default | Note |
|---|---|---|
| `ERROR_REPORTING_ENABLED` | `false`; `true` con il livello di produzione | L'interruttore di questo ambiente. Con `false` non si invia nulla, anche se un fornitore è configurato, così sviluppo e test possono tenere lo stesso `.env`. |
| `ERROR_REPORTER` | non impostata | Il backend: `rollbar`. Se non è impostata non si invia nulla, con un avviso nel log se l'interruttore è acceso. |
| `ERROR_REPORTER_ENVIRONMENT` | `development`; `production` con il livello di produzione | L'etichetta di ogni segnalazione. |
| `ROLLBAR_ACCESS_TOKEN` | non impostata | Obbligatoria con `ERROR_REPORTER=rollbar`: il token `post_server_item` di un progetto. |

Tutte e quattro arrivano ad `api`, `mqtt-handler`, `migrate` e `seed`. All'avvio ogni
servizio scrive `Error reporting: …` nel log. Un backend sconosciuto o un token mancante
fermano subito il servizio, invece di lasciarlo girare senza le segnalazioni che gli
sono state chieste.

**Cosa viene segnalato:**

- un 500 dell'API, e un 503 quando l'API non raggiunge il suo database;
- una lettura che l'handler MQTT non è riuscito a salvare;
- un crash del ciclo dell'handler;
- una migrazione o un seed falliti;
- qualunque altra cosa registrata nel log con un traceback.

Una segnalazione porta la release (`code_version`), il servizio e la route o il topic
MQTT. Nell'API porta anche l'**id** dell'utente.

**Cosa non viene segnalato:**

- le risposte 4xx: non trovato, conflitto, validazione, autenticazione;
- le letture rifiutate o malformate;
- le righe di errore registrate senza traceback, come l'health check.

**Rollbar, passo per passo:**

1. Crea un progetto su <https://rollbar.com>. Il piano gratuito ha 5.000 occorrenze al
   mese e utenti illimitati.
2. In *Project Settings → Project Access Tokens*, copia il token `post_server_item`.
3. Nel `.env`:
   ```bash
   ERROR_REPORTING_ENABLED=true
   ERROR_REPORTER=rollbar
   ROLLBAR_ACCESS_TOKEN=...
   ```
4. Esegui `docker compose up -d`, così ogni servizio legge le impostazioni.
5. In *Settings → Notifications*, scegli dove arrivano gli avvisi (email, Slack,
   Discord, …). Rollbar avvisa per gli errori **nuovi** e **riattivati**, non a ogni
   ripetizione.
6. Imposta un limite di frequenza per progetto. Altrimenti un guasto del database, che
   fa fallire ogni messaggio, può esaurire la quota del mese.

**Privacy.** Le segnalazioni lasciano il server per una terza parte. Prima di attivarle,
verifica dove il fornitore conserva i dati e il suo DPA: gli utenti di Meshbee sono
nell'UE. Cosa una segnalazione lascia fuori:

- gli indirizzi email: l'utente è indicato per id;
- la richiesta: niente header, corpo o IP del client;
- le variabili locali dei frame, che Rollbar raccoglie per default;
- il testo dei messaggi di log.

Le chiavi di contesto che sembrano sensibili (password, token, secret, authorization,
cookie, email, DSN) vengono oscurate prima dell'invio.

**Un altro fornitore** è un modulo con una funzione
`build(environment, code_version, service)` che restituisce un oggetto con
`report(exc, context, person_id)` e `flush(timeout)`. Registralo nel gruppo di entry
point `meshbee.error_reporters` nel `pyproject.toml` di un qualunque pacchetto
installato, poi imposta `ERROR_REPORTER` al suo nome. Ogni SDK è un extra opzionale,
così un'installazione porta solo quello del proprio fornitore
(`pip install -e ".[rollbar]"`). Le immagini fissano `rollbar` nel loro
`requirements.txt`.

## Sviluppo

Il container `api` esegue uvicorn con `--reload` e `api/`, `admin/`, `meshbee_core/` e
`tests/` sono montati in bind, quindi basta modificare un file. **L'handler MQTT non ha hot
reload** e va riavviato:

```bash
docker-compose logs -f                       # tutto
docker-compose logs -f api
docker-compose restart mqtt-handler          # dopo ogni modifica lì
docker-compose exec postgres psql -U beehive_user -d beehive_iot
```

**I test** girano nel container, sempre — `config.py` costruisce le `Settings`
all'import, quindi sull'host fallisce già la collection:

```bash
docker-compose --profile test up -d postgres-test    # una volta per avvio della macchina
docker-compose exec api pytest                       # just test
docker-compose exec api pytest -m "not integration"  # senza database
```

Vedi [`tests/README.it.md`](tests/README.it.md) per i due livelli, le fixture e dove va
un test nuovo.

**Lint e formattazione** con [Ruff](https://docs.astral.sh/ruff/), anche questi nel
container (configurazione in `ruff.toml`, versione fissata in `api/requirements-dev.txt`):

```bash
docker-compose exec api ruff check .          # lint (just lint esegue entrambi i controlli)
docker-compose exec api ruff format --check . # formattazione
docker-compose exec api ruff check --fix .    # applica le correzioni sicure (just format)
docker-compose exec api ruff format .         # riformatta
```

Le nuove revisioni Alembic passano da Ruff appena generate (`alembic.ini`).

Ruff esegue anche le sue **regole di sicurezza** (`S`, da bandit), il controllo locale
più vicino al security rating di SonarQube Cloud. Una segnalazione innocua riceve un
`# noqa: Sxxx` sulla riga, con il motivo; i test e le revisioni delle migrazioni saltano
le regole pensate solo per il codice di produzione (`ruff.toml`).

**Vulnerabilità note nelle dipendenze:** `just audit` esegue
[pip-audit](https://pypi.org/project/pip-audit/) nell'immagine dell'api, che contiene
tutte le dipendenze.

**Tutta la CI in un colpo**, prima di un push: `just ci` costruisce entrambe le immagini,
controlla il livello compose di produzione, avvia `postgres-test`, poi esegue Ruff,
l'intera suite e pip-audit in un container `api` usa e getta. Lo stack non deve essere avviato, e il
database di sviluppo non viene toccato.

**Dopo aver cambiato una rotta, uno schema o la forma del payload**, rigenera gli
artefatti del contratto committati:

```bash
docker-compose exec api python -m scripts.export_openapi
docker-compose exec api python -m scripts.export_mqtt_schema
just contract                                                   # entrambi in un colpo
```

`api/openapi.json` e `mqtt_handler/mqtt-payload.schema.json` sono quelli che
referenziano il
[contratto](https://github.com/fablab-imperia/meshbee/blob/main/docs/contract/index.md)
del repo ombrello e l'app mobile. Non li rigenera niente in automatico; `pytest`
fallisce se lo schema MQTT è vecchio, ma `openapi.json` non lo controlla nessuno. Un
endpoint nuovo richiede anche una riga nella tabella di autorizzazione in
`tests/integration/api/test_main_authz.py`.

**Pubblica una lettura di prova** senza installare nessun client:

```bash
set -a; . ./.env; set +a
docker-compose exec -T mosquitto mosquitto_pub \
  -h localhost -u "$MQTT_USER" -P "$MQTT_PASSWORD" \
  -t beehive/NODE001/data \
  -m '{"id_sensore":"SENSOR01","temperatura":34.5,"umidita":65,"peso":42.35}'
```

**Backup:**

```bash
just db-backup                                          # → backups/backup_<timestamp>.sql
just db-restore backups/backup_20260805_120000.sql
```

**Spegnere:** `docker-compose stop` mette in pausa; `docker-compose down`
rimuove i container e **mantiene i dati**; `just clean-all` esegue
`down -v` e **distrugge il database**.

### HTTPS locale

In `caddy/` c'è un reverse proxy Caddy che termina il TLS su `:8443` e inoltra a
`api:8000`, con un certificato emesso da
[mkcert](https://github.com/FiloSottile/mkcert) e considerato attendibile dalla tua
macchina. Serve a sviluppare l'app mobile contro `https://` senza avvisi sul
certificato.

`just certs` gira sull'**host** (mkcert installa una CA locale nel trust store) e scrive
in `caddy/certs/`, che è gitignorato. Senza quei file Caddy stampa come crearli ed esce
con 0, così lo stack parte lo stesso.

## Produzione

`docker-compose.yml` è la configurazione di sviluppo. `docker-compose.prod.yml` è lo
strato che un server aggiunge sopra. Selezionali entrambi una volta nel `.env` del
server, insieme al nome host pubblico, e i normali comandi `docker compose` li usano:

```bash
COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
MESHBEE_DOMAIN=meshbee.example.org     # deve già puntare al server
ACME_EMAIL=admin@example.org           # contatto per Let's Encrypt
```

Cosa cambia lo strato:

- **HTTPS con un certificato vero.** Caddy (`caddy/Caddyfile.prod`) ottiene e rinnova
  un certificato Let's Encrypt per `MESHBEE_DOMAIN`. `http://` su quel nome viene
  rediretto a `https://`. I certificati stanno nel volume `caddy_data`.
- **Sono pubblicati solo Caddy e MQTT:** 80, 443, 8000 e 1883. Postgres, il listener
  WebSocket e l'API stessa sono raggiungibili solo dentro la rete di compose. Le porte
  80 e 443 devono essere aperte nel firewall del server; la 80 serve per la verifica
  del certificato.
- **L'HTTP in chiaro resta disponibile, per IP sulla :80 e sulla :8000.** I client
  configurati prima che esistesse il dominio continuano a funzionare mentre passano a
  `https://`. Chiudile quando nessuno le usa più.
- **Gira il codice delle immagini.** Niente `--reload` e niente bind mount del codice: una
  modifica arriva sul server solo con una ricompilazione (`docker compose build`).
- **Le foto delle arnie caricate stanno in `./storage`,** l'unica directory che il
  container `api` monta. Il database le registra soltanto, quindi **fai il backup di
  `./storage` insieme al database**: un database ripristinato senza di essa ha foto che
  rispondono 404. Caddy rifiuta i corpi delle richieste oltre 6 MB.
- **Il CORS è limitato a `https://MESHBEE_DOMAIN`,** e i log dei container ruotano
  (3 × 10 MB per servizio).

**Anche in produzione l'email è opzionale.** Il livello non cambia nulla al riguardo:
le impostazioni `SMTP_*` arrivano all'API dal `.env` come in sviluppo (vedi
[Email in uscita](#email-in-uscita)). Per attivarla, impostale insieme a
`PUBLIC_BASE_URL=https://MESHBEE_DOMAIN`. I link di reset e di invito puntano lì, quindi
deve essere il nome pubblico in HTTPS, mai un IP o un indirizzo in HTTP semplice.
Esegui `docker compose run --rm api python -m scripts.send_test_mail tu@example.org`
per verificarla prima di farci affidamento.

**La segnalazione degli errori è accesa dal livello**: imposta
`ERROR_REPORTING_ENABLED=true` e `ERROR_REPORTER_ENVIRONMENT=production`. Non si invia
nulla finché il `.env` non indica anche un fornitore e il suo token (vedi
[Segnalazione degli errori](#segnalazione-degli-errori)). Imposta
`ERROR_REPORTING_ENABLED=false` nel `.env` per tenerla spenta.

In entrambe le configurazioni l'API prende l'indirizzo del client dall'`X-Forwarded-For`
di Caddy (`FORWARDED_ALLOW_IPS: "*"`), quindi l'IP registrato da un login è quello
dell'utente, non quello di Caddy. Caddy ignora un `X-Forwarded-For` inviato dal client,
quindi l'indirizzo non si può falsificare passando da lì. Se un giorno si mette un load
balancer davanti a Caddy, va configurato il `trusted_proxies` di Caddy, altrimenti ogni
utente avrà l'indirizzo del balancer.

Controlla la configurazione risultante prima di avviarla:

```bash
docker compose config --format json | python3 -c "import json,sys; c=json.load(sys.stdin)['services']; [print(s, [p.get('published') for p in c[s].get('ports', [])]) for s in c]"
```

## Troubleshooting

**Mosquitto non parte / si riavvia in loop.** Quasi sempre manca il file password — è
gitignorato, quindi un clone nuovo non ce l'ha mai. Esegui `just mqtt-passwd`, poi
`docker-compose logs mosquitto`. Stessa cosa se hai cambiato `MQTT_PASSWORD` senza
rigenerarlo con `just mqtt-passwd --force` (`docker-compose ps` lo mostra allora `unhealthy`). Su un server Linux,
`Unable to open pwfile` significa che `passwd` non appartiene all'uid 1883: vedi
[`mosquitto/`](mosquitto/README.it.md#setup).

**`api` e `mqtt-handler` non partono mai; `meshbee-migrate` è uscito con 1.** Leggi
`docker-compose logs migrate`. "no alembic_version" indica un database creato prima di
Alembic: marcalo una volta, come descritto in
[`database/README.it.md`](database/README.it.md#installazioni-esistenti).

**Una modifica alla password non ha avuto effetto.** `POSTGRES_PASSWORD` viene applicata
**solo quando la directory dati è vuota**, e `pgdata` sopravvive a
`docker-compose down`, alle ricostruzioni e ai riavvii. O `docker-compose down -v` (che
**distrugge tutte le letture**) oppure cambiala dentro PostgreSQL. Le modifiche allo
schema sono un'altra cosa: passano da una migrazione — vedi
[`database/README.it.md`](database/README.it.md#cambiare-lo-schema).

**`meshbee-migrate` o `meshbee-seed` risulta `Exited (0)`.** È normale: sono job one-shot.

**`seed` esce con 1 e "Configurazione non valida".** `ADMIN_PASSWORD` o
`USER_PASSWORD` manca o è più corta di 8 caratteri. Correggi il `.env`, poi
`docker-compose --profile seed up -d seed`.

**Le letture non arrivano mai.** Nell'ordine: il broker è su
(`docker-compose logs mosquitto`); l'handler è connesso e autenticato
(`docker-compose logs -f mqtt-handler`); il nodo pubblica su `beehive/<id>/data` e non
su un topic più profondo — la sottoscrizione è `beehive/+/data`, che copre esattamente
un livello. Poi controlla il payload rispetto a
[`mqtt_handler/README.it.md`](mqtt_handler/README.it.md#payload): una misura fuori
range viene archiviata come null e loggata come warning; un messaggio viene scartato
(`Lettura scartata`) solo quando la sua arnia non si può determinare o il payload stesso
non è utilizzabile.

**Le modifiche in `mqtt_handler/` non hanno effetto.** Non c'è hot reload:
`docker-compose restart mqtt-handler`.

**Tutto il livello di integrazione non riesce a connettersi.** `postgres-test` sta
dietro un profilo compose e non parte con un semplice `up`:
`docker-compose --profile test up -d postgres-test`.

**Caricare una foto risponde 500; il log di `api` dice che `STORAGE_DIR` non è scrivibile.**
L'API gira come uid 1000 e scrive in `./storage`. La directory arriva con il checkout, ma
se è stata rimossa Docker la ricrea di proprietà di root. Su Linux:
`sudo chown 1000:1000 storage`.

**`/health` risponde `unhealthy`.** L'API è su ma il database non è raggiungibile. Il
motivo sta in `docker-compose logs api`, non nel corpo: l'endpoint è pubblico e l'errore
nomina host e utente del database. `/health` risponde volutamente 200 in entrambi i
casi, quindi il monitoraggio deve leggere il corpo.

## Licenza

Distribuito con licenza **AGPL-3.0**. Vedi [LICENSE](LICENSE).

## Versioning e contributi

Le release seguono il versionamento semantico; il tag dell'
[ultima release](https://github.com/fablab-imperia/meshbee-server/releases/latest) è
quello da deployare. La compatibilità fra i repository del progetto è tracciata nel repo
ombrello:
[matrice di compatibilità](https://fablab-imperia.github.io/meshbee/contract/compatibility/).

Le release le crea [release-please](https://github.com/googleapis/release-please)
(`.github/workflows/release-please.yml`). A ogni push su `main` apre o aggiorna una
**PR di release** che sceglie la versione successiva dai tipi di commit — `fix:` →
patch, `feat:` → minor, `!` o `BREAKING CHANGE:` → major — e la scrive in
`API_VERSION` in `api/config.py`, in `info.version` in `api/openapi.json`, nella
versione di `pyproject.toml` e in una nuova voce di `CHANGELOG.md`. Il merge di quella
PR crea il tag (`1.3.0`, senza `v`) e la release su GitHub. Quindi:

- **Non aggiornare la versione né creare tag a mano.** Fai il merge della PR di release
  quando vuoi pubblicare.
- **Fai lo squash-merge delle PR**, così il titolo della PR diventa l'unico commit che
  release-please legge. Un merge commit normale viene ignorato, e un titolo che non è
  un Conventional Commit resta fuori dal changelog.
- **Per scegliere tu la versione**, metti `Release-As: 2.0.0` nel corpo di un commit.

Ogni pull request esegue cinque controlli, che devono passare tutti prima del merge:

- **`ci / test`**: l'intera suite di test su un PostgreSQL usa e getta
  ([dettagli](tests/README.it.md#esecuzione)). Comprende i controlli che
  `api/openapi.json` e `mqtt_handler/mqtt-payload.schema.json` committati
  corrispondano al codice.
- **`ci / lint`**: `ruff check` e `ruff format --check` non segnalano nulla.
- **`ci / audit`**: pip-audit non trova vulnerabilità note nelle dipendenze fissate.
  Un nuovo avviso può far fallire una PR che non ha cambiato nulla: aggiorna il
  pacchetto indicato. Se non c'è una correzione e non ci riguarda, aggiungi
  `--ignore-vuln <ID>` alla chiamata di pip-audit sia in `.github/workflows/ci.yml` sia
  nel `justfile`, con il motivo.
- **`ci / images`**: entrambe le immagini Docker si costruiscono ancora.
- **`pr-title`**: il titolo della PR è un Conventional Commit, perché diventa il
  commit squashato che release-please legge.

Dependabot (`.github/dependabot.yml`) apre ogni settimana PR per i pacchetti Python,
le immagini di Compose e le GitHub Actions fissate a un commit. L'immagine Python di
base dei Dockerfile si aggiorna a mano: il workflow settimanale `base-images` apre una
issue, con una checklist, quando esce un `python:X.Y-slim` più recente.

I contributi sono benvenuti — vedi il
[CONTRIBUTING](https://github.com/fablab-imperia/.github/blob/main/CONTRIBUTING.md)
dell'organizzazione. I commit seguono i
[Conventional Commits](https://www.conventionalcommits.org/). La documentazione è
bilingue: l'inglese è la versione canonica (`README.md`), l'italiano è la traduzione
(`README.it.md`), e le due si mantengono allineate.

## Supporto

Apri una [issue](https://github.com/fablab-imperia/meshbee-server/issues), oppure scrivi
a [Fablab Imperia APS](https://www.fablabimperia.org).

# `meshbee_core/` — libreria condivisa

*[English version](README.md)*

**Una libreria, non un servizio.** Non ha un `main`, non ha una porta e non ha un
container suo. Entrambi gli entry point — [`api/`](../api/README.it.md) e
[`mqtt_handler/`](../mqtt_handler/README.it.md) — e gli script in `scripts/` la
importano, ed è tutto il punto: una lettura arrivata via MQTT e una inviata all'API REST
passano per la *stessa* validazione e la *stessa* INSERT.

Viene installata in entrambe le immagini con `pip install -e .` a partire da
`pyproject.toml` (nome di distribuzione `meshbee-core`), ed è per questo che entrambi i
Dockerfile hanno come contesto di build la root del repo e non la propria directory.

```
api/  ──┐
        ├──▶ meshbee_core ──▶ PostgreSQL
mqtt_handler/ ──┘
scripts/ ───────┘
```

## Contenuto

| Percorso | Cos'è |
|---|---|
| `config.py` | `CoreSettings` — i campi del database e l'interruttore della segnalazione degli errori, che servono a ogni processo. |
| `db.py` | L'engine SQLAlchemy, `get_session()` e `integrity_errors()`. |
| `limits.py` | Ogni limite e insieme di valori, dichiarato una volta sola. Letto da `models.py` e da `mqtt_handler/contract.py`. |
| `paging.py` | `Paging` (quale finestra di un elenco, e se contarlo) e `Page` (le sue righe, e il totale). |
| `models.py` | Il modello dei dati, dichiarato una volta sola: ogni tabella e le sue forme API (`XBase`, `XCreate`, `XUpdate`, `XResponse`) come un'unica famiglia SQLModel, più i modelli solo-API (login, token, serie, messaggi). La fonte da cui migra Alembic. |
| `migrations/` | Alembic: `env.py`, `upgrade()` e le revisioni. Vedi [`database/`](../database/README.it.md#cambiare-lo-schema). |
| `security.py` | Hashing e verifica delle password, hashing dei token e `new_token()` per i link inviati per email. Senza framework. |
| `errors.py` | `NotFound`, `Conflict`, `InvalidData`, `Unavailable` — il vocabolario che sollevano i service. |
| `mail.py` | Email in uscita tramite qualsiasi server SMTP (`SmtpConfig`, `Mailer`). Solo libreria standard; ogni errore diventa `Unavailable`. L'API costruisce la configurazione dalle proprie impostazioni. Salta i destinatari su domini riservati o TLD sconosciuti (`is_deliverable_domain`). |
| `data/` | `tlds-alpha-by-domain.txt`, la lista IANA dei domini di primo livello, letta da `mail.py`. Copia identica, datata nella prima riga; si aggiorna con `curl -o meshbee_core/data/tlds-alpha-by-domain.txt https://data.iana.org/TLD/tlds-alpha-by-domain.txt`. |
| `emails.py` | Il testo di ogni email che il server invia, come oggetto e corpo. Semplici stringhe in italiano. |
| `reporting/` | Segnalazione degli errori indipendente dal fornitore: `setup_reporting()`, `report_exception()`, un ponte verso il logging e i backend (`rollbar.py`), trovati tramite entry point. Infrastruttura, come `mail.py`. La chiamano gli entry point; service e repository mai. Vedi [Segnalazione degli errori](../README.it.md#segnalazione-degli-errori). |
| `storage.py` | Dove stanno i file caricati: il protocollo `Storage`, `LocalStorage` (una directory) e gli hook che legano un file alla transazione che lo registra. Vedi [File salvati](#file-salvati). |
| `images.py` | `process_photo`: un'immagine caricata, decodificata, raddrizzata, ridotta e ricodificata in WebP senza metadati (Pillow). Ogni errore diventa `InvalidData`. |
| `repository/` | SQL. Un modulo per tabella. |
| `services/` | Decisioni di dominio. Un modulo per area. |

### `repository/` — tabelle e query, nient'altro

| Modulo | Copre |
|---|---|
| `utenti.py` | `utenti`. `get_credentials_by_email` è l'unica proiezione che include `password_hash`. |
| `nodi.py` | `nodi`, compreso `register_if_absent` per il percorso di ingest e `set_proprietario`. |
| `arnie.py` | `arnie`, e `STATO`: ogni arnia con il nome del nodo, il suo apiario e l'ultima lettura; `with_accesso` aggiunge cosa può farci un dato utente. `update` usa un sentinella `UNSET` così `attiva` viene toccata solo se passata esplicitamente. |
| `apiari.py` | `apiari`: quelli di un utente e quelli condivisi con lui, e quante arnie attive ne contiene uno. |
| `letture.py` | `letture`. `insert` è l'unica INSERT a cui arrivano entrambi gli entry point; `series` mette in whitelist il nome della colonna. |
| `attivita.py` | `log_attivita`, con update e delete limitati al proprietario. |
| `accessi.py` | `utenti_apiari` — le condivisioni — e l'accesso di un utente (`owner`, un ruolo, o nessuno) a un apiario o a un'arnia. |
| `inviti.py` | `inviti_apiari`: condivisioni in attesa verso email senza account (#40). `take_for_email` le cancella e le restituisce in un'unica istruzione. |
| `sessioni.py` | `token_sessione`: i refresh token, cercati per il loro SHA-256. |
| `token_monouso.py` | `token_monouso`: i token monouso inviati per email. `spend` è un unico UPDATE condizionale, così un token non si usa due volte nemmeno in concorrenza. |
| `allegati.py` | `allegati`: i record dei file salvati. |

### `services/` — decisioni

| Modulo | Copre |
|---|---|
| `auth.py` | Autenticazione, e autorizzazione: `ROLE_ACTIONS`, cosa consente ogni ruolo, e `can_on_arnia` / `can_on_apiario`. |
| `utenti.py` | Ciclo di vita degli account, incluso il rifiuto di disattivare se stessi; ogni nuovo account riceve il suo apiario `Default`. |
| `nodi.py` | I nodi, e l'assegnazione di uno a un proprietario — le sue arnie lo seguono. |
| `arnie.py` | Le arnie: quali vede un utente, dove finisce una nuova, lo spostamento tra gli apiari del suo proprietario, e la loro foto. |
| `allegati.py` | I file salvati, a qualunque cosa appartengano: elaborare e salvare un'immagine, rimuoverne una, trovarne il file. |
| `apiari.py` | Gli apiari: il `Default` di ogni utente, e le regole per eliminarne uno. |
| `letture.py` | Le letture, la finestra di default di un anno, la validazione dei limiti. |
| `attivita.py` | Il log attività. |
| `accessi.py` | La condivisione di un apiario: concedere, cambiare e revocare i ruoli; gli inviti in attesa per email senza account, e la loro trasformazione in condivisioni quando l'account compare (#40). |
| `ingest.py` | Il percorso MQTT: registra il nodo, risolve o crea l'arnia, archivia la lettura. |
| `invitations.py` | Inviti agli apiari via email (#55): il token di invito alla condivisione, il reinvio, il limite per mittente e l'accettazione (che crea l'account). |
| `password_reset.py` | Reimpostare la password via email: chi riceve un token, il limite per account, il suo consumo. Restituisce il token; l'email la invia il chiamante. |

## Regole dei livelli

La stratificazione è il motivo per cui questo package esiste, e vale la pena dirla
chiaramente:

- **`repository/` = tabelle e query**, scritte sui modelli di `models.py`. Nessuna
  decisione, nessuna validazione, nessun errore oltre a quelli del database. Ogni
  funzione prende una `session` come primo argomento, fa flush di ciò che scrive e
  restituisce dizionari semplici — mai un'istanza di modello legata alla sessione. Una
  funzione di elenco prende un `Paging` e ne restituisce una `Page`, tramite
  `repository.fetch_page`; il suo ORDER BY termina su una colonna unica, così le pagine
  non ripetono né saltano righe.
- **`services/` = decisioni di Meshbee.** Chiamano il repository e sollevano
  `errors.NotFound` / `Conflict` / `InvalidData`. **Mai `HTTPException`** — un service
  non sa di essere chiamato via HTTP, e lo stesso codice lo chiama l'handler MQTT.
- **Entry point e script** validano l'input, chiamano *un solo* service e traducono il
  risultato in quello che il loro protocollo prevede (uno status code, una riga di log).

Quindi: la logica nuova va in un service; l'SQL nuovo in un repository; una rotta nuova o
un topic nuovo sono una chiamata sottile a un service che esiste già. **Se compare
dell'SQL in `api/`, `mqtt_handler/` o `scripts/`, è finito nel posto sbagliato.**

## Ciclo di vita della sessione

**La transazione è del chiamante.** Service e repository ricevono una sessione e non ne
aprono mai una.

```python
with get_session() as session:  # un blocco == una transazione
    utenti_service.create_utente(session, user)
```

`get_session()` apre una sessione SQLModel sull'engine condiviso e in uscita fa
**commit se l'uscita è pulita, rollback e rilancio in caso di eccezione**, restituendo
sempre la connessione al pool.

Un service che ha bisogno che la violazione di un vincolo *significhi* qualcosa
racchiude la scrittura in `integrity_errors()`, indicando l'errore di dominio per ogni
tipo:

```python
with integrity_errors(unique=Conflict("Email già registrata")):
    utenti.update(session, id_utente, updates)
```

Le violazioni non mappate — un CHECK, per esempio — si propagano invariate. I service
non importano mai il driver.

Due conseguenze da tenere a mente:

- **Più chiamate a service dentro un blocco sono un'unica unità atomica.** È il
  meccanismo da usare quando due scritture devono avvenire entrambe o nessuna.
- **Uscire in silenzio invece di sollevare un'eccezione fa commit di una scrittura
  parziale.** È per questo che `ingest.register_node_and_resolve_arnia` solleva
  `NotFound` invece di restituire `None` — un return silenzioso avrebbe reso permanente
  la registrazione del nodo appena fatta.

Il pool viene aperto da ogni processo all'avvio con la propria dimensione:
`init_db_pool(settings, maxconn=...)` — 20 per l'API, 10 per l'handler, 2 per il seed.
Il pool è il `QueuePool` di SQLAlchemy, che è thread-safe: le rotte dell'API sono `def`
semplici e girano nel threadpool di FastAPI. La libreria non sceglie mai la propria configurazione: le impostazioni le riceve sempre
dall'esterno.

### File salvati

Un file non fa parte di nessuna transazione, quindi i service lo legano alla sessione
che lo registra (`storage.py`):

- **un file nuovo** si scrive prima della sua riga, e `discard_on_rollback` lo rimuove se
  la transazione fa rollback;
- **un file sostituito o eliminato** resta finché la transazione non ha fatto commit, e
  `delete_after_commit` lo rimuove allora.

Una richiesta fallita quindi non lascia mai una riga che punta a un file mancante. Un
crash tra il commit e la cancellazione può lasciare un file senza riga: spazio sprecato,
mai una foto rotta. Le chiavi sono nuove a ogni caricamento (`arnie/<id>/<uuid>.webp`),
quindi un file non viene mai sovrascritto mentre un client potrebbe leggerlo.

`allegati` non dice a cosa appartiene un file. Il proprietario lo indica con una propria
chiave esterna (`arnie.id_foto`, `ON DELETE SET NULL`). Il prossimo tipo di allegato, per
esempio una foto del profilo, è un'altra colonna così più qualche riga nel suo service
attorno a `services/allegati.py`. La directory dello storage la sceglie il chiamante:
l'API passa uno `Storage` costruito da `STORAGE_DIR`.

## Configurazione

`CoreSettings` contiene **solo** ciò che serve a ogni processo: il database, e la
segnalazione degli errori, perché ogni processo segnala. I campi della segnalazione sono
tutti opzionali:

| Variabile | Tipo | Default |
|---|---|---|
| `DB_HOST` | str | `localhost` (da compose: `postgres`) |
| `DB_PORT` | int | `5432` |
| `DB_NAME` | str | `beehive_iot` |
| `DB_USER` | str | `beehive_user` |
| `DB_PASSWORD` | secret | **obbligatoria** |
| `ERROR_REPORTING_ENABLED` | bool | `false` |
| `ERROR_REPORTER` | str | non impostata |
| `ERROR_REPORTER_ENVIRONMENT` | str | `development` |

Le impostazioni proprie di un backend (`ROLLBAR_ACCESS_TOKEN`) stanno nel suo modulo, e
si leggono solo quando è selezionato, così aggiungere un fornitore non tocca mai
`CoreSettings`.

Ogni entry point la estende con i propri extra: `api/config.py` aggiunge i campi JWT e
CORS, `mqtt_handler/config.py` i campi `MQTT_*`, `scripts/seed.py` le due password
iniziali.

**Metti un campo nuovo nella classe più stretta che ne ha bisogno.** Un campo
obbligatorio aggiunto a `CoreSettings` deve essere presente nell'ambiente di *ogni*
servizio in `docker-compose.yml`, altrimenti quel servizio va in crash all'import — al
container `seed`, per esempio, non viene mai data `JWT_SECRET_KEY` perché non se ne fa
niente.

I segreti sono `SecretStr`, così non finiscono in una riga di log o in un traceback; si
leggono con `.get_secret_value()`. `get_core_settings()` è `lru_cache`ata — la suite di
test svuota quella cache fra un test e l'altro, ed è quello che rende le impostazioni
testabili.

## Validazione

I limiti sono validati dai modelli in `models.py`, con i valori di `limits.py`:

| Campo | Intervallo | Dove altro |
|---|---|---|
| `temperatura` | da −50 a 100 °C | CHECK `valid_temperatura`, contratto MQTT |
| `umidita` | da 0 a 100 % | CHECK `valid_umidita`, contratto MQTT |
| `peso` | ≥ 0 kg | CHECK `valid_peso`, contratto MQTT |
| `latitudine` | da −90 a 90 | CHECK `apiari_valid_latitudine` |
| `longitudine` | da −180 a 180 | CHECK `apiari_valid_longitudine` |
| password | minimo 8 caratteri, massimo **72 byte** | — |
| `ruolo` | `user`, `admin` | CHECK su `utenti.ruolo` |
| ruoli sugli apiari | `viewer`, `collaborator`, `manager` | CHECK su `utenti_apiari.ruolo` |
| `tipo_attivita` | 8 valori | CHECK su `log_attivita.tipo_attivita` |

**Ogni limite e insieme di valori è dichiarato una volta sola, in `limits.py`.** I
validatori sulle forme API, i vincoli CHECK sulle tabelle (entrambi in `models.py`) e le parole chiave JSON Schema in
`mqtt_handler/contract.py` leggono tutti le stesse costanti, quindi cambiare un numero
cambia tutti e tre — e il database segue con una migrazione (l'autogenerate non vede i
CHECK; vedi [`database/`](../database/README.it.md#cambiare-lo-schema)).
`tests/integration/core/test_schemas.py` verifica ancora contro un database reale che un
valore rifiutato qui sia rifiutato anche lì.

Altre due note sulla validazione:

- **`UserLogin.email` viene normalizzata ma non verificata nel formato.** Un'email
  malformata al login deve produrre un **401**, non un 422 — un errore di validazione
  direbbe a un attaccante quale dei due campi era sbagliato. `UserBase.email` (creazione
  di un account) *viene* verificata.
- **Il limite della password è di 72 byte, non 72 caratteri.** È di bcrypt, non nostro:
  tronca in silenzio oltre i 72 byte, quindi una password più lunga avrebbe caratteri che
  non fanno differenza. In UTF-8 un'emoji ne costa quattro.

## Sicurezza

`security.py` è volutamente minimo e non dipende da niente: bcrypt a **cost 12**,
`get_password_hash` e `verify_password`. La verifica restituisce `False` per *qualsiasi*
eccezione (un hash malformato nel database è un login fallito, non un 500).

Lo usano sia l'API sia `scripts/seed.py`, ed è per questo che un account creato dal seed
e uno creato dall'API admin sono indistinguibili.

## Sviluppo

Il package è montato in bind in ogni container, quindi una modifica è immediata per
l'API (uvicorn `--reload`) e richiede un riavvio per l'handler.

```bash
docker-compose exec api pytest tests/unit/core tests/integration/core
```

I test rispecchiano la struttura del sorgente: `meshbee_core/config.py` →
`tests/unit/core/test_config.py`. **Tutto ciò la cui sostanza è SQL va in
`tests/integration/`** — una sessione finta dimostra soltanto che abbiamo costruito
un'istruzione, non che l'istruzione sia giusta. Vedi [`tests/`](../tests/README.it.md).

## Trappole

- **Aggiungere un campo obbligatorio a `CoreSettings` può rompere servizi che non lo
  usano.** Vince la classe più stretta.
- **`nodi.ultimo_messaggio` la imposta solo `services/ingest.py`.** Significa "ultimo
  messaggio MQTT ricevuto", in ora del server; una lettura inserita in altro modo non
  deve toccarla — vedi [`database/`](../database/README.it.md#niente-viste-niente-trigger).
- **`repository/letture.py::series` mette in whitelist il nome della colonna.** È
  l'unico punto in cui un nome di colonna arriva da chi chiama, quindi viene confrontato
  con `SERIES_FIELDS` e solleva un errore per qualsiasi altra cosa. Non "semplificarlo"
  in una f-string.
- **`arnie.update` usa un sentinella `UNSET`, non `None`.** `None` è un valore
  legittimo da scrivere; il sentinella è il modo per tenere distinto "il chiamante non
  ha detto niente su questa colonna", ed è quello che impedisce a un update lato utente
  di dismettere un'arnia in silenzio.
- **Un'azione sconosciuta solleva un'eccezione** invece di restituire `False`: un errore
  di battitura fallisce rumorosamente invece di valere in silenzio come "solo il
  proprietario".

## Collegamenti

- [`api/`](../api/README.it.md) — come questi errori diventano status code.
- [`mqtt_handler/`](../mqtt_handler/README.it.md) — l'altro chiamante, e `services/ingest.py`.
- [`database/`](../database/README.it.md) — le tabelle con cui parla il livello repository.
- [`tests/`](../tests/README.it.md) — i due livelli e dove va un test nuovo.
- [README](../README.it.md) principale — lo stack nel suo insieme.

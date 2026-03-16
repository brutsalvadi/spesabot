# SpesaBot

Bot Telegram per gestire la lista della spesa in modo collaborativo.

## Setup locale (sviluppo)

1. **Crea il bot su Telegram**
   - Parla con [@BotFather](https://t.me/botfather)
   - Usa `/newbot` e segui le istruzioni
   - Copia il token che ti dà

2. **Configura l'ambiente**
   ```bash
   cp .env.example .env
   # Modifica .env e inserisci il token
   ```

3. **Installa le dipendenze con uv**
   ```bash
   uv sync
   ```

4. **Avvia il bot**
   ```bash
   uv run spesabot
   ```

5. **Aggiungi il bot al gruppo**
   - Crea un gruppo Telegram con chi vuoi tu e aggiungi il bot
   - Inizia a usarlo!

## Deploy su server (user@yourserver)

### Prerequisiti: Configurare sudo senza password (solo prima volta)

Per permettere il deploy automatico senza richiedere la password, configura sudo sul server:

```bash
ssh user@yourserver
sudo visudo -f /etc/sudoers.d/spesabot
```

Aggiungi questa riga (sostituisci `pi` con il tuo username se diverso):
```
user ALL=(ALL) NOPASSWD: /bin/cp /home/user/src/spesabot/deploy/spesabot.service /etc/systemd/system/, /bin/systemctl daemon-reload, /bin/systemctl enable spesabot, /bin/systemctl start spesabot, /bin/systemctl stop spesabot, /bin/systemctl restart spesabot, /bin/systemctl status spesabot *
```

Salva ed esci (in vi: premi `i` per editare, poi `ESC` e scrivi `:wq` e premi ENTER).

### Setup iniziale (solo la prima volta)

```bash
# 1. Crea il bot su Telegram con @BotFather e copia il token

# 2. Esegui setup iniziale
./deploy.sh --setup

# 3. Configura il token sul server
ssh user@yourserver 'nano /home/user/src/spesabot/.env'
# Inserisci: TELEGRAM_BOT_TOKEN=il_tuo_token

# 4. Avvia il bot
ssh user@yourserver 'sudo systemctl start spesabot'

# 5. Verifica che funzioni
ssh user@yourserver 'sudo systemctl status spesabot'
```

### Deploy successivi (dopo modifiche al codice)

```bash
./deploy.sh
```

Questo comando:
- Sincronizza il codice sul server
- Installa eventuali nuove dipendenze
- Riavvia il bot automaticamente

### Comandi utili

```bash
# Vedere i log in tempo reale
ssh user@yourserver 'sudo journalctl -u spesabot -f'

# Riavviare il bot
ssh user@yourserver 'sudo systemctl restart spesabot'

# Fermare il bot
ssh user@yourserver 'sudo systemctl stop spesabot'

# Stato del servizio
ssh user@yourserver 'sudo systemctl status spesabot'
```

## Comandi principali

### Gestione lista
- `/add latte, pane coop` — aggiungi prodotti (virgola per separare)
- `/del latte` — rimuovi un prodotto
- `/lista [negozio]` — visualizza lista (solo testo)
- `/clear` — svuota tutta la lista

### Al supermercato
- `/spesa [negozio]` — modalità interattiva con bottoni ◻️/✅
- `/fatto` — rimuovi tutti i prodotti già spuntati

### Ricorrenti
- `/addr pane` — aggiungi alla lista ricorrenti
- `/delr pane` — rimuovi dai ricorrenti
- `/ricorrenti` — mostra con bottoni ➕ per aggiungere
- `/carica` (o `/caricaricor`) — carica tutti in lista

I ricorrenti sono una lista "template" separata. Usa `/carica` per caricarli tutti in una volta (tipicamente a inizio settimana).

### Configurazione

**Categorie:**
- `/categorie` — mostra le categorie
- `/addcat Surgelati 9` — aggiungi categoria con ordine
- `/delcat Surgelati` — rimuovi categoria
- `/addkey focaccia Panetteria` — aggiungi keyword
- `/delkey focaccia` — rimuovi keyword
- `/setcat pane Panetteria` — assegna categoria a prodotto

**Negozi:**
- `/negozi` — mostra i negozi e alias
- `/addnegozio Lidl 6` — aggiungi negozio con ordine
- `/delnegozio Lidl` — rimuovi negozio
- `/addalias coop "Coop di Via Roma"` — aggiungi alias
- `/delalias coop` — rimuovi alias

**Altro:**
- `/aiuto` o `/help` — mostra tutti i comandi

## Come funziona

### Parser automatico

Il bot riconosce automaticamente negozi e categorie:

**Negozi:**
- `pane coop` → pane assegnato a **Coop**
- `pollo mercato` → pollo assegnato a **Mercato**
- Se non trova un negozio → **Supermercato** (default)

**Categorie (tramite keyword):**
- `latte` contiene la keyword "latte" → **Latticini**
- `pollo` contiene "pollo" → **Carne**
- `pane nero` contiene "pane" → **Panetteria**
- Se non trova keyword → **Altro**

**Cosa sono le keyword?**

Le keyword sono parole che il bot "conosce" e usa per capire dove mettere i prodotti. Il bot parte con un dizionario base (latte, pane, pollo, ecc.) ma puoi insegnargli parole nuove:

```
# Il bot non riconosce "genovese"
/add focaccia genovese
→ Finisce in "Altro" ❌

# Insegna al bot che "genovese" è Panetteria
/addkey genovese Panetteria

# Ora funziona!
/add focaccia genovese
→ Va in "Panetteria" ✅
```

**Differenza tra `/addkey` e `/setcat`:**
- `/addkey genovese Panetteria` → insegna SEMPRE che "genovese" = Panetteria
- `/setcat focaccia genovese Panetteria` → sposta SOLO questo prodotto, senza insegnare nulla

### Due modalità di visualizzazione

**`/lista [negozio]`** - Visualizzazione semplice (solo testo):
```
🛒 Lista della spesa

🏪 Coop
  Latticini
    • latte
    ✅ yogurt
  Panetteria
    • grissini

🏪 Fruttivendolo
  Frutta & Verdura
    • mele
```
_Usa `/lista` per vedere cosa serve o `/lista coop` per un negozio specifico_

**`/spesa [negozio]`** - Modalità interattiva (con bottoni):
```
🛒 Spesa

🏪 Coop
  Latticini
    ◻️ latte   ✅ yogurt
  Panetteria
    ◻️ grissini
```
_Al supermercato usa `/spesa` o `/spesa coop` e spunta man mano. Salva nello storico acquisti._

**Esempio `/ricorrenti`:**
```
🔁 Ricorrenti

🏪 Coop
  Latticini
    ➕ latte   ➕ yogurt
  Frutta & Verdura
    ➕ mele   ➕ banane
```
_Premi ➕ per aggiungere singolarmente, o `/carica` per tutti_

## Sviluppo

Struttura del progetto:
```
spesabot/
├── deploy.sh               # script di deploy
├── deploy/
│   └── spesabot.service    # systemd service file
├── pyproject.toml          # configurazione uv + metadata
├── .python-version         # versione Python (3.11)
├── .env.example
└── spesabot/               # package Python
    ├── main.py             # entry point
    ├── db.py               # database SQLite + seed
    ├── parser.py           # parsing testo → (name, store, category)
    └── commands/
        ├── core.py         # /add /list /done /clear
        ├── recurring.py    # /addr /delr /recurring /reset
        └── config.py       # /setcat /addkey /addstore
```

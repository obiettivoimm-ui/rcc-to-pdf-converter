# Convertitore RCC → PDF

> Applicazione desktop con interfaccia grafica (in italiano) per convertire le
> ricevute **`.rcc`** dell'**Agenzia delle Entrate** in comodi file **PDF**
> leggibili, con decifratura automatica tramite il **Desktop Telematico**.

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Piattaforme](https://img.shields.io/badge/Piattaforme-Windows%20%7C%20macOS%20%7C%20Linux-informational)
![Interfaccia](https://img.shields.io/badge/GUI-Tkinter-orange)
![Licenza](https://img.shields.io/badge/Licenza-MIT-green)
![Lingua](https://img.shields.io/badge/Lingua-Italiano-blueviolet)
![PR welcome](https://img.shields.io/badge/PR-benvenute-brightgreen)

Il programma estrae il contenuto XML contenuto nel file `.rcc`, lo formatta in
modo ordinato e genera un PDF per ciascun file elaborato, con una tabella
riepilogativa dei dati principali e il contenuto XML completo.

Include anche l'**automazione del Desktop Telematico**: può decifrare
automaticamente i file `.rcc` cifrati usando le credenziali Entratel salvate,
per poi convertirli in PDF — tutto in un unico flusso.

### 🖼️ Anteprima dell'interfaccia

| Finestra principale | Configurazione credenziali |
|:---:|:---:|
| ![Finestra principale](docs/screenshot_principale.png) | ![Configurazione credenziali](docs/screenshot_credenziali.png) |

---

## 📑 Indice

- [Informazione importante sui file .rcc](#️-informazione-importante-sui-file-rcc)
- [Requisiti](#-requisiti)
- [Installazione](#️-installazione)
- [Come si usa](#️-come-si-usa)
- [Configurazione delle credenziali Entratel](#-configurazione-delle-credenziali-entratel)
- [Come funziona la decifratura automatica](#️-come-funziona-la-decifratura-automatica)
- [Cosa contiene il PDF generato](#-cosa-contiene-il-pdf-generato)
- [Struttura del progetto](#-struttura-del-progetto)
- [Sicurezza e privacy](#-sicurezza-e-privacy)
- [Domande frequenti](#-domande-frequenti)
- [Risoluzione dei problemi](#-risoluzione-dei-problemi)
- [Limitazioni e note importanti](#-limitazioni-e-note-importanti)
- [Contributi](#-contributi)
- [Licenza](#-licenza)
- [Contatti](#-contatti)

---

## ⚠️ Informazione importante sui file `.rcc`

I file `.rcc` scaricati dal portale dell'Agenzia delle Entrate sono
**compressi e, nella maggior parte dei casi, anche CIFRATI**.

- Se il file è **solo compresso** (ZIP/gzip) o è già un file **`.rel`/XML in
  chiaro**, questo programma riesce a estrarlo e a generare il PDF
  direttamente.
- Se il file è **cifrato**, deve prima essere decifrato con il software
  ufficiale **"Desktop Telematico"** (applicazione **Entratel**), usando il
  proprio **ambiente di sicurezza** (chiavi personali + password). Dopo la
  decifratura si ottiene un file **`.rel`** in chiaro, che il programma converte
  in PDF.

  Per i file cifrati hai **due possibilità**:
  1. **Decifratura automatica** (novità): attiva l'opzione apposita e configura
     le credenziali Entratel; il programma avvia il Desktop Telematico, esegue
     l'accesso, decifra i file e li converte automaticamente.
  2. **Decifratura manuale**: apri tu stesso i file con il Desktop Telematico
     per ottenere i `.rel`, poi convertili con questo programma.

In ogni caso il programma **non si blocca**: se un file è cifrato e la
decifratura automatica non è disponibile, lo segnala con un messaggio chiaro.

> **Nota sull'affidabilità dell'automazione.** Il Desktop Telematico è
> un'applicazione Java di terze parti la cui interfaccia può cambiare tra le
> versioni. L'automazione è realizzata in modo robusto e **completamente
> configurabile** (file `config_automazione.json`), ma in alcune versioni
> potrebbe richiedere piccoli adattamenti o il completamento manuale di alcuni
> passaggi. È pienamente supportata su **Windows** (con `pywinauto`).

---

## 📋 Requisiti

- **Python 3.8 o superiore**
- Le librerie elencate in `requirements.txt`:
  - `reportlab` (generazione PDF)
  - `asn1crypto` (lettura dei file firmati `.p7m`)
  - `cryptography` (cifratura sicura delle credenziali)
  - `keyring` (salvataggio credenziali nel portachiavi del sistema)
  - `pywinauto` *(solo Windows)* — automazione affidabile del Desktop Telematico
  - `pyautogui` — automazione di ripiego multipiattaforma
- **Tkinter** (interfaccia grafica): è incluso nella maggior parte delle
  installazioni di Python. Su alcune distribuzioni Linux va installato a parte
  (vedi sotto).
- Per la **decifratura automatica**: il software ufficiale **Desktop
  Telematico** (con applicazione **Entratel**) installato sul computer e un
  **ambiente di sicurezza** già configurato.

---

## 🛠️ Installazione

### 1. Installare Python

- **Windows / macOS**: scaricare Python da [python.org](https://www.python.org/downloads/)
  e, durante l'installazione su Windows, spuntare l'opzione
  *"Add Python to PATH"*.
- **Linux (Debian/Ubuntu)**: Python è in genere già presente. Per Tkinter:
  ```bash
  sudo apt-get install python3-tk
  ```

### 2. Installare le dipendenze

Aprire il **Prompt dei comandi** (Windows) o il **Terminale** (macOS/Linux),
spostarsi nella cartella del programma ed eseguire:

```bash
cd rcc_to_pdf_converter
pip install -r requirements.txt
```

---

## ▶️ Come si usa

1. Avviare il programma:
   ```bash
   python app.py
   ```
   (su alcuni sistemi il comando è `python3 app.py`)

2. Nella finestra che si apre:
   - **Passo 1 — Seleziona i file `.rcc`**: fare clic su
     *"Seleziona file .rcc…"* e scegliere uno o più file. L'elenco dei file
     selezionati appare sotto al pulsante.
   - **Passo 2 — Cartella di output**: fare clic su *"Scegli cartella di
     output…"* per indicare dove salvare i PDF. Se non si sceglie nulla, i PDF
     vengono salvati nella **stessa cartella** dei file `.rcc`.
   - **Passo 3 — Decifratura automatica** *(opzionale)*: spuntare la casella
     *"Decifra automaticamente i file .rcc cifrati con il Desktop Telematico"*
     se si vogliono elaborare anche file cifrati (richiede credenziali Entratel
     configurate e Desktop Telematico installato — vedi sotto).
   - **Passo 4 — Avvia la conversione**: fare clic su *"▶ Converti in PDF"*.

3. Durante l'elaborazione, la **barra di progresso** e l'**area di stato**
   mostrano l'avanzamento e l'esito di ciascun file:
   - ✔ verde = convertito con successo
   - 🔒 / ℹ️ = fase di decifratura automatica in corso
   - ⚠ giallo = file cifrato non decifrabile automaticamente
   - ✖ rosso = errore durante l'elaborazione o l'automazione

4. Al termine, per ogni file `.rcc` convertito viene creato un file PDF con lo
   stesso nome (es. `ricevuta.rcc` → `ricevuta.pdf`).

---

## 🔑 Configurazione delle credenziali Entratel

Per usare la **decifratura automatica** occorre salvare una sola volta le
credenziali dell'ambiente di sicurezza Entratel:

1. Fare clic sul pulsante **"🔑 Configura Credenziali Entratel"** in alto.
2. Inserire **nome utente**, **password dell'ambiente di sicurezza** ed
   eventuale **PIN**.
3. Fare clic su **Salva**.

Le credenziali vengono salvate in modo **sicuro**:

- **Metodo preferito**: nel **portachiavi del sistema operativo** (Gestione
  credenziali di Windows, Portachiavi di macOS, keyring di Linux). La password
  non viene mai scritta in chiaro su disco.
- **Metodo di ripiego** (se il portachiavi non è disponibile): in un **file
  cifrato** con AES, protetto da una **password principale** scelta da te. Quella
  password ti verrà richiesta quando le credenziali servono. Senza di essa il
  file non è leggibile.

Dal pulsante è anche possibile **modificare** o **eliminare** le credenziali
salvate in qualsiasi momento.

La barra in alto mostra sempre lo **stato** corrente, ad esempio:
`Desktop Telematico: rilevato • Credenziali: salvate`.

---

## ⚙️ Come funziona la decifratura automatica

Quando la decifratura automatica è attiva e si incontra un file cifrato, il
programma:

1. verifica che il **Desktop Telematico** sia installato;
2. lo **avvia**;
3. esegue l'**accesso** con le credenziali salvate;
4. **apre/decifra** il file `.rcc`, ottenendo il file `.rel` in chiaro;
5. **converte** il `.rel` in PDF (fase già esistente).

I file **non cifrati** presenti nello stesso lotto vengono convertiti
direttamente, senza avviare il Desktop Telematico. È quindi possibile mescolare
file cifrati e non cifrati nella stessa operazione.

### Personalizzazione (file `config_automazione.json`)

Poiché l'interfaccia del Desktop Telematico varia tra le versioni, tutti i
parametri dell'automazione sono modificabili nel file `config_automazione.json`
(creato automaticamente al primo avvio), tra cui:

- `percorsi_windows` / `percorsi_macos` / `percorsi_linux`: percorsi in cui
  cercare l'eseguibile del Desktop Telematico;
- `titolo_finestra`: titolo (espressione regolare) della finestra principale;
- `attesa_avvio_app`, `attesa_login`, `attesa_decifratura`: tempi massimi di
  attesa (in secondi);
- `estensioni_output`: estensioni dei file decifrati da rilevare (`.rel`,
  `.rel.p7m`).

Se il Desktop Telematico è installato in un percorso non standard, basta
aggiungerlo all'elenco dei percorsi nel file di configurazione.

---

## 📄 Cosa contiene il PDF generato

- **Intestazione** con il nome del file di origine e la data di creazione.
- **Tabella "Dati principali"** con le coppie campo/valore estratte dalla
  ricevuta (protocollo, mittente, esito, ecc.).
- **Contenuto XML completo**, formattato e indentato per una facile lettura.

---

## 📁 Struttura del progetto

```
rcc_to_pdf_converter/
├── app.py                  # Interfaccia grafica (avvio del programma)
├── rcc_extractor.py        # Estrazione del contenuto XML dai file .rcc
├── pdf_generator.py        # Generazione dei file PDF
├── credentials_manager.py  # Salvataggio sicuro delle credenziali Entratel
├── credentials_dialog.py   # Finestra per configurare le credenziali
├── desktop_telematico.py   # Rilevamento e automazione del Desktop Telematico
├── config_automazione.json # Parametri configurabili dell'automazione
├── requirements.txt        # Dipendenze Python
├── README.md               # Questo file
└── test_samples/           # File .rcc di esempio per provare il programma
```

---

## 🔒 Sicurezza e privacy

La protezione dei tuoi dati è una priorità di questo progetto:

- **Tutto resta sul tuo computer.** L'elaborazione dei file `.rcc` e la
  generazione dei PDF avvengono interamente in locale: **non è richiesto alcun
  collegamento a Internet** e nessun dato viene mai trasmesso a server esterni.
- **Credenziali Entratel al sicuro.** Le credenziali dell'ambiente di sicurezza
  vengono salvate preferibilmente nel **portachiavi del sistema operativo**
  (Gestione credenziali di Windows, Portachiavi di macOS, keyring di Linux).
  Se il portachiavi non è disponibile, vengono memorizzate in un **file cifrato
  con AES** protetto da una password principale scelta da te. La password non
  viene mai salvata in chiaro.
- **Niente dati sensibili nel repository.** Il file `.gitignore` esclude
  credenziali, file cifrati (`*.enc`), configurazioni locali, ricevute reali
  (`*.rel`, `*.rel.p7m`) e i PDF generati. I file in `test_samples/` contengono
  **esclusivamente dati di esempio fittizi**.
- **Consiglio.** Per la massima sicurezza, utilizza il salvataggio nel
  portachiavi di sistema ed evita di condividere il file di configurazione o
  eventuali file cifrati delle credenziali.

---

## ❓ Domande frequenti

**Il programma mi dice che il file è "cifrato". Cosa faccio?**
Il file deve essere prima aperto/decifrato con il software *Desktop Telematico*
(Entratel) dell'Agenzia delle Entrate, che produce un file `.rel` in chiaro.
Quel file `.rel` può poi essere convertito con questo programma (selezionalo
come fosse un `.rcc`, oppure rinominalo con estensione `.rcc`).

**Posso convertire più file insieme?**
Sì. È possibile selezionare più file `.rcc` in una sola volta; verranno
elaborati uno dopo l'altro.

**Dove finiscono i PDF?**
Nella cartella di output scelta al *Passo 2*, oppure — se non ne hai scelta
nessuna — nella stessa cartella dei file `.rcc`.

---

## 🔧 Risoluzione dei problemi

| Problema | Soluzione |
|---|---|
| `ModuleNotFoundError: No module named 'reportlab'` | Eseguire `pip install -r requirements.txt` |
| `No module named 'tkinter'` (Linux) | Eseguire `sudo apt-get install python3-tk` |
| Il file è segnalato come "cifrato" e non viene convertito | Attivare la decifratura automatica (con credenziali e Desktop Telematico) oppure decifrarlo manualmente con Entratel |
| "Desktop Telematico non rilevato" | Verificare l'installazione del software; se è in un percorso non standard, aggiungerlo a `config_automazione.json` |
| "Nessuna libreria di automazione GUI disponibile" | Eseguire `pip install pywinauto pyautogui` (su Windows) |
| "Credenziali non disponibili" | Configurarle dal pulsante *"🔑 Configura Credenziali Entratel"* |
| "Password principale errata" | Reinserire la password principale corretta scelta al salvataggio delle credenziali |
| Timeout durante la decifratura | Aumentare `attesa_decifratura` in `config_automazione.json` o completare l'operazione manualmente nel Desktop Telematico |
| Errore "Formato non riconosciuto" | Il file potrebbe essere danneggiato o non essere una ricevuta `.rcc` valida |

---

## 🚧 Limitazioni e note importanti

- Questo software è uno strumento di utilità **indipendente** e **non è
  affiliato** all'Agenzia delle Entrate né da essa approvato.
- L'**automazione del Desktop Telematico** è pienamente supportata su
  **Windows** (tramite `pywinauto`). Il Desktop Telematico è un'applicazione
  Java di terze parti la cui interfaccia può variare tra le versioni: in alcuni
  casi potrebbe essere necessario adattare i parametri in
  `config_automazione.json` o completare manualmente alcuni passaggi. Anche in
  questi casi il programma rileva il file `.rel` prodotto e prosegue con la
  conversione in PDF.
- La decifratura dei file cifrati richiede un **ambiente di sicurezza Entratel**
  già configurato sul computer.

---

## 🤝 Contributi

I contributi sono benvenuti! Se vuoi migliorare il progetto:

1. Esegui il **fork** del repository.
2. Crea un **branch** dedicato (`git checkout -b mia-modifica`).
3. Applica le modifiche e fai il **commit** con un messaggio chiaro.
4. Apri una **Pull Request** descrivendo la modifica proposta.

Per segnalare bug o proporre nuove funzionalità, apri una **Issue** descrivendo
il problema (sistema operativo, versione di Python, messaggio di errore e
passaggi per riprodurlo). **Non includere mai dati personali o ricevute reali**
nelle segnalazioni.

---

## 📄 Licenza

Distribuito con licenza **MIT**. Sei libero di usare, modificare e ridistribuire
il software, anche per scopi commerciali, mantenendo l'avviso di copyright.
Vedi il file [`LICENSE`](LICENSE) per il testo completo.

---

## 📬 Contatti

Per domande, segnalazioni o suggerimenti utilizza la sezione **Issues** del
repository GitHub. Le Pull Request sono sempre benvenute.

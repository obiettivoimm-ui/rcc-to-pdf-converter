# Convertitore RCC → PDF

Applicazione con interfaccia grafica (in italiano) per convertire le ricevute
**`.rcc`** dell'**Agenzia delle Entrate** in comodi file **PDF** leggibili.

Il programma estrae il contenuto XML contenuto nel file `.rcc`, lo formatta in
modo ordinato e genera un PDF per ciascun file elaborato, con una tabella
riepilogativa dei dati principali e il contenuto XML completo.

---

## ⚠️ Informazione importante sui file `.rcc`

I file `.rcc` scaricati dal portale dell'Agenzia delle Entrate sono
**compressi e, nella maggior parte dei casi, anche CIFRATI**.

- Se il file è **solo compresso** (ZIP/gzip) o è già un file **`.rel`/XML in
  chiaro**, questo programma riesce a estrarlo e a generare il PDF.
- Se il file è **cifrato**, deve prima essere decifrato con il software
  ufficiale **"Desktop Telematico"** (applicazione **Entratel**), usando il
  proprio **ambiente di sicurezza** (chiavi personali + password). Dopo la
  decifratura si ottiene un file **`.rel`** in chiaro, che questo programma è
  in grado di convertire in PDF.

In presenza di un file cifrato, il programma **non si blocca**: mostra un
messaggio chiaro che spiega come procedere.

---

## 📋 Requisiti

- **Python 3.8 o superiore**
- Le librerie elencate in `requirements.txt`:
  - `reportlab` (generazione PDF)
  - `asn1crypto` (lettura dei file firmati `.p7m`)
- **Tkinter** (interfaccia grafica): è incluso nella maggior parte delle
  installazioni di Python. Su alcune distribuzioni Linux va installato a parte
  (vedi sotto).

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
   - **Passo 3 — Avvia la conversione**: fare clic su *"▶ Converti in PDF"*.

3. Durante l'elaborazione, la **barra di progresso** e l'**area di stato**
   mostrano l'avanzamento e l'esito di ciascun file:
   - ✔ verde = convertito con successo
   - ⚠ giallo = file cifrato (da decifrare prima con Entratel)
   - ✖ rosso = errore durante l'elaborazione

4. Al termine, per ogni file `.rcc` convertito viene creato un file PDF con lo
   stesso nome (es. `ricevuta.rcc` → `ricevuta.pdf`).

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
├── app.py              # Interfaccia grafica (avvio del programma)
├── rcc_extractor.py    # Estrazione del contenuto XML dai file .rcc
├── pdf_generator.py    # Generazione dei file PDF
├── requirements.txt    # Dipendenze Python
├── README.md           # Questo file
└── test_samples/       # File .rcc di esempio per provare il programma
```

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
| Il file non viene convertito ed è segnalato come "cifrato" | Decifrarlo prima con Desktop Telematico/Entratel |
| Errore "Formato non riconosciuto" | Il file potrebbe essere danneggiato o non essere una ricevuta `.rcc` valida |

---

## 📝 Note

- Questo software è uno strumento di utilità indipendente e **non è affiliato**
  all'Agenzia delle Entrate.
- Non sono richiesti collegamenti a Internet: l'elaborazione avviene
  interamente sul proprio computer.

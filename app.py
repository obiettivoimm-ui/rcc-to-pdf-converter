# -*- coding: utf-8 -*-
"""
Convertitore RCC in PDF - Interfaccia grafica (GUI)
===================================================

Applicazione con interfaccia grafica in italiano che consente di:
  1. selezionare uno o più file .rcc dell'Agenzia delle Entrate;
  2. estrarne il contenuto XML;
  3. generare un file PDF leggibile per ciascun file elaborato.

L'elaborazione viene eseguita in un thread separato per non bloccare
l'interfaccia, con barra di progresso e area di stato sempre aggiornate.

Avvio:  python app.py
"""

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from rcc_extractor import (
    estrai_xml_da_rcc,
    RccEncryptedError,
    RccExtractionError,
)
from pdf_generator import (
    genera_pdf_da_xml,
    costruisci_nome_pdf,
    PdfGenerationError,
)
import credentials_manager as cm
from credentials_dialog import FinestraCredenziali
import desktop_telematico as dt


# Colori dell'interfaccia (tema sobrio in linea con i documenti istituzionali)
COLORE_PRIMARIO = "#0b3d6b"
COLORE_SFONDO = "#f4f6f9"
COLORE_TESTO = "#1c1c1c"


class ConvertitoreRccApp:
    """Finestra principale dell'applicazione."""

    def __init__(self, radice):
        self.radice = radice
        self.file_selezionati = []          # elenco dei percorsi .rcc
        self.cartella_output = ""           # cartella di destinazione dei PDF
        self.coda_messaggi = queue.Queue()  # comunicazione thread -> GUI
        self.in_elaborazione = False

        # Opzione: decifrare automaticamente i file cifrati con Desktop Telematico
        self.var_auto_decifra = tk.BooleanVar(value=False)
        # Password principale in memoria per la sessione (se serve il file cifrato)
        self._password_principale = None

        self._configura_finestra()
        self._costruisci_interfaccia()

        # Avvia il ciclo che legge i messaggi dal thread di elaborazione.
        self.radice.after(100, self._processa_coda)

    # ------------------------------------------------------------------ #
    # Costruzione interfaccia
    # ------------------------------------------------------------------ #
    def _configura_finestra(self):
        self.radice.title("Convertitore RCC in PDF - Agenzia delle Entrate")
        self.radice.geometry("780x720")
        self.radice.minsize(700, 640)
        self.radice.configure(bg=COLORE_SFONDO)

        # Stili ttk
        stile = ttk.Style()
        try:
            stile.theme_use("clam")
        except tk.TclError:
            pass
        stile.configure("TFrame", background=COLORE_SFONDO)
        stile.configure("TLabel", background=COLORE_SFONDO, foreground=COLORE_TESTO)
        stile.configure("Intestazione.TLabel",
                        background=COLORE_PRIMARIO, foreground="white",
                        font=("Helvetica", 16, "bold"))
        stile.configure("Sottotitolo.TLabel",
                        background=COLORE_PRIMARIO, foreground="#cfe0f0",
                        font=("Helvetica", 9))
        stile.configure("Sezione.TLabel", font=("Helvetica", 10, "bold"))
        stile.configure("Primario.TButton",
                        font=("Helvetica", 10, "bold"), padding=8)
        stile.configure("TButton", padding=6)
        stile.configure("green.Horizontal.TProgressbar",
                        background="#2e8b57", troughcolor="#dfe6ee")

    def _costruisci_interfaccia(self):
        # --- Intestazione ---
        intestazione = tk.Frame(self.radice, bg=COLORE_PRIMARIO)
        intestazione.pack(fill="x")
        ttk.Label(intestazione, text="  Convertitore RCC → PDF",
                  style="Intestazione.TLabel").pack(anchor="w", padx=12, pady=(12, 0))
        ttk.Label(intestazione,
                  text="  Converte le ricevute .rcc dell'Agenzia delle Entrate in file PDF leggibili",
                  style="Sottotitolo.TLabel").pack(anchor="w", padx=12, pady=(0, 12))

        # --- Barra strumenti (credenziali / configurazione) ---
        barra = tk.Frame(self.radice, bg="#e7edf3")
        barra.pack(fill="x")
        ttk.Button(barra, text="🔑  Configura Credenziali Entratel",
                   command=self.apri_credenziali).pack(side="left", padx=10, pady=8)
        self.etichetta_dt = ttk.Label(
            barra, text="", background="#e7edf3")
        self.etichetta_dt.pack(side="left", padx=6)

        contenitore = ttk.Frame(self.radice, padding=16)
        contenitore.pack(fill="both", expand=True)

        # --- Passo 1: selezione file ---
        ttk.Label(contenitore, text="1) Seleziona i file .rcc da convertire",
                  style="Sezione.TLabel").pack(anchor="w")
        riga_file = ttk.Frame(contenitore)
        riga_file.pack(fill="x", pady=(4, 2))
        ttk.Button(riga_file, text="Seleziona file .rcc…",
                   command=self.seleziona_file).pack(side="left")
        ttk.Button(riga_file, text="Svuota elenco",
                   command=self.svuota_elenco).pack(side="left", padx=6)
        self.etichetta_conteggio = ttk.Label(riga_file, text="Nessun file selezionato")
        self.etichetta_conteggio.pack(side="left", padx=10)

        # Elenco dei file selezionati
        cornice_lista = ttk.Frame(contenitore)
        cornice_lista.pack(fill="both", expand=False, pady=(2, 10))
        scroll_lista = ttk.Scrollbar(cornice_lista, orient="vertical")
        self.lista_file = tk.Listbox(cornice_lista, height=6,
                                     yscrollcommand=scroll_lista.set,
                                     activestyle="none",
                                     bg="white", fg=COLORE_TESTO,
                                     highlightthickness=1,
                                     highlightbackground="#c4cdd6")
        scroll_lista.config(command=self.lista_file.yview)
        self.lista_file.pack(side="left", fill="both", expand=True)
        scroll_lista.pack(side="right", fill="y")

        # --- Passo 2: cartella di output ---
        ttk.Label(contenitore, text="2) Scegli la cartella dove salvare i PDF",
                  style="Sezione.TLabel").pack(anchor="w")
        riga_output = ttk.Frame(contenitore)
        riga_output.pack(fill="x", pady=(4, 10))
        ttk.Button(riga_output, text="Scegli cartella di output…",
                   command=self.seleziona_cartella_output).pack(side="left")
        self.etichetta_output = ttk.Label(
            riga_output, text="(predefinita: stessa cartella dei file .rcc)")
        self.etichetta_output.pack(side="left", padx=10)

        # --- Passo 3: opzione decifratura automatica ---
        ttk.Label(contenitore,
                  text="3) Decifratura automatica dei file cifrati (Desktop Telematico)",
                  style="Sezione.TLabel").pack(anchor="w")
        riga_decifra = ttk.Frame(contenitore)
        riga_decifra.pack(fill="x", pady=(4, 10))
        self.check_decifra = ttk.Checkbutton(
            riga_decifra,
            text="Decifra automaticamente i file .rcc cifrati con il Desktop Telematico",
            variable=self.var_auto_decifra,
            command=self._cambia_auto_decifra)
        self.check_decifra.pack(side="left")

        # --- Passo 4: avvio conversione ---
        ttk.Label(contenitore, text="4) Avvia la conversione",
                  style="Sezione.TLabel").pack(anchor="w")
        riga_avvio = ttk.Frame(contenitore)
        riga_avvio.pack(fill="x", pady=(4, 8))
        self.pulsante_converti = ttk.Button(
            riga_avvio, text="▶  Converti in PDF",
            style="Primario.TButton", command=self.avvia_conversione)
        self.pulsante_converti.pack(side="left")

        # Barra di progresso
        self.barra_progresso = ttk.Progressbar(
            contenitore, mode="determinate",
            style="green.Horizontal.TProgressbar")
        self.barra_progresso.pack(fill="x", pady=(6, 2))
        self.etichetta_progresso = ttk.Label(contenitore, text="Pronto.")
        self.etichetta_progresso.pack(anchor="w")

        # --- Area di stato / log ---
        ttk.Label(contenitore, text="Stato dell'elaborazione",
                  style="Sezione.TLabel").pack(anchor="w", pady=(8, 2))
        cornice_log = ttk.Frame(contenitore)
        cornice_log.pack(fill="both", expand=True)
        scroll_log = ttk.Scrollbar(cornice_log, orient="vertical")
        self.area_stato = tk.Text(cornice_log, height=9, wrap="word",
                                  yscrollcommand=scroll_log.set,
                                  bg="white", fg=COLORE_TESTO,
                                  highlightthickness=1,
                                  highlightbackground="#c4cdd6",
                                  state="disabled")
        scroll_log.config(command=self.area_stato.yview)
        self.area_stato.pack(side="left", fill="both", expand=True)
        scroll_log.pack(side="right", fill="y")

        # Tag colorati per i messaggi di log
        self.area_stato.tag_configure("ok", foreground="#1e7a34")
        self.area_stato.tag_configure("errore", foreground="#b00020")
        self.area_stato.tag_configure("avviso", foreground="#9a6700")
        self.area_stato.tag_configure("info", foreground=COLORE_PRIMARIO)

        self._scrivi_log("Benvenuto! Seleziona uno o più file .rcc per iniziare.",
                         "info")
        # Verifica all'avvio lo stato del Desktop Telematico e delle credenziali.
        self._aggiorna_stato_dt()

    # ------------------------------------------------------------------ #
    # Gestione eventi dei pulsanti
    # ------------------------------------------------------------------ #
    def seleziona_file(self):
        """Apre la finestra di selezione dei file .rcc."""
        percorsi = filedialog.askopenfilenames(
            title="Seleziona i file .rcc",
            filetypes=[("File RCC", "*.rcc"), ("Tutti i file", "*.*")],
        )
        if not percorsi:
            return
        for p in percorsi:
            if p not in self.file_selezionati:
                self.file_selezionati.append(p)
        self._aggiorna_lista_file()

    def svuota_elenco(self):
        """Rimuove tutti i file dall'elenco."""
        if self.in_elaborazione:
            return
        self.file_selezionati = []
        self._aggiorna_lista_file()
        self._scrivi_log("Elenco dei file svuotato.", "info")

    def seleziona_cartella_output(self):
        """Apre la finestra di selezione della cartella di destinazione."""
        cartella = filedialog.askdirectory(title="Scegli la cartella di output")
        if cartella:
            self.cartella_output = cartella
            self.etichetta_output.config(text=cartella)
            self._scrivi_log("Cartella di output impostata: {}".format(cartella),
                             "info")

    # ------------------------------------------------------------------ #
    # Credenziali e Desktop Telematico
    # ------------------------------------------------------------------ #
    def apri_credenziali(self):
        """Apre la finestra di configurazione delle credenziali Entratel."""
        if self.in_elaborazione:
            return
        FinestraCredenziali(self.radice)
        # Dopo la chiusura aggiorniamo lo stato mostrato.
        self.radice.wait_window  # noop: la finestra è modale
        self._aggiorna_stato_dt()

    def _aggiorna_stato_dt(self):
        """Aggiorna l'etichetta di stato del Desktop Telematico/credenziali."""
        installato = dt.desktop_telematico_installato()
        ha_credenziali = cm.credenziali_presenti()

        if installato:
            testo_dt = "Desktop Telematico: rilevato"
        else:
            testo_dt = "Desktop Telematico: non rilevato"
        testo_cred = "Credenziali: salvate" if ha_credenziali else "Credenziali: assenti"
        self.etichetta_dt.config(text="{}  •  {}".format(testo_dt, testo_cred))

    def _cambia_auto_decifra(self):
        """Gestisce l'attivazione dell'opzione di decifratura automatica."""
        if not self.var_auto_decifra.get():
            return
        # All'attivazione, verifichiamo i prerequisiti e informiamo l'utente.
        if not dt.desktop_telematico_installato():
            messagebox.showwarning(
                "Desktop Telematico non rilevato",
                "Il Desktop Telematico non è stato rilevato su questo computer.\n\n"
                "La decifratura automatica funziona solo se il software ufficiale "
                "dell'Agenzia delle Entrate è installato. Puoi comunque indicarne "
                "il percorso nel file 'config_automazione.json'.\n\n"
                "I file cifrati verranno comunque segnalati durante la conversione.")
        elif not cm.credenziali_presenti():
            if messagebox.askyesno(
                    "Credenziali mancanti",
                    "Per la decifratura automatica servono le credenziali Entratel.\n\n"
                    "Vuoi configurarle adesso?"):
                self.apri_credenziali()
        self._aggiorna_stato_dt()

    def _ottieni_credenziali_per_sessione(self):
        """
        Recupera le credenziali per l'elaborazione, chiedendo se necessario la
        password principale (nel caso del file cifrato).

        Returns:
            dict|None: credenziali, oppure None se non disponibili/annullate.
        """
        if not cm.credenziali_presenti():
            return None

        # Se serve la password principale e non l'abbiamo ancora in memoria.
        if cm.metodo_archiviazione() == "file" and self._password_principale is None:
            master = simpledialog.askstring(
                "Password principale",
                "Inserisci la password principale per usare le credenziali salvate:",
                show="•", parent=self.radice)
            if not master:
                return None
            self._password_principale = master

        try:
            return cm.carica_credenziali(password_principale=self._password_principale)
        except cm.CredenzialiError as errore:
            # Password errata: azzeriamo per consentire un nuovo tentativo.
            self._password_principale = None
            messagebox.showerror("Errore credenziali", str(errore))
            return None

    def avvia_conversione(self):
        """Avvia l'elaborazione in un thread separato."""
        if self.in_elaborazione:
            return
        if not self.file_selezionati:
            messagebox.showwarning(
                "Nessun file selezionato",
                "Seleziona almeno un file .rcc prima di avviare la conversione.")
            return

        # Se la decifratura automatica è attiva, prepariamo le credenziali ORA
        # (sul thread principale, perché può richiedere finestre di dialogo).
        self._credenziali_sessione = None
        if self.var_auto_decifra.get():
            if not dt.desktop_telematico_installato():
                if not messagebox.askyesno(
                        "Desktop Telematico non rilevato",
                        "Il Desktop Telematico non è stato rilevato.\n\n"
                        "I file cifrati non potranno essere decifrati automaticamente.\n"
                        "Vuoi proseguire comunque con i soli file non cifrati?"):
                    return
            else:
                self._credenziali_sessione = self._ottieni_credenziali_per_sessione()
                if self._credenziali_sessione is None:
                    if not messagebox.askyesno(
                            "Credenziali non disponibili",
                            "Non sono disponibili credenziali valide per la "
                            "decifratura automatica.\n\nVuoi proseguire comunque "
                            "con i soli file non cifrati?"):
                        return

        self.in_elaborazione = True
        self.pulsante_converti.config(state="disabled")
        self.barra_progresso["value"] = 0
        self.barra_progresso["maximum"] = len(self.file_selezionati)

        thread = threading.Thread(target=self._elabora_file, daemon=True)
        thread.start()

    # ------------------------------------------------------------------ #
    # Elaborazione (eseguita nel thread di lavoro)
    # ------------------------------------------------------------------ #
    def _log_thread(self, messaggio, livello="info"):
        """Callback di log utilizzabile dai moduli di automazione (thread-safe)."""
        self.coda_messaggi.put(("log", messaggio, livello))

    def _elabora_file(self):
        """Elabora tutti i file selezionati e genera i PDF.

        Workflow in due fasi:
          Fase 1 (eventuale): se un file .rcc è cifrato e la decifratura
                  automatica è attiva, lo si decifra tramite il Desktop
                  Telematico ottenendo un file .rel in chiaro.
          Fase 2: estrazione dell'XML e generazione del PDF.
        """
        totale = len(self.file_selezionati)
        riusciti = 0
        falliti = 0

        auto_decifra = self.var_auto_decifra.get()
        credenziali = getattr(self, "_credenziali_sessione", None)
        sessione_dt = None  # sessione Desktop Telematico riutilizzabile

        self.coda_messaggi.put(("log",
                                "Avvio conversione di {} file…".format(totale),
                                "info"))

        for indice, percorso in enumerate(self.file_selezionati, start=1):
            nome = os.path.basename(percorso)
            self.coda_messaggi.put(
                ("progresso", indice - 1, "Elaborazione {}/{}: {}".format(
                    indice, totale, nome)))

            cartella = self.cartella_output or os.path.dirname(percorso)
            if not os.path.isdir(cartella):
                os.makedirs(cartella, exist_ok=True)

            try:
                # --- Tentativo diretto: file non cifrato (.rel/XML/zip/gzip) ---
                try:
                    testo_xml = estrai_xml_da_rcc(percorso)
                except RccEncryptedError as cifrato:
                    # --- File CIFRATO ---
                    if not (auto_decifra and credenziali):
                        # Decifratura automatica non disponibile: segnaliamo.
                        falliti += 1
                        self.coda_messaggi.put(
                            ("log", "⚠  {}: {}".format(nome, cifrato), "avviso"))
                        if auto_decifra and not credenziali:
                            self.coda_messaggi.put(
                                ("log", "   → Credenziali non disponibili: "
                                        "impossibile decifrare automaticamente.",
                                 "avviso"))
                        self.coda_messaggi.put(("progresso", indice, None))
                        continue

                    # --- Fase 1: decifratura tramite Desktop Telematico ---
                    self.coda_messaggi.put(
                        ("log", "🔒 {} è cifrato: avvio decifratura con Desktop "
                                "Telematico…".format(nome), "info"))
                    try:
                        percorso_rel, sessione_dt = dt.decifra_rcc(
                            percorso, credenziali, cartella,
                            log_callback=self._log_thread, sessione=sessione_dt)
                    except dt.DesktopTelematicoNonInstallato as e:
                        falliti += 1
                        self.coda_messaggi.put(
                            ("log", "✖  {}: {}".format(nome, e), "errore"))
                        self.coda_messaggi.put(("progresso", indice, None))
                        continue
                    except dt.AutomazioneNonDisponibile as e:
                        falliti += 1
                        self.coda_messaggi.put(
                            ("log", "✖  {}: {}".format(nome, e), "errore"))
                        self.coda_messaggi.put(("progresso", indice, None))
                        continue
                    except dt.TimeoutAutomazione as e:
                        falliti += 1
                        self.coda_messaggi.put(
                            ("log", "✖  {}: timeout decifratura: {}".format(nome, e),
                             "errore"))
                        self.coda_messaggi.put(("progresso", indice, None))
                        continue
                    except dt.DesktopTelematicoError as e:
                        falliti += 1
                        self.coda_messaggi.put(
                            ("log", "✖  {}: errore automazione: {}".format(nome, e),
                             "errore"))
                        self.coda_messaggi.put(("progresso", indice, None))
                        continue

                    # Estrazione dal file .rel decifrato.
                    testo_xml = estrai_xml_da_rcc(percorso_rel)

                # --- Fase 2: generazione del PDF ---
                percorso_pdf = costruisci_nome_pdf(percorso, cartella)
                genera_pdf_da_xml(testo_xml, percorso_pdf, nome)

                riusciti += 1
                self.coda_messaggi.put(
                    ("log", "✔  {} → {}".format(nome, os.path.basename(percorso_pdf)),
                     "ok"))

            except (RccExtractionError, PdfGenerationError) as errore:
                falliti += 1
                self.coda_messaggi.put(
                    ("log", "✖  {}: {}".format(nome, errore), "errore"))
            except Exception as errore:  # rete di sicurezza
                falliti += 1
                self.coda_messaggi.put(
                    ("log", "✖  {}: errore imprevisto: {}".format(nome, errore),
                     "errore"))

            self.coda_messaggi.put(("progresso", indice, None))

        # Chiusura dell'eventuale sessione Desktop Telematico.
        if sessione_dt is not None:
            try:
                sessione_dt.chiudi()
            except Exception:
                pass

        # Riepilogo finale
        self.coda_messaggi.put(("fine", riusciti, falliti))

    # ------------------------------------------------------------------ #
    # Comunicazione thread -> interfaccia
    # ------------------------------------------------------------------ #
    def _processa_coda(self):
        """Legge periodicamente i messaggi inviati dal thread di lavoro."""
        try:
            while True:
                messaggio = self.coda_messaggi.get_nowait()
                tipo = messaggio[0]

                if tipo == "log":
                    self._scrivi_log(messaggio[1], messaggio[2])
                elif tipo == "progresso":
                    self.barra_progresso["value"] = messaggio[1]
                    if messaggio[2]:
                        self.etichetta_progresso.config(text=messaggio[2])
                elif tipo == "fine":
                    self._conversione_terminata(messaggio[1], messaggio[2])
        except queue.Empty:
            pass

        self.radice.after(100, self._processa_coda)

    def _conversione_terminata(self, riusciti, falliti):
        """Ripristina l'interfaccia al termine dell'elaborazione."""
        self.in_elaborazione = False
        self.pulsante_converti.config(state="normal")
        self.etichetta_progresso.config(
            text="Completato: {} riusciti, {} non riusciti.".format(riusciti, falliti))

        self._scrivi_log(
            "Conversione terminata. PDF creati: {} — Falliti: {}.".format(
                riusciti, falliti),
            "ok" if falliti == 0 else "avviso")

        if falliti == 0:
            messagebox.showinfo(
                "Conversione completata",
                "Tutti i {} file sono stati convertiti correttamente in PDF.".format(
                    riusciti))
        else:
            messagebox.showwarning(
                "Conversione completata con avvisi",
                "PDF creati: {}\nFile non convertiti: {}\n\n"
                "Controlla l'area di stato per i dettagli.".format(riusciti, falliti))

    # ------------------------------------------------------------------ #
    # Utilità interfaccia
    # ------------------------------------------------------------------ #
    def _aggiorna_lista_file(self):
        self.lista_file.delete(0, tk.END)
        for percorso in self.file_selezionati:
            self.lista_file.insert(tk.END, "  " + os.path.basename(percorso))
        numero = len(self.file_selezionati)
        if numero == 0:
            self.etichetta_conteggio.config(text="Nessun file selezionato")
        elif numero == 1:
            self.etichetta_conteggio.config(text="1 file selezionato")
        else:
            self.etichetta_conteggio.config(text="{} file selezionati".format(numero))

    def _scrivi_log(self, testo, tag="info"):
        """Aggiunge una riga all'area di stato."""
        self.area_stato.config(state="normal")
        self.area_stato.insert(tk.END, testo + "\n", tag)
        self.area_stato.see(tk.END)
        self.area_stato.config(state="disabled")


def main():
    # Crea il file di configurazione predefinito dell'automazione, se assente,
    # così l'utente può personalizzarlo facilmente.
    try:
        dt.salva_config_predefinita()
    except Exception:
        pass
    radice = tk.Tk()
    ConvertitoreRccApp(radice)
    radice.mainloop()


if __name__ == "__main__":
    main()

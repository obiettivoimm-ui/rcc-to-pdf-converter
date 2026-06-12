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
from tkinter import filedialog, messagebox, ttk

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

        self._configura_finestra()
        self._costruisci_interfaccia()

        # Avvia il ciclo che legge i messaggi dal thread di elaborazione.
        self.radice.after(100, self._processa_coda)

    # ------------------------------------------------------------------ #
    # Costruzione interfaccia
    # ------------------------------------------------------------------ #
    def _configura_finestra(self):
        self.radice.title("Convertitore RCC in PDF - Agenzia delle Entrate")
        self.radice.geometry("760x620")
        self.radice.minsize(680, 560)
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

        # --- Passo 3: avvio conversione ---
        ttk.Label(contenitore, text="3) Avvia la conversione",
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

    def avvia_conversione(self):
        """Avvia l'elaborazione in un thread separato."""
        if self.in_elaborazione:
            return
        if not self.file_selezionati:
            messagebox.showwarning(
                "Nessun file selezionato",
                "Seleziona almeno un file .rcc prima di avviare la conversione.")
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
    def _elabora_file(self):
        """Elabora tutti i file selezionati e genera i PDF."""
        totale = len(self.file_selezionati)
        riusciti = 0
        falliti = 0

        self.coda_messaggi.put(("log",
                                "Avvio conversione di {} file…".format(totale),
                                "info"))

        for indice, percorso in enumerate(self.file_selezionati, start=1):
            nome = os.path.basename(percorso)
            self.coda_messaggi.put(
                ("progresso", indice - 1, "Elaborazione {}/{}: {}".format(
                    indice, totale, nome)))

            try:
                # 1) Estrazione del contenuto XML dal file .rcc
                testo_xml = estrai_xml_da_rcc(percorso)

                # 2) Determinazione della cartella di output
                cartella = self.cartella_output or os.path.dirname(percorso)
                if not os.path.isdir(cartella):
                    os.makedirs(cartella, exist_ok=True)
                percorso_pdf = costruisci_nome_pdf(percorso, cartella)

                # 3) Generazione del PDF
                genera_pdf_da_xml(testo_xml, percorso_pdf, nome)

                riusciti += 1
                self.coda_messaggi.put(
                    ("log", "✔  {} → {}".format(nome, os.path.basename(percorso_pdf)),
                     "ok"))

            except RccEncryptedError as errore:
                falliti += 1
                self.coda_messaggi.put(
                    ("log", "⚠  {}: {}".format(nome, errore), "avviso"))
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
    radice = tk.Tk()
    ConvertitoreRccApp(radice)
    radice.mainloop()


if __name__ == "__main__":
    main()

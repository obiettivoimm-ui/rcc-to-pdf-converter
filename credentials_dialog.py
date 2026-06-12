# -*- coding: utf-8 -*-
"""
Finestra di dialogo per la gestione delle credenziali Entratel.

Permette all'utente di inserire, salvare in modo sicuro, modificare ed
eliminare le credenziali dell'ambiente di sicurezza Entratel (nome utente,
password e PIN) utilizzate per l'automazione del Desktop Telematico.

Quando il portachiavi di sistema non è disponibile, viene richiesta anche una
"password principale" con cui cifrare le credenziali sul disco.
"""

import tkinter as tk
from tkinter import messagebox, ttk

import credentials_manager as cm


COLORE_PRIMARIO = "#0b3d6b"
COLORE_SFONDO = "#f4f6f9"


class FinestraCredenziali(tk.Toplevel):
    """Finestra modale per la configurazione delle credenziali Entratel."""

    def __init__(self, genitore):
        super().__init__(genitore)
        self.genitore = genitore
        self.title("Configura Credenziali Entratel")
        self.configure(bg=COLORE_SFONDO)
        self.resizable(False, False)
        self.transient(genitore)
        self.grab_set()  # rende la finestra modale

        # Variabili dei campi
        self.var_username = tk.StringVar()
        self.var_password = tk.StringVar()
        self.var_pin = tk.StringVar()
        self.var_master = tk.StringVar()
        self.var_mostra = tk.BooleanVar(value=False)

        self._usa_master = cm.richiede_password_principale()

        self._costruisci()
        self._centra_finestra()
        self._carica_eventuali_credenziali()

    # ------------------------------------------------------------------ #
    def _costruisci(self):
        # Intestazione
        intestazione = tk.Frame(self, bg=COLORE_PRIMARIO)
        intestazione.pack(fill="x")
        tk.Label(intestazione, text="  Credenziali Entratel",
                 bg=COLORE_PRIMARIO, fg="white",
                 font=("Helvetica", 13, "bold")).pack(anchor="w", padx=12, pady=10)

        corpo = ttk.Frame(self, padding=16)
        corpo.pack(fill="both", expand=True)

        descrizione = (
            "Inserisci le credenziali dell'ambiente di sicurezza Entratel.\n"
            "Verranno salvate in modo sicuro e usate per l'automazione del\n"
            "Desktop Telematico durante la decifratura dei file .rcc.")
        ttk.Label(corpo, text=descrizione, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        # Nome utente
        ttk.Label(corpo, text="Nome utente Entratel:").grid(
            row=1, column=0, sticky="w", pady=4)
        self.entry_username = ttk.Entry(corpo, textvariable=self.var_username, width=32)
        self.entry_username.grid(row=1, column=1, sticky="w", pady=4)

        # Password
        ttk.Label(corpo, text="Password ambiente di sicurezza:").grid(
            row=2, column=0, sticky="w", pady=4)
        self.entry_password = ttk.Entry(corpo, textvariable=self.var_password,
                                        width=32, show="•")
        self.entry_password.grid(row=2, column=1, sticky="w", pady=4)

        # PIN
        ttk.Label(corpo, text="PIN (se richiesto):").grid(
            row=3, column=0, sticky="w", pady=4)
        self.entry_pin = ttk.Entry(corpo, textvariable=self.var_pin,
                                   width=32, show="•")
        self.entry_pin.grid(row=3, column=1, sticky="w", pady=4)

        # Mostra/nascondi
        ttk.Checkbutton(corpo, text="Mostra password e PIN",
                        variable=self.var_mostra,
                        command=self._aggiorna_visibilita).grid(
            row=4, column=1, sticky="w", pady=(2, 8))

        riga_corrente = 5

        # Campo password principale (solo se serve il file cifrato)
        if self._usa_master:
            ttk.Separator(corpo, orient="horizontal").grid(
                row=riga_corrente, column=0, columnspan=2, sticky="ew", pady=8)
            riga_corrente += 1
            avviso = (
                "Il portachiavi di sistema non è disponibile su questo computer.\n"
                "Imposta una 'password principale' per cifrare e proteggere le\n"
                "credenziali sul disco. Ti verrà richiesta per utilizzarle.")
            ttk.Label(corpo, text=avviso, justify="left",
                      foreground="#9a6700").grid(
                row=riga_corrente, column=0, columnspan=2, sticky="w", pady=(0, 6))
            riga_corrente += 1
            ttk.Label(corpo, text="Password principale:").grid(
                row=riga_corrente, column=0, sticky="w", pady=4)
            self.entry_master = ttk.Entry(corpo, textvariable=self.var_master,
                                          width=32, show="•")
            self.entry_master.grid(row=riga_corrente, column=1, sticky="w", pady=4)
            riga_corrente += 1
        else:
            ttk.Label(corpo,
                      text="✔ Le credenziali saranno salvate nel portachiavi "
                           "sicuro del sistema operativo.",
                      foreground="#1e7a34").grid(
                row=riga_corrente, column=0, columnspan=2, sticky="w", pady=(4, 0))
            riga_corrente += 1

        # Stato attuale
        self.etichetta_stato = ttk.Label(corpo, text="", foreground=COLORE_PRIMARIO)
        self.etichetta_stato.grid(row=riga_corrente, column=0, columnspan=2,
                                  sticky="w", pady=(8, 0))
        riga_corrente += 1

        # Pulsanti
        riga_pulsanti = ttk.Frame(corpo)
        riga_pulsanti.grid(row=riga_corrente, column=0, columnspan=2,
                           sticky="e", pady=(14, 0))
        ttk.Button(riga_pulsanti, text="Elimina credenziali",
                   command=self._elimina).pack(side="left", padx=(0, 8))
        ttk.Button(riga_pulsanti, text="Annulla",
                   command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(riga_pulsanti, text="Salva",
                   command=self._salva).pack(side="left")

    # ------------------------------------------------------------------ #
    def _aggiorna_visibilita(self):
        mostra = "" if self.var_mostra.get() else "•"
        self.entry_password.config(show=mostra)
        self.entry_pin.config(show=mostra)

    def _centra_finestra(self):
        self.update_idletasks()
        larghezza = self.winfo_width()
        altezza = self.winfo_height()
        x = self.genitore.winfo_rootx() + (self.genitore.winfo_width() // 2) - (larghezza // 2)
        y = self.genitore.winfo_rooty() + (self.genitore.winfo_height() // 2) - (altezza // 2)
        self.geometry("+{}+{}".format(max(x, 0), max(y, 0)))

    def _carica_eventuali_credenziali(self):
        """Mostra se esistono già credenziali salvate (senza decifrarle)."""
        if cm.credenziali_presenti():
            metodo = "portachiavi di sistema" if cm.metodo_archiviazione() == "keyring" \
                else "file cifrato"
            self.etichetta_stato.config(
                text="Sono già presenti credenziali salvate (" + metodo + ").")
            # Se sono nel portachiavi, possiamo precaricarle.
            if cm.metodo_archiviazione() == "keyring":
                try:
                    cred = cm.carica_credenziali()
                    if cred:
                        self.var_username.set(cred.get("username", ""))
                        self.var_password.set(cred.get("password", ""))
                        self.var_pin.set(cred.get("pin", ""))
                except cm.CredenzialiError:
                    pass
        else:
            self.etichetta_stato.config(text="Nessuna credenziale salvata.")

    # ------------------------------------------------------------------ #
    def _salva(self):
        username = self.var_username.get().strip()
        password = self.var_password.get()
        pin = self.var_pin.get().strip()

        if not username or not password:
            messagebox.showwarning(
                "Campi obbligatori",
                "Inserisci almeno il nome utente e la password.",
                parent=self)
            return

        master = None
        if self._usa_master:
            master = self.var_master.get()
            if not master:
                messagebox.showwarning(
                    "Password principale richiesta",
                    "Imposta una password principale per cifrare le credenziali.",
                    parent=self)
                return

        try:
            cm.salva_credenziali(username, password, pin, password_principale=master)
        except cm.CredenzialiError as errore:
            messagebox.showerror("Errore", str(errore), parent=self)
            return

        messagebox.showinfo(
            "Credenziali salvate",
            "Le credenziali Entratel sono state salvate in modo sicuro.",
            parent=self)
        self.destroy()

    def _elimina(self):
        if not cm.credenziali_presenti():
            messagebox.showinfo("Nessuna credenziale",
                                "Non ci sono credenziali da eliminare.",
                                parent=self)
            return
        if messagebox.askyesno(
                "Conferma eliminazione",
                "Vuoi eliminare definitivamente le credenziali salvate?",
                parent=self):
            cm.elimina_credenziali()
            self.var_username.set("")
            self.var_password.set("")
            self.var_pin.set("")
            self.etichetta_stato.config(text="Credenziali eliminate.")
            messagebox.showinfo("Eliminate",
                                "Le credenziali sono state eliminate.",
                                parent=self)

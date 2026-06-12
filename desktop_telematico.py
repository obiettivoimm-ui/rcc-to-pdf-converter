# -*- coding: utf-8 -*-
"""
Automazione del Desktop Telematico (Entratel) per la decifratura dei file .rcc
==============================================================================

Questo modulo automatizza il software ufficiale "Desktop Telematico"
dell'Agenzia delle Entrate (e l'applicazione Entratel in esso contenuta) per:

    1. rilevare se il Desktop Telematico è installato sul computer;
    2. avviare l'applicazione;
    3. effettuare l'accesso con le credenziali dell'utente;
    4. decifrare/aprire i file .rcc ottenendo i file .rel in chiaro;
    5. individuare i file decifrati prodotti.

NOTE TECNICHE IMPORTANTI
------------------------
- Il Desktop Telematico è un'applicazione **Java per Windows/macOS/Linux** e la
  sua interfaccia (titoli finestre, posizioni dei pulsanti, voci di menu) può
  cambiare tra una versione e l'altra.
- L'automazione di un'applicazione di terze parti tramite GUI è per sua natura
  *fragile*: per questo TUTTI i parametri (percorsi, titoli finestre, tempi di
  attesa, sequenze di tasti) sono configurabili tramite il file
  ``config_automazione.json`` e possono essere adattati senza modificare il
  codice.
- Su **Windows** viene usata preferibilmente la libreria ``pywinauto`` (più
  affidabile perché lavora sugli elementi nativi della finestra). Se non è
  disponibile, si usa ``pyautogui`` (basato su tastiera/coordinate).
- Il modulo è progettato per **degradare con eleganza**: se l'automazione non è
  possibile, solleva eccezioni chiare che l'interfaccia mostra all'utente,
  suggerendo la procedura manuale.
"""

import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import time


# --------------------------------------------------------------------------- #
# Eccezioni
# --------------------------------------------------------------------------- #
class DesktopTelematicoError(Exception):
    """Errore generico durante l'automazione del Desktop Telematico."""
    pass


class DesktopTelematicoNonInstallato(DesktopTelematicoError):
    """Sollevata quando il Desktop Telematico non viene trovato sul sistema."""
    pass


class AutomazioneNonDisponibile(DesktopTelematicoError):
    """Sollevata quando mancano le librerie di automazione GUI."""
    pass


class TimeoutAutomazione(DesktopTelematicoError):
    """Sollevata quando un passo dell'automazione supera il tempo massimo."""
    pass


# --------------------------------------------------------------------------- #
# Configurazione
# --------------------------------------------------------------------------- #
_FILE_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "config_automazione.json")

# Configurazione predefinita. Tutti i valori sono sovrascrivibili dal file JSON.
CONFIG_PREDEFINITA = {
    # Percorsi in cui cercare l'eseguibile del Desktop Telematico.
    # {prog} = Program Files, {prog86} = Program Files (x86), {home} = home utente.
    "percorsi_windows": [
        "C:\\DesktopTelematico\\DesktopTelematico.exe",
        "{prog}\\DesktopTelematico\\DesktopTelematico.exe",
        "{prog86}\\DesktopTelematico\\DesktopTelematico.exe",
        "{home}\\DesktopTelematico\\DesktopTelematico.exe",
        "C:\\Program Files\\Desktop Telematico\\DesktopTelematico.exe",
    ],
    "percorsi_macos": [
        "/Applications/DesktopTelematico.app",
        "{home}/Applications/DesktopTelematico.app",
    ],
    "percorsi_linux": [
        "{home}/DesktopTelematico/DesktopTelematico",
        "/opt/DesktopTelematico/DesktopTelematico",
        "/usr/local/DesktopTelematico/DesktopTelematico",
    ],
    # Titolo (regex) della finestra principale del Desktop Telematico/Entratel.
    "titolo_finestra": ".*Desktop Telematico.*",
    "titolo_finestra_entratel": ".*Entratel.*",
    # Tempi di attesa (secondi)
    "attesa_avvio_app": 40,        # tempo massimo per l'apertura della finestra
    "attesa_login": 30,            # tempo massimo per completare il login
    "attesa_decifratura": 120,     # tempo massimo per la decifratura di un file
    "pausa_tra_azioni": 1.5,       # pausa tra un'azione GUI e l'altra
    # Estensioni dei file prodotti dalla decifratura (in chiaro / firmati)
    "estensioni_output": [".rel", ".rel.p7m"],
    # Modalità: "auto" (tenta l'automazione completa) oppure
    # "assistita" (avvia solo l'app e guida l'utente passo-passo).
    "modalita": "auto",
}


def carica_config():
    """Carica la configurazione, unendo i valori del file JSON ai predefiniti."""
    config = dict(CONFIG_PREDEFINITA)
    if os.path.isfile(_FILE_CONFIG):
        try:
            with open(_FILE_CONFIG, "r", encoding="utf-8") as f:
                utente = json.load(f)
            config.update(utente)
        except (OSError, ValueError):
            pass
    return config


def salva_config_predefinita():
    """Crea il file di configurazione con i valori predefiniti (se assente)."""
    if not os.path.isfile(_FILE_CONFIG):
        try:
            with open(_FILE_CONFIG, "w", encoding="utf-8") as f:
                json.dump(CONFIG_PREDEFINITA, f, indent=2, ensure_ascii=False)
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# Rilevamento dell'installazione
# --------------------------------------------------------------------------- #
def _espandi_percorso(modello):
    """Espande i segnaposto ({prog}, {prog86}, {home}) in un percorso."""
    prog = os.environ.get("ProgramFiles", "C:\\Program Files")
    prog86 = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
    home = os.path.expanduser("~")
    return modello.format(prog=prog, prog86=prog86, home=home)


def trova_desktop_telematico(config=None):
    """
    Cerca l'eseguibile del Desktop Telematico sul sistema.

    Returns:
        str|None: percorso dell'eseguibile/app se trovato, altrimenti None.
    """
    if config is None:
        config = carica_config()

    sistema = platform.system()
    if sistema == "Windows":
        candidati = config.get("percorsi_windows", [])
    elif sistema == "Darwin":
        candidati = config.get("percorsi_macos", [])
    else:
        candidati = config.get("percorsi_linux", [])

    for modello in candidati:
        percorso = _espandi_percorso(modello)
        if os.path.exists(percorso):
            return percorso

    # Ultimo tentativo: cercare l'eseguibile nel PATH di sistema.
    nome_eseguibile = ("DesktopTelematico.exe" if sistema == "Windows"
                       else "DesktopTelematico")
    trovato = shutil.which(nome_eseguibile)
    if trovato:
        return trovato

    return None


def desktop_telematico_installato(config=None):
    """Restituisce True se il Desktop Telematico risulta installato."""
    return trova_desktop_telematico(config) is not None


# --------------------------------------------------------------------------- #
# Disponibilità delle librerie di automazione
# --------------------------------------------------------------------------- #
def _motore_automazione_disponibile():
    """
    Determina quale motore di automazione GUI è utilizzabile.

    Returns:
        str|None: "pywinauto", "pyautogui" oppure None se nessuno è disponibile.
    """
    sistema = platform.system()
    if sistema == "Windows":
        try:
            import pywinauto  # noqa: F401
            return "pywinauto"
        except Exception:
            pass
    try:
        import pyautogui  # noqa: F401
        return "pyautogui"
    except Exception:
        return None


def _log(callback, messaggio, livello="info"):
    """Invia un messaggio al callback di log, se presente."""
    if callback:
        callback(messaggio, livello)


# --------------------------------------------------------------------------- #
# Classe principale di automazione
# --------------------------------------------------------------------------- #
class AutomazioneDesktopTelematico:
    """
    Gestisce l'automazione del Desktop Telematico per decifrare i file .rcc.

    Uso tipico::

        auto = AutomazioneDesktopTelematico(log_callback=mio_log)
        auto.verifica_prerequisiti()
        auto.avvia_applicazione()
        auto.effettua_login(username, password, pin)
        rel = auto.decifra_file(percorso_rcc, password_ambiente, cartella_output)
        auto.chiudi()
    """

    def __init__(self, config=None, log_callback=None):
        self.config = config or carica_config()
        self.log_callback = log_callback
        self.percorso_eseguibile = None
        self.motore = None
        self.app = None          # handle pywinauto, se usato
        self.processo = None     # oggetto subprocess.Popen, se usato
        self._loggato = False

    # ------------------------------------------------------------------ #
    # Prerequisiti
    # ------------------------------------------------------------------ #
    def verifica_prerequisiti(self):
        """
        Verifica che il Desktop Telematico sia installato e che esista un
        motore di automazione utilizzabile.

        Raises:
            DesktopTelematicoNonInstallato: se l'app non è installata.
            AutomazioneNonDisponibile: se mancano pywinauto/pyautogui.
        """
        self.percorso_eseguibile = trova_desktop_telematico(self.config)
        if not self.percorso_eseguibile:
            raise DesktopTelematicoNonInstallato(
                "Desktop Telematico non trovato sul sistema. Installalo dal "
                "sito dell'Agenzia delle Entrate oppure indica il percorso "
                "corretto nel file 'config_automazione.json'.")
        _log(self.log_callback,
             "Desktop Telematico trovato: {}".format(self.percorso_eseguibile),
             "ok")

        self.motore = _motore_automazione_disponibile()
        if not self.motore:
            raise AutomazioneNonDisponibile(
                "Nessuna libreria di automazione GUI disponibile. Installa "
                "'pywinauto' (consigliato su Windows) oppure 'pyautogui': "
                "pip install pywinauto pyautogui")
        _log(self.log_callback,
             "Motore di automazione in uso: {}".format(self.motore), "info")

    # ------------------------------------------------------------------ #
    # Avvio dell'applicazione
    # ------------------------------------------------------------------ #
    def avvia_applicazione(self):
        """
        Avvia il Desktop Telematico e attende la comparsa della finestra.

        Raises:
            TimeoutAutomazione: se la finestra non compare entro il tempo limite.
            DesktopTelematicoError: per altri errori di avvio.
        """
        if not self.percorso_eseguibile:
            self.verifica_prerequisiti()

        _log(self.log_callback, "Avvio del Desktop Telematico in corso…", "info")

        try:
            if self.motore == "pywinauto":
                self._avvia_con_pywinauto()
            else:
                self._avvia_con_pyautogui()
        except (TimeoutAutomazione, DesktopTelematicoError):
            raise
        except Exception as errore:
            raise DesktopTelematicoError(
                "Impossibile avviare il Desktop Telematico: {}".format(errore))

    def _avvia_con_pywinauto(self):
        from pywinauto.application import Application
        from pywinauto.timings import TimeoutError as PwaTimeout

        # backend "uia" è più robusto per le applicazioni Java/moderne.
        applicazione = Application(backend="uia")
        applicazione.start(self.percorso_eseguibile)
        self.app = applicazione

        titolo = self.config.get("titolo_finestra", ".*Desktop Telematico.*")
        attesa = self.config.get("attesa_avvio_app", 40)
        try:
            finestra = applicazione.window(title_re=titolo)
            finestra.wait("visible ready", timeout=attesa)
        except PwaTimeout:
            raise TimeoutAutomazione(
                "La finestra del Desktop Telematico non è comparsa entro {} "
                "secondi.".format(attesa))
        _log(self.log_callback, "Desktop Telematico avviato correttamente.", "ok")

    def _avvia_con_pyautogui(self):
        # Avvio del processo in base al sistema operativo.
        sistema = platform.system()
        if sistema == "Darwin" and self.percorso_eseguibile.endswith(".app"):
            self.processo = subprocess.Popen(["open", self.percorso_eseguibile])
        else:
            self.processo = subprocess.Popen([self.percorso_eseguibile])

        # Senza accesso agli elementi nativi, attendiamo un tempo fisso.
        attesa = self.config.get("attesa_avvio_app", 40)
        _log(self.log_callback,
             "Attendo l'apertura dell'applicazione (max {} s)…".format(attesa),
             "info")
        time.sleep(min(attesa, 15))
        _log(self.log_callback,
             "Applicazione avviata (modalità pyautogui). Verifica che la "
             "finestra del Desktop Telematico sia in primo piano.", "avviso")

    # ------------------------------------------------------------------ #
    # Login
    # ------------------------------------------------------------------ #
    def effettua_login(self, username, password, pin=""):
        """
        Effettua l'accesso all'area di lavoro del Desktop Telematico.

        Args:
            username (str): nome utente dell'area di lavoro / Entratel.
            password (str): password dell'utenza.
            pin (str): eventuale PIN (alcune versioni non lo richiedono qui).

        Raises:
            DesktopTelematicoError: in caso di errore durante il login.
        """
        if not username or not password:
            raise DesktopTelematicoError(
                "Credenziali mancanti: impossibile effettuare l'accesso.")

        pausa = self.config.get("pausa_tra_azioni", 1.5)
        _log(self.log_callback, "Accesso all'area di lavoro in corso…", "info")

        try:
            if self.motore == "pywinauto":
                self._login_pywinauto(username, password, pin, pausa)
            else:
                self._login_pyautogui(username, password, pin, pausa)
        except DesktopTelematicoError:
            raise
        except Exception as errore:
            raise DesktopTelematicoError(
                "Errore durante l'accesso: {}. Verifica che le credenziali "
                "siano corrette.".format(errore))

        self._loggato = True
        _log(self.log_callback, "Accesso completato.", "ok")

    def _login_pywinauto(self, username, password, pin, pausa):
        from pywinauto.timings import TimeoutError as PwaTimeout

        titolo = self.config.get("titolo_finestra", ".*Desktop Telematico.*")
        finestra = self.app.window(title_re=titolo)

        # Tentiamo di individuare i campi di testo della finestra di login.
        # I nomi dei controlli variano tra versioni: usiamo un approccio
        # difensivo basato sui campi Edit presenti.
        try:
            campi = finestra.descendants(control_type="Edit")
        except Exception:
            campi = []

        if len(campi) >= 2:
            campi[0].set_text(username)
            time.sleep(pausa)
            campi[1].set_text(password)
            time.sleep(pausa)
            if pin and len(campi) >= 3:
                campi[2].set_text(pin)
                time.sleep(pausa)
            # Conferma con Invio.
            finestra.type_keys("{ENTER}")
        else:
            # Ripiego: digitazione sequenziale guidata dalla tastiera.
            finestra.type_keys(username, with_spaces=True)
            finestra.type_keys("{TAB}")
            finestra.type_keys(password, with_spaces=True)
            finestra.type_keys("{ENTER}")

        attesa = self.config.get("attesa_login", 30)
        time.sleep(min(attesa, 5))

    def _login_pyautogui(self, username, password, pin, pausa):
        import pyautogui

        # Senza accesso agli elementi nativi, ipotizziamo che il primo campo
        # sia già a fuoco. Sequenza: username TAB password [TAB pin] ENTER.
        pyautogui.typewrite(username, interval=0.03)
        time.sleep(pausa)
        pyautogui.press("tab")
        pyautogui.typewrite(password, interval=0.03)
        time.sleep(pausa)
        if pin:
            pyautogui.press("tab")
            pyautogui.typewrite(pin, interval=0.03)
            time.sleep(pausa)
        pyautogui.press("enter")
        time.sleep(min(self.config.get("attesa_login", 30), 5))

    # ------------------------------------------------------------------ #
    # Decifratura di un file .rcc
    # ------------------------------------------------------------------ #
    def decifra_file(self, percorso_rcc, password_ambiente, cartella_output):
        """
        Decifra/apre un file .rcc tramite il Desktop Telematico (Entratel) e
        restituisce il percorso del file .rel prodotto.

        Args:
            percorso_rcc (str): percorso del file .rcc cifrato.
            password_ambiente (str): password dell'ambiente di sicurezza.
            cartella_output (str): cartella in cui attendersi i file decifrati.

        Returns:
            str: percorso del file .rel decifrato.

        Raises:
            TimeoutAutomazione: se la decifratura non si completa in tempo.
            DesktopTelematicoError: per altri errori.
        """
        if not os.path.isfile(percorso_rcc):
            raise DesktopTelematicoError(
                "File non trovato: {}".format(percorso_rcc))

        _log(self.log_callback,
             "Decifratura di {} in corso…".format(os.path.basename(percorso_rcc)),
             "info")

        # File .rel/.rel.p7m già presenti prima della decifratura: servono per
        # capire quale file è stato appena prodotto.
        esistenti_prima = self._elenca_output(cartella_output, percorso_rcc)

        try:
            if self.motore == "pywinauto":
                self._decifra_pywinauto(percorso_rcc, password_ambiente)
            else:
                self._decifra_pyautogui(percorso_rcc, password_ambiente)
        except DesktopTelematicoError:
            raise
        except Exception as errore:
            raise DesktopTelematicoError(
                "Errore durante la decifratura: {}".format(errore))

        # Attesa della comparsa del file decifrato.
        prodotto = self._attendi_file_decifrato(
            cartella_output, percorso_rcc, esistenti_prima)
        if not prodotto:
            raise TimeoutAutomazione(
                "Il file decifrato non è stato prodotto entro il tempo "
                "previsto. Verifica la password dell'ambiente di sicurezza o "
                "completa l'operazione manualmente nel Desktop Telematico.")

        _log(self.log_callback,
             "File decifrato prodotto: {}".format(os.path.basename(prodotto)),
             "ok")
        return prodotto

    def _decifra_pywinauto(self, percorso_rcc, password_ambiente):
        # NOTA: il percorso esatto dei menu di Entratel dipende dalla versione.
        # Implementiamo un flusso generico: menu Ricevute -> Apri -> selezione
        # file -> inserimento password ambiente.
        titolo = self.config.get("titolo_finestra", ".*Desktop Telematico.*")
        finestra = self.app.window(title_re=titolo)
        pausa = self.config.get("pausa_tra_azioni", 1.5)

        # In assenza di identificatori stabili dei menu, l'automazione completa
        # non è garantita: segnaliamo che potrebbe servire l'intervento manuale.
        try:
            finestra.set_focus()
        except Exception:
            pass
        time.sleep(pausa)

        # Apertura della finestra di dialogo "Apri" (scorciatoia comune).
        finestra.type_keys("%a", set_foreground=True)  # Alt+A (Apri), se previsto
        time.sleep(pausa)

        # Inserimento del percorso del file nella dialog di apertura, se attiva.
        try:
            from pywinauto import Desktop
            dialog = Desktop(backend="uia").window(title_re=".*[Aa]pri.*")
            dialog.wait("visible", timeout=10)
            edit = dialog.child_window(control_type="Edit")
            edit.set_text(percorso_rcc)
            time.sleep(pausa)
            dialog.type_keys("{ENTER}")
        except Exception:
            # Se non riusciamo a pilotare la dialog, lo segnaliamo.
            raise DesktopTelematicoError(
                "Non è stato possibile pilotare automaticamente la finestra di "
                "apertura file di Entratel in questa versione. Completa "
                "l'apertura del file manualmente; il programma rileverà il "
                "file .rel prodotto.")

        # Inserimento della password dell'ambiente di sicurezza.
        time.sleep(pausa)
        try:
            from pywinauto import Desktop
            dlg_pwd = Desktop(backend="uia").window(title_re=".*[Pp]assword.*")
            dlg_pwd.wait("visible", timeout=15)
            campo = dlg_pwd.child_window(control_type="Edit")
            campo.set_text(password_ambiente)
            dlg_pwd.type_keys("{ENTER}")
        except Exception:
            # Alcune versioni non aprono una dialog separata: ignoriamo.
            pass

    def _decifra_pyautogui(self, percorso_rcc, password_ambiente):
        # In modalità pyautogui non possiamo navigare i menu in modo affidabile.
        # Avvisiamo che è necessaria assistenza manuale per i passaggi nei menu.
        raise DesktopTelematicoError(
            "La decifratura automatica completa richiede 'pywinauto' (Windows). "
            "Con il motore attuale ('pyautogui') apri manualmente il file .rcc "
            "in Entratel (menu Ricevute → Apri) inserendo la password "
            "dell'ambiente di sicurezza; il programma rileverà il file .rel "
            "prodotto nella cartella e proseguirà con la conversione in PDF.")

    # ------------------------------------------------------------------ #
    # Utilità per individuare i file decifrati
    # ------------------------------------------------------------------ #
    def _elenca_output(self, cartella_output, percorso_rcc):
        """Restituisce l'insieme dei file di output già presenti."""
        risultato = set()
        cartelle = {cartella_output, os.path.dirname(percorso_rcc)}
        for cartella in cartelle:
            if cartella and os.path.isdir(cartella):
                for est in self.config.get("estensioni_output", [".rel"]):
                    risultato.update(glob.glob(os.path.join(cartella, "*" + est)))
        return risultato

    def _attendi_file_decifrato(self, cartella_output, percorso_rcc,
                                esistenti_prima):
        """
        Attende che compaia un nuovo file decifrato (.rel) e lo restituisce.

        Returns:
            str|None: percorso del nuovo file, oppure None se scade il tempo.
        """
        timeout = self.config.get("attesa_decifratura", 120)
        nome_base = os.path.splitext(os.path.basename(percorso_rcc))[0]
        inizio = time.time()

        while time.time() - inizio < timeout:
            attuali = self._elenca_output(cartella_output, percorso_rcc)
            nuovi = attuali - esistenti_prima
            if nuovi:
                # Preferiamo un file con lo stesso nome base del .rcc.
                for percorso in nuovi:
                    if nome_base in os.path.basename(percorso):
                        return percorso
                # Altrimenti il più recente tra i nuovi.
                return max(nuovi, key=os.path.getmtime)
            time.sleep(2)

        return None

    # ------------------------------------------------------------------ #
    # Chiusura
    # ------------------------------------------------------------------ #
    def chiudi(self):
        """Chiude l'applicazione, se è stata avviata da questo modulo."""
        try:
            if self.motore == "pywinauto" and self.app is not None:
                self.app.kill(soft=True)
            elif self.processo is not None:
                self.processo.terminate()
        except Exception:
            pass
        _log(self.log_callback, "Sessione Desktop Telematico chiusa.", "info")


# --------------------------------------------------------------------------- #
# Funzione di alto livello usata dall'interfaccia
# --------------------------------------------------------------------------- #
def decifra_rcc(percorso_rcc, credenziali, cartella_output,
                config=None, log_callback=None, sessione=None):
    """
    Funzione di comodo che decifra un singolo file .rcc.

    Può riutilizzare una sessione (oggetto AutomazioneDesktopTelematico) già
    avviata e con login effettuato, per elaborare più file in sequenza senza
    riaprire ogni volta l'applicazione.

    Args:
        percorso_rcc (str): file .rcc da decifrare.
        credenziali (dict): {'username','password','pin'}.
        cartella_output (str): cartella di destinazione dei file .rel.
        config (dict|None): configurazione (se None viene caricata).
        log_callback (callable|None): funzione (messaggio, livello) per il log.
        sessione (AutomazioneDesktopTelematico|None): sessione da riutilizzare.

    Returns:
        tuple: (percorso_rel, sessione) dove 'sessione' può essere riutilizzata.
    """
    config = config or carica_config()
    if sessione is None:
        sessione = AutomazioneDesktopTelematico(config=config,
                                                log_callback=log_callback)
        sessione.verifica_prerequisiti()
        sessione.avvia_applicazione()
        sessione.effettua_login(
            credenziali.get("username", ""),
            credenziali.get("password", ""),
            credenziali.get("pin", ""),
        )

    percorso_rel = sessione.decifra_file(
        percorso_rcc,
        credenziali.get("password", ""),
        cartella_output,
    )
    return percorso_rel, sessione

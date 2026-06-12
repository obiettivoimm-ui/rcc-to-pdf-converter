# -*- coding: utf-8 -*-
"""
Gestione sicura delle credenziali Entratel
===========================================

Questo modulo si occupa di salvare, caricare ed eliminare in modo sicuro le
credenziali dell'ambiente di sicurezza Entratel necessarie all'automazione del
Desktop Telematico:

    - nome utente (username Entratel);
    - password dell'ambiente di sicurezza;
    - PIN.

Strategia di archiviazione (in ordine di preferenza):

1. **Portachiavi del sistema operativo** (consigliato e più sicuro):
   tramite la libreria ``keyring`` le credenziali vengono salvate nel
   "Gestione credenziali" di Windows, nel "Portachiavi" di macOS o nel
   keyring di Linux. La password NON viene mai scritta su file in chiaro.

2. **File cifrato locale** (ripiego, se il portachiavi non è disponibile):
   le credenziali vengono cifrate con AES (tramite ``cryptography``/Fernet)
   usando una chiave derivata da una *password principale* scelta dall'utente.
   Senza quella password il file non è leggibile.

Il modulo espone un'API semplice usata dall'interfaccia grafica.
"""

import base64
import json
import os
import sys


# Identificativi usati nel portachiavi di sistema
NOME_SERVIZIO = "ConvertitoreRCC_Entratel"
CHIAVE_USERNAME = "entratel_username"
CHIAVE_PASSWORD = "entratel_password"
CHIAVE_PIN = "entratel_pin"

# Percorso del file cifrato di ripiego
_CARTELLA_CONFIG = os.path.join(
    os.path.expanduser("~"), ".convertitore_rcc")
_FILE_CIFRATO = os.path.join(_CARTELLA_CONFIG, "credenziali.enc")
# File che indica quale metodo è stato usato per salvare ("keyring" o "file")
_FILE_METODO = os.path.join(_CARTELLA_CONFIG, "metodo.json")


class CredenzialiError(Exception):
    """Errore durante la gestione delle credenziali."""
    pass


# --------------------------------------------------------------------------- #
# Rilevamento dei backend disponibili
# --------------------------------------------------------------------------- #
def keyring_disponibile():
    """
    Restituisce True se è presente un portachiavi di sistema funzionante.

    Su molti server/ambienti headless il backend di keyring è "fail" e quindi
    non utilizzabile: in quel caso si ricade sul file cifrato.
    """
    try:
        import keyring
        from keyring.backends import fail
        backend = keyring.get_keyring()
        return not isinstance(backend, fail.Keyring)
    except Exception:
        return False


def _assicura_cartella_config():
    """Crea la cartella di configurazione con permessi ristretti."""
    if not os.path.isdir(_CARTELLA_CONFIG):
        os.makedirs(_CARTELLA_CONFIG, exist_ok=True)
    # Su sistemi POSIX limitiamo i permessi alla sola utenza corrente.
    if os.name == "posix":
        try:
            os.chmod(_CARTELLA_CONFIG, 0o700)
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# Cifratura del file di ripiego (Fernet con chiave derivata via PBKDF2)
# --------------------------------------------------------------------------- #
def _deriva_chiave(password_principale, salt):
    """Deriva una chiave Fernet a partire da una password principale e un salt."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=390000,
    )
    return base64.urlsafe_b64encode(kdf.derive(password_principale.encode("utf-8")))


def _salva_su_file_cifrato(credenziali, password_principale):
    """Cifra e salva le credenziali su file usando la password principale."""
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        raise CredenzialiError(
            "La libreria 'cryptography' non è installata. Esegui: "
            "pip install cryptography")

    _assicura_cartella_config()
    salt = os.urandom(16)
    chiave = _deriva_chiave(password_principale, salt)
    fernet = Fernet(chiave)
    dati = json.dumps(credenziali).encode("utf-8")
    token = fernet.encrypt(dati)

    # Il file contiene il salt (necessario per riderivare la chiave) + il token.
    with open(_FILE_CIFRATO, "wb") as f:
        f.write(salt + b"\n" + token)
    if os.name == "posix":
        try:
            os.chmod(_FILE_CIFRATO, 0o600)
        except OSError:
            pass


def _carica_da_file_cifrato(password_principale):
    """Decifra e restituisce le credenziali dal file cifrato."""
    try:
        from cryptography.fernet import Fernet, InvalidToken
    except ImportError:
        raise CredenzialiError(
            "La libreria 'cryptography' non è installata. Esegui: "
            "pip install cryptography")

    if not os.path.isfile(_FILE_CIFRATO):
        return None

    with open(_FILE_CIFRATO, "rb") as f:
        contenuto = f.read()

    try:
        salt, token = contenuto.split(b"\n", 1)
    except ValueError:
        raise CredenzialiError("Il file delle credenziali è danneggiato.")

    chiave = _deriva_chiave(password_principale, salt)
    fernet = Fernet(chiave)
    try:
        dati = fernet.decrypt(token)
    except InvalidToken:
        raise CredenzialiError(
            "Password principale errata: impossibile decifrare le credenziali.")
    return json.loads(dati.decode("utf-8"))


# --------------------------------------------------------------------------- #
# API pubblica
# --------------------------------------------------------------------------- #
def _scrivi_metodo(metodo):
    _assicura_cartella_config()
    with open(_FILE_METODO, "w", encoding="utf-8") as f:
        json.dump({"metodo": metodo}, f)


def _leggi_metodo():
    if os.path.isfile(_FILE_METODO):
        try:
            with open(_FILE_METODO, "r", encoding="utf-8") as f:
                return json.load(f).get("metodo")
        except (OSError, ValueError):
            return None
    return None


def credenziali_presenti():
    """Restituisce True se esistono credenziali salvate (con qualunque metodo)."""
    metodo = _leggi_metodo()
    if metodo == "keyring" and keyring_disponibile():
        try:
            import keyring
            return keyring.get_password(NOME_SERVIZIO, CHIAVE_USERNAME) is not None
        except Exception:
            return False
    if metodo == "file":
        return os.path.isfile(_FILE_CIFRATO)
    # Nessun metodo registrato: controlliamo comunque entrambe le fonti.
    if os.path.isfile(_FILE_CIFRATO):
        return True
    if keyring_disponibile():
        try:
            import keyring
            return keyring.get_password(NOME_SERVIZIO, CHIAVE_USERNAME) is not None
        except Exception:
            return False
    return False


def metodo_archiviazione():
    """Restituisce il metodo di archiviazione in uso ('keyring' o 'file')."""
    metodo = _leggi_metodo()
    if metodo:
        return metodo
    return "keyring" if keyring_disponibile() else "file"


def salva_credenziali(username, password, pin, password_principale=None):
    """
    Salva le credenziali Entratel in modo sicuro.

    Se è disponibile il portachiavi di sistema viene usato quello (e
    ``password_principale`` è ignorata). Altrimenti viene creato un file
    cifrato e ``password_principale`` è OBBLIGATORIA.

    Args:
        username (str): nome utente Entratel.
        password (str): password dell'ambiente di sicurezza.
        pin (str): PIN Entratel.
        password_principale (str|None): password per cifrare il file di ripiego.

    Raises:
        CredenzialiError: in caso di parametri mancanti o errori di salvataggio.
    """
    if not username or not password:
        raise CredenzialiError(
            "Nome utente e password sono obbligatori.")

    credenziali = {
        "username": username,
        "password": password,
        "pin": pin or "",
    }

    if keyring_disponibile():
        try:
            import keyring
            keyring.set_password(NOME_SERVIZIO, CHIAVE_USERNAME, username)
            keyring.set_password(NOME_SERVIZIO, CHIAVE_PASSWORD, password)
            keyring.set_password(NOME_SERVIZIO, CHIAVE_PIN, pin or "")
            _scrivi_metodo("keyring")
            return
        except Exception as errore:
            # Se il portachiavi fallisce, proviamo con il file cifrato.
            if not password_principale:
                raise CredenzialiError(
                    "Portachiavi non utilizzabile ({}). È necessaria una "
                    "password principale per salvare le credenziali in modo "
                    "cifrato.".format(errore))

    # Ripiego: file cifrato.
    if not password_principale:
        raise CredenzialiError(
            "Il portachiavi di sistema non è disponibile su questo computer. "
            "Inserisci una 'password principale' per cifrare e proteggere le "
            "credenziali sul disco.")
    _salva_su_file_cifrato(credenziali, password_principale)
    _scrivi_metodo("file")


def carica_credenziali(password_principale=None):
    """
    Carica le credenziali Entratel salvate.

    Args:
        password_principale (str|None): necessaria solo se le credenziali sono
            state salvate nel file cifrato.

    Returns:
        dict|None: dizionario con 'username', 'password', 'pin' oppure None se
            non sono presenti credenziali.

    Raises:
        CredenzialiError: se la password principale è errata o mancante quando
            richiesta.
    """
    metodo = metodo_archiviazione()

    if metodo == "keyring" and keyring_disponibile():
        try:
            import keyring
            username = keyring.get_password(NOME_SERVIZIO, CHIAVE_USERNAME)
            if username is None:
                return None
            return {
                "username": username,
                "password": keyring.get_password(NOME_SERVIZIO, CHIAVE_PASSWORD) or "",
                "pin": keyring.get_password(NOME_SERVIZIO, CHIAVE_PIN) or "",
            }
        except Exception as errore:
            raise CredenzialiError(
                "Errore nella lettura dal portachiavi: {}".format(errore))

    # File cifrato
    if not os.path.isfile(_FILE_CIFRATO):
        return None
    if not password_principale:
        raise CredenzialiError(
            "Le credenziali sono protette da una password principale. "
            "Inseriscila per poterle utilizzare.")
    return _carica_da_file_cifrato(password_principale)


def elimina_credenziali():
    """Elimina tutte le credenziali salvate (sia da portachiavi che da file)."""
    # Portachiavi
    if keyring_disponibile():
        try:
            import keyring
            for chiave in (CHIAVE_USERNAME, CHIAVE_PASSWORD, CHIAVE_PIN):
                try:
                    keyring.delete_password(NOME_SERVIZIO, chiave)
                except Exception:
                    pass
        except Exception:
            pass

    # File cifrato
    for percorso in (_FILE_CIFRATO, _FILE_METODO):
        if os.path.isfile(percorso):
            try:
                os.remove(percorso)
            except OSError:
                pass


def richiede_password_principale():
    """
    Indica se per le operazioni sulle credenziali serve una password principale.

    True quando il portachiavi di sistema NON è disponibile e quindi si usa il
    file cifrato.
    """
    return not keyring_disponibile()

# -*- coding: utf-8 -*-
"""
Modulo per l'estrazione del contenuto dai file .rcc dell'Agenzia delle Entrate.

I file .rcc sono contenitori (simili ad archivi compressi) usati dall'Agenzia
delle Entrate per le ricevute delle trasmissioni telematiche. A seconda di come
sono stati prodotti/salvati, il loro contenuto può essere:

    - un archivio ZIP che contiene uno o più file XML/REL;
    - dati compressi con gzip o zlib;
    - un file firmato digitalmente PKCS#7 (.p7m) che racchiude l'XML;
    - direttamente del testo XML.

ATTENZIONE: i file .rcc originali scaricati dal portale dell'Agenzia delle
Entrate sono spesso anche CIFRATI. La decifratura richiede l'ambiente di
sicurezza Entratel (chiavi personali + password) e il software "Desktop
Telematico". In quel caso questo programma NON può estrarre il contenuto e lo
segnala con un messaggio chiaro: il file va prima elaborato con Entratel per
ottenere il file .rel in chiaro.

Questo modulo applica in cascata diverse strategie di estrazione e restituisce
il contenuto XML trovato, oppure solleva un'eccezione descrittiva.
"""

import gzip
import io
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib


class RccExtractionError(Exception):
    """Errore generico durante l'estrazione di un file .rcc."""
    pass


class RccEncryptedError(RccExtractionError):
    """Sollevata quando il file risulta cifrato e non può essere aperto qui."""
    pass


# Sequenze di byte tipiche dei vari formati (utili per riconoscere il contenuto)
_ZIP_MAGIC = b"PK\x03\x04"
_GZIP_MAGIC = b"\x1f\x8b"


def _trova_xml_nel_testo(dati):
    """
    Cerca un blocco XML all'interno di una sequenza di byte.

    Restituisce il testo XML decodificato (str) se trovato, altrimenti None.
    """
    if not dati:
        return None

    # Proviamo a decodificare con le codifiche più comuni per i file dell'AdE.
    for codifica in ("utf-8", "latin-1", "windows-1252"):
        try:
            testo = dati.decode(codifica)
        except (UnicodeDecodeError, LookupError):
            continue

        # Individua la prima occorrenza di un tag XML di apertura.
        inizio = testo.find("<?xml")
        if inizio == -1:
            # Alcune ricevute non hanno la dichiarazione <?xml ...?> iniziale:
            # cerchiamo il primo tag radice plausibile.
            corrispondenza = re.search(r"<[A-Za-z_][\w:.-]*[\s>]", testo)
            if corrispondenza:
                inizio = corrispondenza.start()
            else:
                continue

        # Individua l'ultimo tag di chiusura per delimitare il blocco XML.
        fine = testo.rfind(">")
        if fine == -1 or fine <= inizio:
            continue

        candidato = testo[inizio:fine + 1].strip()
        if not candidato.startswith("<"):
            continue

        # Validazione: accettiamo il candidato solo se è XML ben formato.
        # Questo evita falsi positivi su dati casuali o cifrati che, decodificati
        # in latin-1, potrebbero contenere per caso sequenze simili a tag.
        if _e_xml_valido(candidato):
            return candidato

    return None


def _e_xml_valido(testo):
    """Restituisce True se 'testo' è un documento XML ben formato e non banale."""
    try:
        radice = ET.fromstring(testo)
    except ET.ParseError:
        return False
    # Scartiamo elementi "vuoti" privi di contenuto/figli/attributi che
    # potrebbero derivare da corrispondenze casuali (es. "<a>").
    if len(radice) == 0 and not radice.attrib and not (radice.text or "").strip():
        return False
    return True


def _estrai_da_zip(dati):
    """Estrae e concatena il contenuto XML/REL da un archivio ZIP in memoria."""
    parti = []
    with zipfile.ZipFile(io.BytesIO(dati)) as archivio:
        nomi = archivio.namelist()
        if not nomi:
            raise RccExtractionError("L'archivio ZIP interno è vuoto.")

        for nome in nomi:
            with archivio.open(nome) as f:
                contenuto = f.read()

            # Un elemento dell'archivio potrebbe essere a sua volta un .p7m.
            xml = _trova_xml_nel_testo(contenuto)
            if xml is None:
                xml = _estrai_da_p7m(contenuto)
            if xml:
                parti.append(xml)

    if not parti:
        raise RccExtractionError(
            "Nessun contenuto XML trovato all'interno dell'archivio."
        )
    return "\n\n".join(parti)


def _estrai_da_p7m(dati):
    """
    Estrae il contenuto XML da un file firmato PKCS#7 (.p7m).

    Restituisce il testo XML oppure None se non è un p7m valido / non contiene XML.
    """
    try:
        from asn1crypto import cms
    except ImportError:
        # Senza la libreria proviamo comunque a cercare l'XML "grezzo".
        return _trova_xml_nel_testo(dati)

    try:
        info = cms.ContentInfo.load(dati)
        contenuto_firmato = info["content"]
        dati_incapsulati = contenuto_firmato["encap_content_info"]["content"].native
        if isinstance(dati_incapsulati, str):
            dati_incapsulati = dati_incapsulati.encode("utf-8", errors="ignore")
        return _trova_xml_nel_testo(dati_incapsulati)
    except Exception:
        # Non è un p7m interpretabile: ultimo tentativo sul contenuto grezzo.
        return _trova_xml_nel_testo(dati)


def _sembra_cifrato(dati):
    """
    Euristica per capire se i dati sembrano cifrati.

    Un contenuto cifrato ha alta entropia e nessun marcatore di formato noto.
    Non è una verifica certa, ma evita di mostrare messaggi fuorvianti.
    """
    if len(dati) < 16:
        return False
    if dati.startswith(_ZIP_MAGIC) or dati.startswith(_GZIP_MAGIC):
        return False
    if _trova_xml_nel_testo(dati):
        return False

    # Calcolo dell'entropia di Shannon sui primi 4 KB.
    campione = dati[:4096]
    frequenze = [0] * 256
    for b in campione:
        frequenze[b] += 1

    import math
    totale = len(campione)
    entropia = 0.0
    for conteggio in frequenze:
        if conteggio:
            p = conteggio / totale
            entropia -= p * math.log2(p)

    # Entropia vicina a 8 bit/byte indica dati cifrati o già compressi/casuali.
    return entropia > 7.5


def estrai_xml_da_rcc(percorso_file):
    """
    Estrae il contenuto XML da un file .rcc.

    Applica in cascata diverse strategie di decompressione/estrazione.

    Args:
        percorso_file (str): percorso del file .rcc da elaborare.

    Returns:
        str: il contenuto XML estratto, ben formato come testo.

    Raises:
        RccEncryptedError: se il file risulta cifrato (serve Entratel).
        RccExtractionError: per qualsiasi altro problema di estrazione.
    """
    try:
        with open(percorso_file, "rb") as f:
            dati = f.read()
    except OSError as errore:
        raise RccExtractionError(
            "Impossibile leggere il file: {}".format(errore)
        )

    if not dati:
        raise RccExtractionError("Il file è vuoto.")

    # Strategia 1: il file è già XML in chiaro.
    xml = _trova_xml_nel_testo(dati)
    if xml:
        return xml

    # Strategia 2: archivio ZIP.
    if dati.startswith(_ZIP_MAGIC):
        return _estrai_da_zip(dati)

    # Strategia 3: dati compressi con gzip.
    if dati.startswith(_GZIP_MAGIC):
        try:
            decompressi = gzip.decompress(dati)
        except OSError as errore:
            raise RccExtractionError(
                "Errore durante la decompressione gzip: {}".format(errore)
            )
        xml = _trova_xml_nel_testo(decompressi)
        if xml:
            return xml
        # Il contenuto gzip potrebbe a sua volta essere uno ZIP o un p7m.
        if decompressi.startswith(_ZIP_MAGIC):
            return _estrai_da_zip(decompressi)
        xml = _estrai_da_p7m(decompressi)
        if xml:
            return xml

    # Strategia 4: flusso compresso con zlib (anche con vari offset iniziali).
    for offset in (0, 1, 2):
        try:
            decompressi = zlib.decompress(dati[offset:])
        except zlib.error:
            continue
        xml = _trova_xml_nel_testo(decompressi)
        if xml:
            return xml
        if decompressi.startswith(_ZIP_MAGIC):
            return _estrai_da_zip(decompressi)
        xml = _estrai_da_p7m(decompressi)
        if xml:
            return xml

    # Strategia 5: file firmato PKCS#7 (.p7m) non compresso.
    xml = _estrai_da_p7m(dati)
    if xml:
        return xml

    # Nessuna strategia ha funzionato: capiamo se è verosimilmente cifrato.
    if _sembra_cifrato(dati):
        raise RccEncryptedError(
            "Il file sembra CIFRATO. I file .rcc scaricati dal portale "
            "dell'Agenzia delle Entrate sono protetti e devono prima essere "
            "decifrati con il software 'Desktop Telematico' (applicazione "
            "Entratel) usando il proprio ambiente di sicurezza. Dopo la "
            "decifratura si ottiene un file .rel che questo programma è in "
            "grado di convertire in PDF."
        )

    raise RccExtractionError(
        "Formato non riconosciuto: impossibile individuare contenuto XML nel file."
    )

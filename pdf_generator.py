# -*- coding: utf-8 -*-
"""
Modulo per la generazione del file PDF a partire dal contenuto XML estratto
da un file .rcc.

Il PDF prodotto è pensato per essere leggibile anche da utenti non tecnici:
oltre al contenuto XML formattato in modo ordinato, viene generata una tabella
riepilogativa "chiave / valore" con i dati principali presenti nella ricevuta.
"""

import datetime
import os
import xml.dom.minidom as minidom
import xml.etree.ElementTree as ET

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Preformatted,
)


class PdfGenerationError(Exception):
    """Errore durante la generazione del PDF."""
    pass


def _xml_formattato(testo_xml):
    """
    Restituisce l'XML "abbellito" (indentato) per una lettura ordinata.

    Se l'XML non è perfettamente valido, viene restituito il testo originale
    in modo da non bloccare comunque la creazione del PDF.
    """
    try:
        dom = minidom.parseString(testo_xml)
        bello = dom.toprettyxml(indent="  ")
        # Rimuove le righe vuote in eccesso prodotte da toprettyxml.
        righe = [r for r in bello.splitlines() if r.strip()]
        return "\n".join(righe)
    except Exception:
        return testo_xml


def _estrai_coppie_chiave_valore(testo_xml):
    """
    Estrae dall'XML una lista di coppie (etichetta, valore) leggibili.

    Vengono raccolti gli elementi foglia (senza figli) con del testo e gli
    attributi significativi, così da costruire una tabella riepilogativa.
    """
    coppie = []
    try:
        radice = ET.fromstring(testo_xml)
    except ET.ParseError:
        return coppie

    def _nome_tag(tag):
        # Rimuove l'eventuale namespace tra parentesi graffe: {ns}Nome -> Nome
        return tag.split("}")[-1] if "}" in tag else tag

    def _percorri(elemento, prefisso):
        nome = _nome_tag(elemento.tag)
        etichetta = "{} > {}".format(prefisso, nome) if prefisso else nome

        # Attributi dell'elemento.
        for attr_nome, attr_valore in elemento.attrib.items():
            if attr_valore and attr_valore.strip():
                coppie.append(
                    ("{} [{}]".format(etichetta, _nome_tag(attr_nome)),
                     attr_valore.strip())
                )

        figli = list(elemento)
        testo = (elemento.text or "").strip()
        if not figli and testo:
            coppie.append((etichetta, testo))

        for figlio in figli:
            _percorri(figlio, etichetta)

    _percorri(radice, "")
    return coppie


def genera_pdf_da_xml(testo_xml, percorso_pdf, nome_file_origine):
    """
    Genera un file PDF a partire dal contenuto XML.

    Args:
        testo_xml (str): contenuto XML estratto dal file .rcc.
        percorso_pdf (str): percorso completo del PDF da creare.
        nome_file_origine (str): nome del file .rcc di origine (per intestazione).

    Raises:
        PdfGenerationError: in caso di errore nella creazione del PDF.
    """
    try:
        documento = SimpleDocTemplate(
            percorso_pdf,
            pagesize=A4,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
            leftMargin=1.8 * cm,
            rightMargin=1.8 * cm,
            title="Ricevuta Agenzia delle Entrate",
            author="Convertitore RCC in PDF",
        )

        stili = getSampleStyleSheet()
        stile_titolo = ParagraphStyle(
            "TitoloDoc",
            parent=stili["Title"],
            fontSize=18,
            textColor=colors.HexColor("#0b3d6b"),
            alignment=TA_CENTER,
        )
        stile_sottotitolo = ParagraphStyle(
            "Sottotitolo",
            parent=stili["Normal"],
            fontSize=9,
            textColor=colors.grey,
            alignment=TA_CENTER,
        )
        stile_sezione = ParagraphStyle(
            "Sezione",
            parent=stili["Heading2"],
            fontSize=13,
            textColor=colors.HexColor("#0b3d6b"),
            spaceBefore=14,
            spaceAfter=6,
        )
        stile_cella = ParagraphStyle(
            "Cella",
            parent=stili["Normal"],
            fontSize=8.5,
            leading=11,
        )
        stile_cella_grassetto = ParagraphStyle(
            "CellaGrassetto",
            parent=stile_cella,
            fontName="Helvetica-Bold",
        )

        elementi = []

        # --- Intestazione ---
        elementi.append(Paragraph("Ricevuta Agenzia delle Entrate", stile_titolo))
        elementi.append(Spacer(1, 0.2 * cm))
        ora = datetime.datetime.now().strftime("%d/%m/%Y alle %H:%M")
        elementi.append(Paragraph(
            "File di origine: <b>{}</b><br/>Documento generato il {}".format(
                _escape(nome_file_origine), ora),
            stile_sottotitolo,
        ))
        elementi.append(Spacer(1, 0.4 * cm))

        # --- Tabella riepilogativa dei dati principali ---
        coppie = _estrai_coppie_chiave_valore(testo_xml)
        if coppie:
            elementi.append(Paragraph("Dati principali della ricevuta", stile_sezione))
            righe_tabella = [[
                Paragraph("<b>Campo</b>", stile_cella_grassetto),
                Paragraph("<b>Valore</b>", stile_cella_grassetto),
            ]]
            for etichetta, valore in coppie:
                righe_tabella.append([
                    Paragraph(_escape(etichetta), stile_cella),
                    Paragraph(_escape(valore), stile_cella),
                ])

            tabella = Table(righe_tabella, colWidths=[7.5 * cm, 9.5 * cm], repeatRows=1)
            tabella.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b3d6b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b0b0b0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                 [colors.white, colors.HexColor("#eef3f8")]),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]))
            elementi.append(tabella)

        # --- Contenuto XML completo e formattato ---
        elementi.append(Paragraph("Contenuto XML completo", stile_sezione))
        stile_xml = ParagraphStyle(
            "XmlMono",
            parent=stili["Code"],
            fontName="Courier",
            fontSize=7.5,
            leading=9.5,
        )
        xml_bello = _xml_formattato(testo_xml)
        elementi.append(Preformatted(xml_bello, stile_xml))

        documento.build(elementi)

    except Exception as errore:
        raise PdfGenerationError(
            "Errore durante la creazione del PDF: {}".format(errore)
        )


def _escape(testo):
    """Esegue l'escape dei caratteri speciali per i Paragraph di reportlab."""
    if testo is None:
        return ""
    return (str(testo)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;"))


def costruisci_nome_pdf(percorso_rcc, cartella_output):
    """
    Costruisce il percorso del PDF di output a partire dal file .rcc.

    Es: 'ricevuta.rcc' -> '<cartella_output>/ricevuta.pdf'
    """
    nome_base = os.path.splitext(os.path.basename(percorso_rcc))[0]
    return os.path.join(cartella_output, nome_base + ".pdf")

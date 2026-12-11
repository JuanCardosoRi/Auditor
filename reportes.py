from datetime import datetime
from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)


def generar_reporte_pdf(resultados, nombre_referencia):
    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida,
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.65 * inch,
        title="Reporte de auditoría documental",
        author="Auditoría documental local",
    )
    estilos = getSampleStyleSheet()
    estilos.add(
        ParagraphStyle(
            name="TituloAuditoria",
            parent=estilos["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#18324f"),
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=24,
            spaceAfter=8,
        )
    )
    estilos.add(
        ParagraphStyle(
            name="EncabezadoAuditoria",
            parent=estilos["Heading2"],
            textColor=colors.HexColor("#18324f"),
            fontSize=11,
            leading=15,
            spaceBefore=12,
            spaceAfter=5,
        )
    )
    estilos.add(
        ParagraphStyle(
            name="TextoAuditoria",
            parent=estilos["BodyText"],
            fontSize=8.5,
            leading=12,
            wordWrap="CJK",
        )
    )
    elementos = [
        Paragraph("Reporte de auditoría documental", estilos["TituloAuditoria"]),
        Paragraph(
            f"Generado localmente: {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')}",
            estilos["BodyText"],
        ),
        Paragraph(f"Documento de referencia: {escape(nombre_referencia)}", estilos["BodyText"]),
        Spacer(1, 0.18 * inch),
    ]

    encabezado = ["Estado", "Documento evaluado", "Criterio", "Resultado"]
    filas = [[Paragraph(escape(valor), estilos["TextoAuditoria"]) for valor in encabezado]]
    for resultado in resultados:
        filas.append(
            [
                Paragraph(escape(resultado.get("estado", "").replace("_", " ").upper()), estilos["TextoAuditoria"]),
                Paragraph(escape(resultado.get("documento", "")), estilos["TextoAuditoria"]),
                Paragraph(escape(resultado.get("criterio", "")), estilos["TextoAuditoria"]),
                Paragraph(escape(resultado.get("detalle", "")), estilos["TextoAuditoria"]),
            ]
        )

    tabla = LongTable(filas, colWidths=[0.85 * inch, 1.4 * inch, 1.7 * inch, 3.0 * inch], repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f6")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#18324f")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d5dee8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elementos.append(tabla)

    for numero, resultado in enumerate(resultados, start=1):
        elementos.append(Paragraph(f"{numero}. {escape(resultado.get('documento', ''))}", estilos["EncabezadoAuditoria"]))
        elementos.append(Paragraph(f"<b>Criterio:</b> {escape(resultado.get('criterio', ''))}", estilos["TextoAuditoria"]))
        elementos.append(Paragraph(f"<b>Detalle:</b> {escape(resultado.get('detalle', ''))}", estilos["TextoAuditoria"]))
        elementos.append(
            Paragraph(
                f"<b>Evidencia en referencia:</b> {escape(resultado.get('evidencia_referencia', '')) or 'No indicada'}",
                estilos["TextoAuditoria"],
            )
        )
        elementos.append(
            Paragraph(
                f"<b>Evidencia evaluada:</b> {escape(resultado.get('evidencia_evaluada', '')) or 'No indicada'}",
                estilos["TextoAuditoria"],
            )
        )
        elementos.append(Spacer(1, 0.08 * inch))

    documento.build(elementos)
    return salida.getvalue()

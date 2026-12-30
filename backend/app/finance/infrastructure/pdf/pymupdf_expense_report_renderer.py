from decimal import Decimal

import pymupdf

from app.finance.domain.models.expense_report import ExpenseReportDocument, ExpenseReportLine
from app.finance.domain.services.expense_report_renderer import ExpenseReportRenderer

PAGE_WIDTH, PAGE_HEIGHT = pymupdf.paper_size("a4")
MARGIN = 40
FOOTER_HEIGHT = 40
CONTENT_BOTTOM = PAGE_HEIGHT - MARGIN - FOOTER_HEIGHT
DARK_BLUE = (0, 0, 0.55)
GREY = (0.95, 0.95, 0.95)
FONT = "notos"
BOLD = "notosbo"
# Noto Sans (pymupdf-fonts) covers €, accents and every Latin character; base-14 Helvetica does not.
_FONT_BUFFERS = {FONT: pymupdf.Font(FONT).buffer, BOLD: pymupdf.Font(BOLD).buffer}


def _new_page(pdf: pymupdf.Document) -> pymupdf.Page:
    page = pdf.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    for name, buffer in _FONT_BUFFERS.items():
        page.insert_font(fontname=name, fontbuffer=buffer)
    return page


def _euros(amount: Decimal) -> str:
    return f"{amount:.2f} €"


def _date(value) -> str:
    return value.strftime("%d/%m/%Y")


def _rgb(color: str) -> tuple[float, ...] | None:
    """`#rrggbb` as PyMuPDF wants it."""
    return tuple(int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)) if color else None


class PyMuPdfExpenseReportRenderer(ExpenseReportRenderer):
    """Renders the « Note de frais » PDF: a summary table, then one section per proof with its pages.

    Every page gets the legacy footer: report number + generation date, page n/N, member + project.
    """

    def render(self, document: ExpenseReportDocument) -> bytes:
        pdf = pymupdf.open()
        self._summary(pdf, document)
        for line in document.lines:
            self._proof_section(pdf, line, _rgb(document.letterhead.color) or DARK_BLUE)
        self._footers(pdf, document)
        return pdf.tobytes(deflate=True, garbage=3)

    # ── Summary ───────────────────────────────────────────
    def _summary(self, pdf: pymupdf.Document, document: ExpenseReportDocument) -> None:
        page = _new_page(pdf)
        page.insert_text(
            (MARGIN, MARGIN + 24),
            f"Note de frais n°{document.report_number}",
            fontname=BOLD,
            fontsize=22,
            color=_rgb(document.letterhead.color) or DARK_BLUE,
        )
        page.insert_text(
            (MARGIN, MARGIN + 50),
            f"Projet : {document.event_name} - {document.edition_name}",
            fontname=BOLD,
            fontsize=11,
        )
        page.insert_text(
            (MARGIN, MARGIN + 68),
            f"Date : {document.generated_at.strftime('%d/%m/%Y - %H:%M')}",
            fontname=FONT,
            fontsize=10,
        )
        page.insert_text(
            (MARGIN, MARGIN + 86),
            f"Organisation : {document.letterhead.organization_name}",
            fontname=FONT,
            fontsize=10,
        )
        if document.letterhead.logo:
            page.insert_image(
                pymupdf.Rect(PAGE_WIDTH - MARGIN - 90, MARGIN, PAGE_WIDTH - MARGIN, MARGIN + 90),
                stream=document.letterhead.logo,
                keep_proportion=True,
            )

        box = pymupdf.Rect(MARGIN, MARGIN + 105, PAGE_WIDTH - MARGIN, MARGIN + 140)
        page.draw_rect(box, color=(0, 0, 0), width=2)
        page.insert_textbox(box + (0, 8, 0, 0), document.member_name, fontname=BOLD, fontsize=16, align=1)

        columns = [
            (MARGIN, 70, "Date"),
            (MARGIN + 70, 100, "Pôle"),
            (MARGIN + 170, 100, "Type"),
            (MARGIN + 270, 175, "Description"),
            (MARGIN + 445, PAGE_WIDTH - 2 * MARGIN - 445, "Montant"),
        ]
        y = MARGIN + 165
        for x, width, title in columns:
            page.insert_textbox(pymupdf.Rect(x + 4, y, x + width, y + 18), title, fontname=BOLD, fontsize=10)
        y += 20

        for index, line in enumerate(document.lines):
            row_height = 22 if len(line.description) <= 34 else 34
            if y + row_height > CONTENT_BOTTOM - 40:
                page = _new_page(pdf)
                y = MARGIN
            if index % 2 == 0:
                page.draw_rect(
                    pymupdf.Rect(MARGIN, y, PAGE_WIDTH - MARGIN, y + row_height), color=None, fill=GREY
                )
            values = [
                _date(line.date),
                line.department_name,
                line.expense_type_name,
                line.description,
                _euros(line.amount),
            ]
            for (x, width, _), value in zip(columns, values, strict=True):
                page.insert_textbox(
                    pymupdf.Rect(x + 4, y + 5, x + width - 2, y + row_height),
                    value,
                    fontname=FONT,
                    fontsize=9,
                )
            y += row_height

        y += 12
        page.insert_textbox(
            pymupdf.Rect(MARGIN, y, MARGIN + 440, y + 24), "TOTAL", fontname=BOLD, fontsize=14, align=2
        )
        page.insert_textbox(
            pymupdf.Rect(MARGIN + 449, y, PAGE_WIDTH - MARGIN, y + 24),
            _euros(document.total_amount),
            fontname=BOLD,
            fontsize=14,
        )

    # ── One section per proof ─────────────────────────────
    def _proof_section(
        self, pdf: pymupdf.Document, line: ExpenseReportLine, color: tuple[float, ...]
    ) -> None:
        page = _new_page(pdf)
        page.draw_line((MARGIN, MARGIN), (PAGE_WIDTH - MARGIN, MARGIN), width=4)
        page.insert_textbox(
            pymupdf.Rect(MARGIN, MARGIN + 8, PAGE_WIDTH - MARGIN - 130, MARGIN + 48),
            line.description,
            fontname=BOLD,
            fontsize=14,
        )
        page.insert_textbox(
            pymupdf.Rect(PAGE_WIDTH - MARGIN - 130, MARGIN + 8, PAGE_WIDTH - MARGIN, MARGIN + 40),
            _euros(line.amount),
            fontname=BOLD,
            fontsize=20,
            color=color,
            align=2,
        )
        y = MARGIN + 56
        for label, value in (
            ("Pôle", line.department_name),
            ("Type", line.expense_type_name),
            ("Date", _date(line.date)),
        ):
            page.insert_text((MARGIN, y), f"{label} ", fontname=FONT, fontsize=10)
            page.insert_text((MARGIN + 35, y), value, fontname=BOLD, fontsize=10)
            y += 16
        page.insert_text((MARGIN, y), "Commentaire compta", fontname=BOLD, fontsize=10)
        y += 4
        page.insert_textbox(
            pymupdf.Rect(MARGIN, y, PAGE_WIDTH - MARGIN, y + 40),
            line.comment or "-",
            fontname=FONT,
            fontsize=10,
        )
        y += 44
        page.draw_line((MARGIN, y), (PAGE_WIDTH - MARGIN, y), width=1)
        y += 10

        count = len(line.page_images)
        for index, image in enumerate(line.page_images):
            if index > 0:
                page = _new_page(pdf)
                y = MARGIN
            page.insert_text((MARGIN, y + 10), f"Image {index + 1} de {count}", fontname=FONT, fontsize=9)
            page.insert_image(
                pymupdf.Rect(MARGIN, y + 20, PAGE_WIDTH - MARGIN, CONTENT_BOTTOM),
                stream=image,
                keep_proportion=True,
            )

    # ── Footers ───────────────────────────────────────────
    @staticmethod
    def _footers(pdf: pymupdf.Document, document: ExpenseReportDocument) -> None:
        total = pdf.page_count
        top = PAGE_HEIGHT - MARGIN - FOOTER_HEIGHT + 12
        generated = document.generated_at.strftime("%d/%m/%Y")
        left = f"Note de frais n°{document.report_number}\nGénérée le {generated}"
        right = f"{document.member_name}\n{document.event_name} - {document.edition_name}"
        third = (PAGE_WIDTH - 2 * MARGIN) / 3
        for number, page in enumerate(pdf, start=1):
            page.draw_line(
                (MARGIN, top - 6), (PAGE_WIDTH - MARGIN, top - 6), width=0.5, color=(0.6, 0.6, 0.6)
            )
            page.insert_textbox(
                pymupdf.Rect(MARGIN, top, MARGIN + third, top + 30), left, fontname=FONT, fontsize=8
            )
            page.insert_textbox(
                pymupdf.Rect(MARGIN + third, top, MARGIN + 2 * third, top + 30),
                f"Page {number} sur {total}",
                fontname=FONT,
                fontsize=8,
                align=1,
            )
            page.insert_textbox(
                pymupdf.Rect(MARGIN + 2 * third, top, PAGE_WIDTH - MARGIN, top + 30),
                right,
                fontname=FONT,
                fontsize=8,
                align=2,
            )

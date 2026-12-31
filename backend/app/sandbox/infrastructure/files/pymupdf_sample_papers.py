from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf
from anyio import to_thread

from app.sandbox.domain.services.ports import SamplePapers

_TEXT, _BOLD = "notos", "notosbo"
_FONTS = {name: pymupdf.Font(name) for name in (_TEXT, _BOLD)}
_INK = (0.15, 0.15, 0.2)
_PALE = (0.82, 0.82, 0.85)
_VAT = Decimal("1.20")


def _euros(amount: Decimal) -> str:
    return f"{amount:.2f} €".replace(".", ",")


class _Page:
    def __init__(self, width: float, height: float, margin: float):
        self.document = pymupdf.open()
        self._page = self.document.new_page(width=width, height=height)
        self._width, self._margin = width, margin
        # Nobody must take it for a real one.
        mark, size = "SPÉCIMEN", width / 5.5
        x = (width - _FONTS[_BOLD].text_length(mark, size)) / 2
        turned = (pymupdf.Point(width / 2, height * 0.57), pymupdf.Matrix(1, 1).prerotate(35))
        self._write(x, height * 0.6, mark, size, _BOLD, _PALE, turned)

    def _write(self, x: float, y: float, text: str, size: float, font: str, color=_INK, morph=None) -> None:
        writer = pymupdf.TextWriter(self._page.rect)
        writer.append((x, y), text, font=_FONTS[font], fontsize=size)
        writer.write_text(self._page, color=color, morph=morph)

    def left(self, y: float, text: str, size: float, font: str = _TEXT) -> None:
        self._write(self._margin, y, text, size, font)

    def right(self, y: float, text: str, size: float, font: str = _TEXT) -> None:
        x = self._width - self._margin - _FONTS[font].text_length(text, size)
        self._write(x, y, text, size, font)

    def center(self, y: float, text: str, size: float, font: str = _TEXT) -> None:
        x = (self._width - _FONTS[font].text_length(text, size)) / 2
        self._write(x, y, text, size, font)

    def rule(self, y: float) -> None:
        self._page.draw_line((self._margin, y), (self._width - self._margin, y), color=_INK, width=0.6)


class PyMuPdfSamplePapers(SamplePapers):
    def __init__(self, pictures: Path):
        self._pictures = pictures

    async def receipt(self, shop: str, day: date, label: str, amount: Decimal) -> bytes:
        return await to_thread.run_sync(self._receipt, shop, day, label, amount)

    @staticmethod
    def _receipt(shop: str, day: date, label: str, amount: Decimal) -> bytes:
        page = _Page(width=240, height=330, margin=20)
        page.center(42, shop, 14, _BOLD)
        page.center(58, "Magasin fictif", 8)
        page.center(82, f"Le {day:%d/%m/%Y}", 9)
        page.rule(98)
        page.left(120, label, 9)
        page.right(140, _euros(amount), 9)
        page.rule(158)
        page.left(182, "TOTAL TTC", 12, _BOLD)
        page.right(182, _euros(amount), 12, _BOLD)
        page.left(200, "dont TVA 20 %", 8)
        page.right(200, _euros(amount - amount / _VAT), 8)
        page.left(222, "Carte bancaire", 9)
        page.center(296, "Merci de votre visite", 9)
        return page.document[0].get_pixmap(dpi=180).tobytes("jpeg", jpg_quality=80)

    async def invoice(self, shop: str, day: date, label: str, amount: Decimal) -> bytes:
        return await to_thread.run_sync(self._invoice, shop, day, label, amount)

    @staticmethod
    def _invoice(shop: str, day: date, label: str, amount: Decimal) -> bytes:
        page = _Page(*pymupdf.paper_size("a5"), margin=36)
        page.left(60, shop, 18, _BOLD)
        page.left(76, "Entreprise fictive", 9)
        page.right(60, "FACTURE", 14, _BOLD)
        page.right(76, f"Le {day:%d/%m/%Y}", 9)
        page.left(130, "Désignation", 9, _BOLD)
        page.right(130, "Montant HT", 9, _BOLD)
        page.rule(138)
        page.left(158, label, 10)
        page.right(158, _euros(amount / _VAT), 10)
        page.rule(176)
        page.left(200, "TVA 20 %", 10)
        page.right(200, _euros(amount - amount / _VAT), 10)
        page.left(226, "Total TTC", 13, _BOLD)
        page.right(226, _euros(amount), 13, _BOLD)
        page.left(262, "Facture acquittée", 9)
        # Only the letters it uses: whole fonts would weigh more than everything else.
        page.document.subset_fonts()
        return page.document.tobytes(deflate=True, garbage=3)

    async def picture(self, name: str) -> bytes:
        return await to_thread.run_sync((self._pictures / name).read_bytes)

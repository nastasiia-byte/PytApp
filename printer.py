"""Сервіс Printer: формує PDF-файл із меню кав'ярні.

Що вміє:
  * створювати PDF-файл (fpdf2);
  * виводити список позицій у таблиці (pandas);
  * показувати статус позицій (В наявності / Нема кавусі);
  * додавати QR-код (qrcode);
  * зберігати PDF у файл.
"""
import unicodedata
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
import qrcode
from fpdf import FPDF

TITLE = "Меню котячої кав'ярні"
HEADINGS = ["№", "Назва", "Ціна, грн", "Знижка", "До сплати, грн", "Статус"]
WIDTHS = [10, 70, 25, 20, 30, 35]  # разом 190 мм (A4 мінус поля)
ROW_H = 8
QR_MAX_CHARS = 500  # кирилиця в QR займає по 2 байти, тож текст обмежуємо

# Шрифт із кирилицею потрібен, бо стандартні шрифти fpdf її не вміють.
FONT_DIRS = [
    Path(__file__).with_name("fonts"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts/Supplemental"),
    Path("/System/Library/Fonts"),
    Path.home() / "Library" / "Fonts",
    Path("C:/Windows/Fonts"),
]
FONT_FILES = [
    ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    ("Arial.ttf", "Arial Bold.ttf"),
    ("arial.ttf", "arialbd.ttf"),
    ("Arial Unicode.ttf", None),
]


def find_font():
    """Повертає (звичайний, жирний) шрифти або кидає RuntimeError."""
    for folder in FONT_DIRS:
        for regular, bold in FONT_FILES:
            reg_path = folder / regular
            if reg_path.exists():
                bold_path = folder / bold if bold else reg_path
                return reg_path, bold_path if bold_path.exists() else reg_path
    raise RuntimeError(
        "не знайдено шрифт із кирилицею. Покладіть DejaVuSans.ttf "
        "(і DejaVuSans-Bold.ttf) у папку fonts поруч із printer.py"
    )


def clean_text(text):
    """Прибирає емодзі та службові символи, яких нема в шрифті."""
    out = []
    for ch in str(text):
        if ord(ch) > 0xFFFF or ch == "\ufe0f":
            continue
        if unicodedata.category(ch) in ("So", "Cf"):
            continue
        out.append(ch)
    return " ".join("".join(out).split())


def fmt(price):
    return f"{price:.2f}".rstrip("0").rstrip(".")


def final_price(item):
    return round(item["price"] * (1 - item["discount"] / 100), 2)


class MenuPDF(FPDF):
    FAMILY = "MenuFont"

    def __init__(self, regular, bold):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.add_font(self.FAMILY, "", str(regular))
        self.add_font(self.FAMILY, "B", str(bold))
        self.set_margins(10, 10, 10)
        self.set_auto_page_break(True, margin=18)
        self.alias_nb_pages()

    def footer(self):
        self.set_y(-12)
        self.set_font(self.FAMILY, "", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, f"Сторінка {self.page_no()}/{{nb}}", align="C")


class Printer:
    """Формує PDF зі списку позицій меню.

    items   — список позицій (як повертає taskhub.load_items());
    only    — None / "available" / "sold_out" (фільтр за статусом);
    qr_data — текст або посилання для QR-коду (за замовчуванням — саме меню).
    """

    def __init__(self, items, only=None, qr_data=None, title=TITLE):
        self.items = items
        self.only = only
        self.qr_data = (qr_data or "").strip() or None
        self.title = title
        self.created = datetime.now()

    # --- дані -----------------------------------------------------------
    def dataframe(self):
        rows = []
        for i, it in enumerate(self.items, 1):
            if self.only == "available" and it["sold_out"]:
                continue
            if self.only == "sold_out" and not it["sold_out"]:
                continue
            rows.append({
                "№": i,
                "Назва": clean_text(it["name"]),
                "Ціна, грн": fmt(it["price"]),
                "Знижка": f"-{it['discount']}%" if it["discount"] else "",
                "До сплати, грн": fmt(final_price(it)),
                "Статус": "Нема кавусі" if it["sold_out"] else "В наявності",
            })
        return pd.DataFrame(rows, columns=HEADINGS)

    # --- QR-код ---------------------------------------------------------
    def qr_payload(self, df):
        if self.qr_data:
            return self.qr_data
        lines = [f"{self.title}, {self.created:%d.%m.%Y}"]
        for _, r in df.iterrows():
            lines.append(f"{r['№']}. {r['Назва']} — {r['До сплати, грн']} грн")
        return "\n".join(lines)[:QR_MAX_CHARS]

    def make_qr(self, df):
        qr = qrcode.QRCode(
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=6,
            border=2,
        )
        qr.add_data(self.qr_payload(df))
        qr.make(fit=True)
        buf = BytesIO()
        qr.make_image(fill_color="black", back_color="white").save(buf)
        buf.seek(0)
        return buf

    # --- PDF ------------------------------------------------------------
    def _fit(self, pdf, text, width):
        text = str(text)
        limit = width - 2
        if pdf.get_string_width(text) <= limit:
            return text
        while text and pdf.get_string_width(text + "…") > limit:
            text = text[:-1]
        return text + "…"

    def _table_header(self, pdf):
        pdf.set_font(pdf.FAMILY, "B", 10)
        pdf.set_fill_color(110, 70, 40)
        pdf.set_text_color(255, 255, 255)
        for width, head in zip(WIDTHS, HEADINGS):
            pdf.cell(width, ROW_H, head, border=1, align="C", fill=True)
        pdf.ln(ROW_H)

    def _table_row(self, pdf, row, zebra):
        pdf.set_font(pdf.FAMILY, "", 10)
        pdf.set_fill_color(248, 240, 230)
        for width, head in zip(WIDTHS, HEADINGS):
            value = row[head]
            if head == "Статус":
                sold_out = value == "Нема кавусі"
                pdf.set_text_color(*((198, 40, 40) if sold_out else (26, 127, 55)))
            else:
                pdf.set_text_color(30, 30, 30)
            text = self._fit(pdf, value, width) if head == "Назва" else str(value)
            align = "L" if head == "Назва" else "C"
            pdf.cell(width, ROW_H, text, border=1, align=align, fill=zebra)
        pdf.ln(ROW_H)

    def render(self):
        df = self.dataframe()
        if df.empty:
            raise ValueError("немає позицій для друку (перевірте фільтр)")
        regular, bold = find_font()
        pdf = MenuPDF(regular, bold)
        pdf.add_page()

        pdf.set_font(pdf.FAMILY, "B", 18)
        pdf.set_text_color(110, 70, 40)
        pdf.cell(0, 12, clean_text(self.title), align="C")
        pdf.ln(12)

        pdf.set_font(pdf.FAMILY, "", 10)
        pdf.set_text_color(90, 90, 90)
        available = int((df["Статус"] == "В наявності").sum())
        discounted = int((df["Знижка"] != "").sum())
        pdf.cell(
            0, 6,
            f"Сформовано: {self.created:%d.%m.%Y %H:%M}  |  Позицій: {len(df)}  |  "
            f"В наявності: {available}  |  Зі знижкою: {discounted}",
            align="C",
        )
        pdf.ln(10)

        self._table_header(pdf)
        for n, (_, row) in enumerate(df.iterrows()):
            if pdf.will_page_break(ROW_H):
                pdf.add_page()
                self._table_header(pdf)
            self._table_row(pdf, row, zebra=n % 2 == 1)

        # QR-код після таблиці
        if pdf.will_page_break(50):
            pdf.add_page()
        y = pdf.get_y() + 8
        pdf.image(self.make_qr(df), x=10, y=y, w=38)
        pdf.set_xy(52, y + 6)
        pdf.set_font(pdf.FAMILY, "B", 11)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 6, "QR-код")
        pdf.set_xy(52, y + 13)
        pdf.set_font(pdf.FAMILY, "", 9)
        pdf.set_text_color(90, 90, 90)
        note = clean_text(self.qr_data) if self.qr_data else "Містить поточне меню та ціни."
        pdf.multi_cell(0, 5, note[:200])
        return pdf

    def to_bytes(self):
        return bytes(self.render().output())

    def save(self, path):
        path = Path(path)
        if path.suffix.lower() != ".pdf":
            path = path.with_suffix(".pdf")
        data = self.to_bytes()
        path.write_bytes(data)
        return path

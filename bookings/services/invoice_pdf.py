from io import BytesIO
import logging
import os
from datetime import date
from decimal import Decimal, InvalidOperation

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    Flowable,
)

logger = logging.getLogger(__name__)

FULL_WIDTH = 523
PAGE_LEFT_MARGIN = PAGE_RIGHT_MARGIN = PAGE_TOP_MARGIN = PAGE_BOTTOM_MARGIN = 36

TITLE_COLOR = colors.HexColor("#0f172a")
TEXT_COLOR = colors.HexColor("#111827")
MUTED_COLOR = colors.HexColor("#64748b")
BORDER_COLOR = colors.HexColor("#e5e7eb")
LIGHT_BG = colors.HexColor("#f8fafc")
ACCENT_COLOR = colors.HexColor("#1e40af")
LINK_COLOR = colors.HexColor("#1d4ed8")

logger = logging.getLogger(__name__)


def get_invoice_number(booking, site_settings):
    prefix = _s(_safe(site_settings, "invoice_prefix")) or "INV"
    try:
        return f"{prefix}-{int(booking.id):06d}"
    except Exception:
        return f"{prefix}-{booking.id or 'XXXXXX'}"


def _s(value):
    if value is None:
        return ""
    try:
        return str(value).strip()
    except Exception:
        return ""


def _safe(obj, attr):
    if obj is None:
        return None
    try:
        return getattr(obj, attr)
    except Exception:
        return None


def _to_decimal(value):
    if value is None or value == "":
        return Decimal("0")
    try:
        if isinstance(value, Decimal):
            return value
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0")


def get_invoice_currency(site_settings):
    return (
        _s(_safe(site_settings, "invoice_currency"))
        or _s(_safe(site_settings, "currency"))
        or _s(_safe(site_settings, "site_currency"))
        or "QAR"
    )


def format_money(value, currency):
    amount = _to_decimal(value)
    currency_clean = _s(currency)
    try:
        formatted = f"{amount:,.3f}"
    except Exception:
        formatted = f"{amount}"
    if not currency_clean:
        return formatted
    return f"{formatted} {currency_clean}"


def _resolve_logo_field(site_settings):
    return (
        _safe(site_settings, "invoice_logo")
        or _safe(site_settings, "logo")
        or _safe(site_settings, "site_logo")
        or _safe(site_settings, "company_logo")
        or _safe(site_settings, "public_logo")
    )


def get_invoice_logo_flowable(site_settings, max_width=120, max_height=70):
    logo_field = _resolve_logo_field(site_settings)
    if not logo_field:
        return None
    try:
        logo_field.open("rb")
        logo_bytes = BytesIO(logo_field.read())
        try:
            logo_field.close()
        except Exception:
            pass
        try:
            img = Image(logo_bytes)
            img.hAlign = "LEFT"
            try:
                img._restrictSize(max_width, max_height)
            except Exception:
                try:
                    iw, ih = img.drawWidth, img.drawHeight
                    if iw and ih:
                        ratio = min(max_width / iw, max_height / ih, 1.0)
                        img.drawWidth = iw * ratio
                        img.drawHeight = ih * ratio
                except Exception:
                    pass
            return img
        except Exception as exc:
            logger.warning("Invoice logo could not be converted to flowable: %s", exc)
            return None
    except Exception as exc:
        logger.warning("Invoice logo could not be loaded: %s", exc)
        try:
            logo_field.close()
        except Exception:
            pass
        return None


def _resolve_terms_url(site_settings, terms_url):
    t = _s(terms_url)
    if t:
        return t
    base = _s(_safe(site_settings, "public_base_url"))
    if base:
        return base.rstrip("/") + "/terms-and-rules/"
    return "/terms-and-rules/"


def _build_styles():
    sheet = getSampleStyleSheet()

    def make(name, parent, **kw):
        return ParagraphStyle(name, parent=parent, **kw)

    return {
        "base": make(
            "InvBase",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=12.5,
            textColor=TEXT_COLOR,
            wordWrap="CJK",
        ),
        "base_bold": make(
            "InvBaseBold",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12.5,
            textColor=TEXT_COLOR,
        ),
        "muted": make(
            "InvMuted",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=MUTED_COLOR,
        ),
        "section_title": make(
            "InvSectionTitle",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=13.5,
            textColor=TITLE_COLOR,
            spaceBefore=0,
            spaceAfter=4,
        ),
        "invoice_title": make(
            "InvMainTitle",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=TITLE_COLOR,
            alignment=2,
        ),
        "meta_label": make(
            "InvMetaLabel",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=MUTED_COLOR,
        ),
        "meta_value": make(
            "InvMetaValue",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=TEXT_COLOR,
            alignment=2,
        ),
        "company_logo_fallback": make(
            "InvCompanyFallback",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=ACCENT_COLOR,
        ),
        "company_address": make(
            "InvCompanyAddress",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=MUTED_COLOR,
        ),
        "party_title": make(
            "InvPartyTitle",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=MUTED_COLOR,
        ),
        "party_main": make(
            "InvPartyMain",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=TEXT_COLOR,
        ),
        "party_detail": make(
            "InvPartyDetail",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=TEXT_COLOR,
        ),
        "info_label": make(
            "InvInfoLabel",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=MUTED_COLOR,
        ),
        "info_value": make(
            "InvInfoValue",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=TEXT_COLOR,
        ),
        "amounts_header": make(
            "InvAmountsH",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=TITLE_COLOR,
        ),
        "amounts_cell": make(
            "InvAmountsCell",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=12.5,
            textColor=TEXT_COLOR,
        ),
        "amounts_cell_right": make(
            "InvAmountsCellR",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=12.5,
            textColor=TEXT_COLOR,
            alignment=2,
        ),
        "pay_label": make(
            "InvPayLabel",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12.5,
            textColor=TEXT_COLOR,
        ),
        "pay_value": make(
            "InvPayValue",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=12.5,
            textColor=TEXT_COLOR,
            alignment=2,
        ),
        "terms_text": make(
            "InvTermsText",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=TEXT_COLOR,
        ),
        "terms_link": make(
            "InvTermsLink",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=LINK_COLOR,
        ),
        "footer": make(
            "InvFooter",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=MUTED_COLOR,
            alignment=0,
        ),
    }


class _Divider(Flowable):
    def __init__(self, width=None, color=BORDER_COLOR, thickness=0.4):
        super().__init__()
        self._width = width or FULL_WIDTH
        self.color = color
        self.thickness = thickness
        self.height = thickness + 2
        self.vAlign = "BOTTOM"

    def wrap(self, availWidth, availHeight):
        return self._width, self.height

    def draw(self):
        try:
            self.canv.setStrokeColor(self.color)
            self.canv.setLineWidth(self.thickness)
            self.canv.line(0, 1, self._width, 1)
        except Exception:
            pass


def _build_header(styles, site_settings, invoice_number, booking_id, generated_date, logo_flowable):
    company_name = (
        _safe(site_settings, "invoice_company_name")
        or _safe(site_settings, "residence_name")
        or _safe(site_settings, "site_name")
        or ""
    )
    company_phone = (
        _safe(site_settings, "invoice_company_phone")
        or _safe(site_settings, "phone")
        or _safe(site_settings, "whatsapp_number")
        or ""
    )
    company_email = (
        _safe(site_settings, "invoice_company_email")
        or _safe(site_settings, "email")
        or ""
    )
    company_address = _safe(site_settings, "invoice_company_address") or _safe(site_settings, "address") or ""

    left_col_content = []
    if logo_flowable is not None:
        left_col_content.append([logo_flowable])
        left_col_content.append(Spacer(1, 4))
    # Always show company name + contact lines, logo or not
    lines = []
    if company_name:
        lines.append(Paragraph(_s(company_name), styles["company_logo_fallback"]))
    elif logo_flowable is None:
        lines.append(Paragraph("Invoice", styles["company_logo_fallback"]))
    if company_address:
        lines.append(Paragraph(_s(company_address), styles["company_address"]))
    if company_phone:
        lines.append(Paragraph(f"Phone: {_s(company_phone)}", styles["company_address"]))
    if company_email:
        lines.append(Paragraph(f"Email: {_s(company_email)}", styles["company_address"]))
    left_col_content.append(lines)
    left_col = left_col_content

    right_title = [Paragraph("INVOICE", styles["invoice_title"])]
    try:
        bk_label = f"BK-{int(booking_id):06d}" if booking_id else ""
    except Exception:
        bk_label = ""
    rows_meta = [
        ["Invoice No:", _s(invoice_number)],
        ["Booking ID:", bk_label],
        ["Date:", _s(generated_date)],
    ]
    meta_data = [
        [Paragraph(l, styles["meta_label"]), Paragraph(v, styles["meta_value"])]
        for l, v in rows_meta
    ]
    meta_table = Table(meta_data, colWidths=[80, 183], hAlign="RIGHT")
    meta_table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ]
        )
    )
    right_col = [right_title, Spacer(1, 4), meta_table]

    header = Table(
        [[left_col, right_col]],
        colWidths=[260, 263],
        hAlign="CENTER",
    )
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return header


def _build_parties(styles, site_settings, guest_name, guest_phone, guest_email):
    company_name = (
        _safe(site_settings, "invoice_company_name")
        or _safe(site_settings, "residence_name")
        or _safe(site_settings, "site_name")
        or ""
    )
    company_phone = (
        _safe(site_settings, "invoice_company_phone")
        or _safe(site_settings, "phone")
        or _safe(site_settings, "whatsapp_number")
        or ""
    )
    company_email = (
        _safe(site_settings, "invoice_company_email")
        or _safe(site_settings, "email")
        or ""
    )
    company_address = _safe(site_settings, "invoice_company_address") or _safe(site_settings, "address") or ""

    def build_party(title, main_text, lines):
        content = [Paragraph(title, styles["party_title"])]
        if _s(main_text):
            content.append(Paragraph(_s(main_text), styles["party_main"]))
        else:
            content.append(Paragraph("—", styles["party_main"]))
        for line in lines:
            if _s(line):
                content.append(Paragraph(_s(line), styles["party_detail"]))
        inner = Table(
            [[content]],
            colWidths=[236],
            hAlign="LEFT",
        )
        inner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                    ("BOX", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
                    ("TOPPADDING", (0, 0), (-1, -1), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        return inner

    from_lines = []
    if company_address:
        from_lines.append(company_address)
    if company_phone:
        from_lines.append(f"Phone: {company_phone}")
    if company_email:
        from_lines.append(f"Email: {company_email}")

    bill_main = _s(guest_name) or "Dashboard booking"
    bill_lines = []
    if guest_phone:
        bill_lines.append(f"Phone: {_s(guest_phone)}")
    if guest_email:
        bill_lines.append(f"Email: {_s(guest_email)}")

    from_card = build_party("FROM", company_name or "Company", from_lines)
    bill_card = build_party("BILL TO", bill_main, bill_lines)

    table = Table(
        [[from_card, Spacer(1, 1), bill_card]],
        colWidths=[250, 23, 250],
        hAlign="CENTER",
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return table


def _build_booking_info(styles, booking_id, check_in, check_out, nights, phone):
    try:
        bk_label = f"BK-{int(booking_id):06d}" if booking_id else ""
    except Exception:
        bk_label = ""
    nights_label = f"{nights} night{'s' if (nights or 0) != 1 else ''}" if nights is not None else ""
    rows = [
        ["Booking ID", bk_label],
        ["Arrival", _s(check_in)],
        ["Departure", _s(check_out)],
        ["Nights", nights_label],
        ["Guest Phone", _s(phone)],
    ]
    data = [
        [Paragraph(label, styles["info_label"]), Paragraph(value, styles["info_value"])]
        for label, value in rows
    ]
    info = Table(data, colWidths=[160, 363], hAlign="CENTER")
    info.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -2), 0.25, BORDER_COLOR),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    section = [
        Paragraph("BOOKING INFORMATION", styles["section_title"]),
        info,
    ]
    return section


def _build_amounts(styles, description, nights, unit_price, total_price, currency, adjustments=None):
    amounts_data = [
        [
            Paragraph("Description", styles["amounts_header"]),
            Paragraph("Qty", styles["amounts_header"]),
            Paragraph("Unit Price", styles["amounts_header"]),
            Paragraph("Amount", styles["amounts_header"]),
        ],
        [
            Paragraph(_s(description), styles["amounts_cell"]),
            Paragraph(_s(nights) if nights is not None else "", styles["amounts_cell_right"]),
            Paragraph(format_money(unit_price, currency), styles["amounts_cell_right"]),
            Paragraph(format_money(total_price, currency), styles["amounts_cell_right"]),
        ],
    ]
    if adjustments and _to_decimal(adjustments) != Decimal("0"):
        sign_label = "Adjustments"
        amounts_data.append(
            [
                Paragraph(sign_label, styles["amounts_cell"]),
                Paragraph("", styles["amounts_cell_right"]),
                Paragraph("", styles["amounts_cell_right"]),
                Paragraph(format_money(_to_decimal(adjustments), currency), styles["amounts_cell_right"]),
            ]
        )
    amounts = Table(
        amounts_data,
        colWidths=[240, 60, 110, 113],
        hAlign="CENTER",
        repeatRows=1,
    )
    amounts.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("GRID", (0, 0), (-1, -1), 0.3, BORDER_COLOR),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, BORDER_COLOR),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                ("ALIGN", (3, 1), (3, -1), "RIGHT"),
            ]
        )
    )
    section = [
        Paragraph("AMOUNTS", styles["section_title"]),
        amounts,
    ]
    return section


def _build_payment_summary(styles, total_val, advance_val, balance_val, currency):
    data = [
        [
            Paragraph("Total Amount", styles["pay_label"]),
            Paragraph(format_money(total_val, currency), styles["pay_value"]),
        ],
        [
            Paragraph("Advance Paid", styles["pay_label"]),
            Paragraph(format_money(advance_val, currency), styles["pay_value"]),
        ],
        [
            Paragraph("Balance Due", styles["pay_label"]),
            Paragraph(format_money(balance_val, currency), styles["pay_value"]),
        ],
    ]
    summary = Table(data, colWidths=[350, 173], hAlign="CENTER")
    summary.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ]
        )
    )
    section = [
        Paragraph("PAYMENT SUMMARY", styles["section_title"]),
        summary,
    ]
    return section


def _build_terms(styles, terms_url):
    t = _s(terms_url)
    section = [Paragraph("TERMS AND RULES", styles["section_title"])]
    section.append(Paragraph("Please read the Terms and Rules before arrival:", styles["terms_text"]))
    if t:
        try:
            link_p = Paragraph(
                f'<link href="{t}" color="#{LINK_COLOR.hexval()[2:]}">{t}</link>',
                styles["terms_link"],
            )
        except Exception:
            link_p = Paragraph(_s(t), styles["terms_link"])
        section.append(link_p)
    else:
        section.append(Paragraph("/terms-and-rules/", styles["terms_link"]))
    return section


def _build_footer(styles, site_settings):
    note = _s(_safe(site_settings, "invoice_footer_note")) or "Thank you for your booking."
    return Paragraph(_s(note), styles["footer"])


def _build_story(site_settings, booking, terms_url=None):
    styles = _build_styles()
    currency = get_invoice_currency(site_settings)

    try:
        check_in_dt = getattr(booking, "check_in", None)
        check_out_dt = getattr(booking, "check_out", None)
        if check_in_dt is None:
            check_in_s = ""
        elif isinstance(check_in_dt, date):
            check_in_s = check_in_dt.isoformat()
        else:
            check_in_s = _s(check_in_dt)
        if check_out_dt is None:
            check_out_s = ""
        elif isinstance(check_out_dt, date):
            check_out_s = check_out_dt.isoformat()
        else:
            check_out_s = _s(check_out_dt)
    except Exception:
        check_in_s = ""
        check_out_s = ""

    nights = None
    try:
        if hasattr(booking, "nights_count") and booking.nights_count is not None:
            nights = int(booking.nights_count)
        elif isinstance(check_in_dt, date) and isinstance(check_out_dt, date):
            nights = (check_out_dt - check_in_dt).days
    except Exception:
        nights = None

    guest_name = _s(_safe(booking, "full_name"))
    guest_phone = _s(_safe(booking, "phone"))
    guest_email = _s(_safe(booking, "email"))

    default_ppn = _to_decimal(_safe(booking, "price_per_night_snapshot"))
    manual_ppn = _to_decimal(_safe(booking, "manual_price_per_night"))
    unit_price = manual_ppn if manual_ppn > Decimal("0") else default_ppn
    description = "Room stay (manual rate)" if manual_ppn > Decimal("0") else "Room stay"

    nights_dec = _to_decimal(nights if nights is not None else 1)
    total_amount = _to_decimal(_safe(booking, "total_price"))
    if total_amount <= Decimal("0") and nights_dec > Decimal("0") and unit_price > Decimal("0"):
        total_amount = nights_dec * unit_price
    sub_total = nights_dec * unit_price
    difference = total_amount - sub_total

    advance_amount = _to_decimal(_safe(booking, "advance_amount"))
    remaining_raw = _to_decimal(_safe(booking, "remaining_amount"))
    if remaining_raw > Decimal("0") or (hasattr(booking, "remaining_amount") and _safe(booking, "remaining_amount") is not None):
        balance_amount = remaining_raw
    else:
        balance_amount = total_amount - advance_amount
        if balance_amount < Decimal("0"):
            balance_amount = Decimal("0")

    logo_flowable = get_invoice_logo_flowable(site_settings, max_width=90, max_height=50)
    invoice_number = get_invoice_number(booking, site_settings)
    generated_date = date.today().isoformat()
    resolved_terms_url = _resolve_terms_url(site_settings, terms_url)

    story = []
    story.append(
        _build_header(styles, site_settings, invoice_number, booking.id, generated_date, logo_flowable)
    )
    story.append(Spacer(1, 8))
    story.append(_Divider())
    story.append(Spacer(1, 8))
    story.append(_build_parties(styles, site_settings, guest_name, guest_phone, guest_email))
    story.append(Spacer(1, 10))
    story.extend(_build_booking_info(styles, booking.id, check_in_s, check_out_s, nights, guest_phone))
    story.append(Spacer(1, 10))
    story.extend(
        _build_amounts(
            styles,
            description,
            nights if nights is not None else 1,
            unit_price,
            total_amount,
            currency,
            adjustments=difference if abs(difference) > Decimal("0.001") else None,
        )
    )
    story.append(Spacer(1, 10))
    story.extend(_build_payment_summary(styles, total_amount, advance_amount, balance_amount, currency))
    story.append(Spacer(1, 12))
    story.extend(_build_terms(styles, resolved_terms_url))
    story.append(Spacer(1, 8))
    story.append(_Divider())
    story.append(Spacer(1, 6))
    story.append(_build_footer(styles, site_settings))
    return story


def build_booking_invoice_pdf(booking, site_settings, terms_url=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=PAGE_LEFT_MARGIN,
        rightMargin=PAGE_RIGHT_MARGIN,
        topMargin=PAGE_TOP_MARGIN,
        bottomMargin=PAGE_BOTTOM_MARGIN,
        title="Booking Invoice",
        author="Azure Crest Residence" if site_settings is None else _s(_safe(site_settings, "residence_name")) or "Booking",
        subject="Booking Invoice",
    )

    story = _build_story(site_settings, booking, terms_url=terms_url)

    try:
        doc.build(story)
    except Exception as exc:
        logger.exception("Failed to build main invoice PDF, using fallback. Cause: %s", exc)
        try:
            styles = getSampleStyleSheet()
            base_style = ParagraphStyle(
                "FallBack",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=10,
                leading=14,
                textColor=TEXT_COLOR,
            )
            currency = get_invoice_currency(site_settings)
            total_amount = _to_decimal(_safe(booking, "total_price"))
            advance_amount = _to_decimal(_safe(booking, "advance_amount"))
            balance_amount = total_amount - advance_amount
            if balance_amount < Decimal("0"):
                balance_amount = Decimal("0")
            inv_no = get_invoice_number(booking, site_settings)
            story = [
                Paragraph("BOOKING INVOICE", styles["Title"]),
                Spacer(1, 10),
                Paragraph(f"Invoice No: {inv_no}", base_style),
                Paragraph(f"Booking ID: {getattr(booking, 'id', '')}", base_style),
                Paragraph(f"Date: {date.today().isoformat()}", base_style),
                Spacer(1, 10),
                Paragraph(f"Total Amount: {format_money(total_amount, currency)}", base_style),
                Paragraph(f"Advance Paid: {format_money(advance_amount, currency)}", base_style),
                Paragraph(f"Balance Due: {format_money(balance_amount, currency)}", base_style),
                Spacer(1, 14),
                Paragraph(f"Terms: {_resolve_terms_url(site_settings, terms_url)}", base_style),
                Spacer(1, 14),
                Paragraph("Thank you for your booking.", base_style),
            ]
            buffer.seek(0)
            buffer.truncate()
            doc2 = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                leftMargin=PAGE_LEFT_MARGIN,
                rightMargin=PAGE_RIGHT_MARGIN,
                topMargin=PAGE_TOP_MARGIN,
                bottomMargin=PAGE_BOTTOM_MARGIN,
                title="Booking Invoice",
            )
            doc2.build(story)
        except Exception as exc2:
            logger.exception("Fallback PDF also failed: %s", exc2)
            raise

    buffer.seek(0)
    return buffer

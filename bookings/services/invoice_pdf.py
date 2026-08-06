from io import BytesIO
from datetime import date
import logging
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


def get_invoice_number(booking, settings):
    prefix = (getattr(settings, "invoice_prefix", None) or "INV").strip() or "INV"
    pk = getattr(booking, "id", 0) or 0
    return f"{prefix}-{int(pk):06d}"


def _s(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    return str(v)


def _safe(obj, attr, default=""):
    try:
        v = getattr(obj, attr, None)
    except Exception:
        return default
    if v is None:
        return default
    if isinstance(v, str):
        v = v.strip()
        return v if v else default
    return v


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
        _s(getattr(site_settings, "invoice_currency", None))
        or _s(getattr(site_settings, "currency", None))
        or _s(getattr(site_settings, "site_currency", None))
        or "QAR"
    )


def format_money(value, currency):
    amount = _to_decimal(value)
    currency_clean = _s(currency)
    if not currency_clean:
        return f"{amount:,.3f}"
    try:
        formatted = f"{amount:,.3f}"
    except Exception:
        formatted = f"{amount}"
    return f"{formatted} {currency_clean}"


def _resolve_logo_field(site_settings):
    for attr in ("invoice_logo", "logo", "site_logo", "company_logo", "public_logo"):
        candidate = getattr(site_settings, attr, None)
        if candidate and getattr(candidate, "name", None):
            return candidate
    return None


def get_invoice_logo_flowable(site_settings, max_width=140, max_height=60):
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
        img = Image(logo_bytes)
        img.hAlign = "LEFT"
        try:
            img._restrictSize(max_width, max_height)
        except Exception:
            iw = img.drawWidth
            ih = img.drawHeight
            if iw and ih and (iw > max_width or ih > max_height):
                scale = min(float(max_width) / iw, float(max_height) / ih)
                img.drawWidth = iw * scale
                img.drawHeight = ih * scale
        return img
    except Exception as exc:
        logger.warning("Invoice logo could not be loaded: %s", exc)
        return None


def _resolve_terms_url(site_settings, terms_url):
    if terms_url and isinstance(terms_url, str):
        value = terms_url.strip().rstrip("/")
        if value:
            return value + "/"
    base = (getattr(site_settings, "public_base_url", None) or "").strip().rstrip("/")
    if base:
        return base + "/terms-and-rules/"
    return "/terms-and-rules/"


def _build_styles():
    sheet = getSampleStyleSheet()

    def make(name, parent, **kwargs):
        style = ParagraphStyle(name, parent=parent)
        for key, value in kwargs.items():
            setattr(style, key, value)
        return style

    styles = {
        "normal": make(
            "InvNormal",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=colors.HexColor("#0f172a"),
        ),
        "normal_sm": make(
            "InvNormalSm",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#334155"),
        ),
        "muted": make(
            "InvMuted",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#64748b"),
        ),
        "bold": make(
            "InvBold",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#0f172a"),
        ),
        "label": make(
            "InvLabel",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#64748b"),
        ),
        "value": make(
            "InvValue",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#0f172a"),
        ),
        "section_title": make(
            "InvSectionTitle",
            sheet["Heading4"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#0f172a"),
            spaceBefore=4,
            spaceAfter=8,
            borderWidth=0,
            borderColor=None,
        ),
        "invoice_title": make(
            "InvInvoiceTitle",
            sheet["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=30,
            textColor=colors.HexColor("#1e3a8a"),
            alignment=0,
        ),
        "invoice_subtitle": make(
            "InvInvoiceSubtitle",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#475569"),
        ),
        "company_name_dark": make(
            "InvCompanyDark",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#334155"),
        ),
        "meta_label": make(
            "InvMetaLabel",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#64748b"),
        ),
        "meta_value": make(
            "InvMetaValue",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            textColor=colors.HexColor("#0f172a"),
            alignment=2,
        ),
        "table_header": make(
            "InvTableHeader",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#0f172a"),
        ),
        "table_cell": make(
            "InvTableCell",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#0f172a"),
        ),
        "terms_title": make(
            "InvTermsTitle",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#0f172a"),
        ),
        "terms_body": make(
            "InvTermsBody",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=14,
            textColor=colors.HexColor("#334155"),
        ),
        "terms_link": make(
            "InvTermsLink",
            sheet["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=14,
            textColor=colors.HexColor("#2563eb"),
        ),
        "footer": make(
            "InvFooter",
            sheet["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#64748b"),
            alignment=1,
        ),
        "card_title": make(
            "InvCardTitle",
            sheet["Heading5"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#0f172a"),
            spaceBefore=0,
            spaceAfter=8,
        ),
    }
    return styles


class SectionDivider(Flowable):
    def __init__(self, width=450, color="#e5e7eb", thickness=0.5, space_before=6, space_after=6):
        super().__init__()
        self.width = width
        self.color = colors.HexColor(color)
        self.thickness = thickness
        self.space_before = space_before
        self.space_after = space_after
        self.height = space_before + thickness + space_after

    def wrap(self, availWidth, availHeight):
        self.draw_width = min(self.width, availWidth)
        return (self.draw_width, self.height)

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        y = self.space_after
        self.canv.line(0, y, self.draw_width, y)


def _build_header_block(styles, site_settings, invoice_number, booking_id, generated_date, logo_flowable):
    company_name = (
        _safe(site_settings, "invoice_company_name")
        or _safe(site_settings, "residence_name")
        or _safe(site_settings, "site_name")
        or ""
    )
    company_para = Paragraph(company_name, styles["company_name_dark"]) if company_name else Spacer(1, 2)

    if logo_flowable is not None:
        left_inner = Table(
            [[logo_flowable, Spacer(1, 4)], [Spacer(1, 4), company_para]],
            colWidths=[150, 260],
            rowHeights=[None, None],
            hAlign="LEFT",
        )
        left_inner.setStyle(
            TableStyle(
                [
                    ("SPAN", (0, 0), (0, 1)),
                    ("VALIGN", (0, 0), (0, 1), "MIDDLE"),
                    ("VALIGN", (1, 0), (1, 0), "BOTTOM"),
                    ("VALIGN", (1, 1), (1, 1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
    else:
        left_inner = Table(
            [[company_para]],
            colWidths=[410],
            hAlign="LEFT",
        )
        left_inner.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )

    def meta_row(label, value):
        return [
            Paragraph(f"{label}:", styles["meta_label"]),
            Paragraph(_s(value), styles["meta_value"]),
        ]

    booking_id_label = f"BK-{int(booking_id):06d}" if booking_id else ""
    meta_rows = [
        meta_row("Invoice No", invoice_number),
        meta_row("Booking ID", booking_id_label),
        meta_row("Date", generated_date),
    ]
    meta_table = Table(meta_rows, colWidths=[80, 130], hAlign="RIGHT")
    meta_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ]
        )
    )

    header_meta = Table(
        [[left_inner, meta_table]],
        colWidths=[420, 210],
        hAlign="CENTER",
    )
    header_meta.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                ("LEFTPADDING", (0, 0), (0, -1), 18),
                ("RIGHTPADDING", (0, 0), (-1, -1), 18),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    title_content = [
        Paragraph("INVOICE", styles["invoice_title"]),
        Paragraph("Booking Invoice", styles["invoice_subtitle"]),
    ]
    title_block = Table(
        [[title_content, Spacer(1, 1)]],
        colWidths=[560, 70],
        hAlign="CENTER",
    )
    title_block.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    wrapper = Table(
        [[header_meta], [Spacer(1, 14)], [title_block]],
        colWidths=[630],
        hAlign="CENTER",
    )
    wrapper.setStyle(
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
    return wrapper


def _build_party_block(styles, site_settings, guest_name, guest_phone, guest_email):
    company_name = (
        _safe(site_settings, "invoice_company_name")
        or _safe(site_settings, "residence_name")
        or _safe(site_settings, "site_name")
        or "Company"
    )
    company_address = _safe(site_settings, "invoice_company_address") or _safe(site_settings, "address") or ""
    company_phone = (
        _safe(site_settings, "invoice_company_phone")
        or _safe(site_settings, "phone")
        or _safe(site_settings, "whatsapp_number")
        or ""
    )
    company_email = _safe(site_settings, "invoice_company_email") or _safe(site_settings, "email") or ""
    tax_number = _safe(site_settings, "invoice_tax_number") or ""

    def build_card(title, body_paragraphs):
        content = [Paragraph(title, styles["card_title"])]
        has_body = False
        for p in body_paragraphs:
            if p is None:
                continue
            content.append(p)
            has_body = True
        if not has_body:
            content.append(Paragraph("&nbsp;", styles["normal"]))
        inner = Table([[content]], colWidths=[271], hAlign="LEFT")
        inner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 12),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                    ("LEFTPADDING", (0, 0), (-1, -1), 14),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ]
            )
        )
        return inner

    from_body = [Paragraph(f"<b>{_s(company_name)}</b>", styles["normal"])]
    if company_address:
        from_body.append(Paragraph(_s(company_address), styles["normal_sm"]))
    if company_phone:
        from_body.append(Paragraph(f"Phone: {_s(company_phone)}", styles["normal_sm"]))
    if company_email:
        from_body.append(Paragraph(f"Email: {_s(company_email)}", styles["normal_sm"]))
    if tax_number:
        from_body.append(Paragraph(f"Tax / CR: {_s(tax_number)}", styles["normal_sm"]))

    bill_body = [Paragraph(f"<b>{_s(guest_name)}</b>", styles["normal"])]
    if guest_phone:
        bill_body.append(Paragraph(f"Phone: {_s(guest_phone)}", styles["normal_sm"]))
    if guest_email:
        bill_body.append(Paragraph(f"Email: {_s(guest_email)}", styles["normal_sm"]))

    from_card = build_card("FROM", from_body)
    bill_card = build_card("BILL TO", bill_body)

    party = Table(
        [[from_card, bill_card]],
        colWidths=[315, 315],
        hAlign="CENTER",
    )
    party.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (-1, 0), (-1, 0), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return party


def _build_booking_info(styles, booking, booking_id, check_in, check_out, nights, booking_status, payment_status, payment_method):
    rows = []
    def kv(label, value):
        rows.append([Paragraph(label, styles["label"]), Paragraph(_s(value), styles["value"])])
    kv("Booking ID", f"BK-{int(booking_id):06d}" if booking_id else "-")
    kv("Arrival", check_in or "-")
    kv("Departure", check_out or "-")
    kv("Nights", f"{nights} night{'s' if int(nights or 1) != 1 else ''}")
    guest_phone = _safe(booking, "phone") or "-"
    kv("Guest Phone", guest_phone)
    if booking_status:
        kv("Booking Status", booking_status)
    if payment_method:
        kv("Payment Method", payment_method)
    if payment_status:
        kv("Payment Status", payment_status)
    inner = Table(rows, colWidths=[170, 200], hAlign="LEFT")
    inner.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -2), 0.25, colors.HexColor("#f1f5f9")),
            ]
        )
    )
    section = [
        Paragraph("BOOKING INFORMATION", styles["section_title"]),
        inner,
    ]
    return section


def _build_amounts_table(styles, nights_val, unit_price_val, sub_total_val, total_val, manual_price_is_used, manual_price_val, currency):
    header = [
        Paragraph("Description", styles["table_header"]),
        Paragraph("Qty", styles["table_header"]),
        Paragraph("Unit Price", styles["table_header"]),
        Paragraph("Amount", styles["table_header"]),
    ]
    if manual_price_is_used:
        desc = f"Room stay (manual rate)"
        unit_str = format_money(manual_price_val, currency)
    else:
        desc = "Room stay"
        unit_str = format_money(unit_price_val, currency)
    row = [
        Paragraph(desc, styles["table_cell"]),
        Paragraph(f"{int(nights_val)}", styles["table_cell"]),
        Paragraph(unit_str, styles["table_cell"]),
        Paragraph(format_money(sub_total_val, currency), styles["table_cell"]),
    ]
    difference = total_val - sub_total_val
    data = [header, row]
    if abs(float(difference)) > 0.001:
        adj_amount = format_money(difference, currency)
        data.append(
            [
                Paragraph("Adjustments / extras / taxes", styles["table_cell"]),
                Paragraph("1", styles["table_cell"]),
                Paragraph("—", styles["table_cell"]),
                Paragraph(adj_amount, styles["table_cell"]),
            ]
        )
    table = Table(data, colWidths=[245, 60, 160, 165], hAlign="CENTER")
    table_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#cbd5e1")),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ("ALIGN", (2, 1), (3, -1), "RIGHT"),
        ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#e2e8f0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    if len(data) > 2:
        table_cmds.append(("LINEBELOW", (0, 1), (-1, -2), 0.2, colors.HexColor("#f1f5f9")))
    table.setStyle(TableStyle(table_cmds))
    section = [
        Paragraph("AMOUNTS", styles["section_title"]),
        table,
    ]
    return section


def _build_payment_summary(styles, total_val, advance_val, balance_val, currency):
    label_style_l = ParagraphStyle(
        "InvPayLabelL",
        parent=styles["bold"],
        fontSize=10,
        textColor=colors.HexColor("#0f172a"),
    )
    value_style_r = ParagraphStyle(
        "InvPayValueR",
        parent=styles["value"],
        fontSize=10.5,
        textColor=colors.HexColor("#0f172a"),
        alignment=2,
    )
    data = [
        [
            Paragraph("Total Amount", label_style_l),
            Paragraph(format_money(total_val, currency), value_style_r),
        ],
        [
            Paragraph("Advance Paid", label_style_l),
            Paragraph(format_money(advance_val, currency), value_style_r),
        ],
        [
            Paragraph("Balance Due", label_style_l),
            Paragraph(format_money(balance_val, currency), value_style_r),
        ],
    ]
    summary = Table(data, colWidths=[320, 160], hAlign="RIGHT")
    style_cmds = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#ecfdf5")),
        ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#fffbeb")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    summary.setStyle(TableStyle(style_cmds))
    section = [
        Paragraph("PAYMENT SUMMARY", styles["section_title"]),
        summary,
    ]
    return section


def _build_terms_block(styles, terms_url):
    lines = [
        Paragraph("TERMS AND RULES", styles["section_title"]),
        Paragraph("Please read the Terms and Rules:", styles["terms_body"]),
    ]
    try:
        linked = Paragraph(
            f'<link href="{terms_url}" color="#2563eb">{terms_url}</link>',
            styles["terms_link"],
        )
    except Exception:
        linked = Paragraph(terms_url, styles["terms_link"])
    lines.append(linked)
    lines.append(Spacer(1, 4))
    lines.append(
        Paragraph("Please read the terms before arrival.", styles["muted"])
    )
    return lines


def _build_story(styles, booking, site_settings, terms_url):
    invoice_number = get_invoice_number(booking, site_settings)
    booking_id = getattr(booking, "id", "")
    generated_date = date.today().strftime("%Y-%m-%d")

    currency = get_invoice_currency(site_settings)

    check_in = None
    check_out = None
    try:
        if booking.check_in:
            check_in = booking.check_in.strftime("%Y-%m-%d")
    except Exception:
        pass
    try:
        if booking.check_out:
            check_out = booking.check_out.strftime("%Y-%m-%d")
    except Exception:
        pass

    nights = _safe(booking, "nights_count", 1) or 1
    guest_name = _safe(booking, "full_name") or "Dashboard booking"
    guest_phone = _safe(booking, "phone") or "-"
    guest_email = _safe(booking, "email") or ""

    unit_price_val = _to_decimal(_safe(booking, "price_per_night_snapshot", 0) or 0)
    total_val = _to_decimal(_safe(booking, "total_price", 0) or 0)
    manual_price_raw = _safe(booking, "manual_price_per_night", None)
    manual_price_is_used = bool(manual_price_raw is not None and _s(manual_price_raw) != "")
    manual_price_val = _to_decimal(manual_price_raw) if manual_price_is_used else unit_price_val
    try:
        nights_val = int(nights)
    except Exception:
        nights_val = 1
    nights_dec = Decimal(str(nights_val))
    if manual_price_is_used:
        sub_total_val = (manual_price_val * nights_dec).quantize(Decimal("0.000001"))
    else:
        sub_total_val = (unit_price_val * nights_dec).quantize(Decimal("0.000001"))
    if total_val <= 0:
        total_val = sub_total_val
    advance_val = _to_decimal(_safe(booking, "advance_amount", 0) or 0)
    remaining_raw = _safe(booking, "remaining_amount", None)
    if remaining_raw is None or remaining_raw == "":
        balance_val = total_val - advance_val
        if balance_val < 0:
            balance_val = Decimal("0")
    else:
        balance_val = _to_decimal(remaining_raw)
        if balance_val < 0:
            balance_val = Decimal("0")

    booking_status = ""
    payment_method = ""
    payment_status = ""
    try:
        booking_status = booking.get_status_display() or ""
    except Exception:
        booking_status = _safe(booking, "status") or ""
    try:
        payment_method = booking.get_payment_method_display() or ""
    except Exception:
        payment_method = _safe(booking, "payment_method") or ""
    try:
        payment_status = booking.get_payment_status_display() or ""
    except Exception:
        payment_status = _safe(booking, "payment_status") or ""

    logo_flowable = get_invoice_logo_flowable(site_settings)
    resolved_terms_url = _resolve_terms_url(site_settings, terms_url)

    story = []
    story.append(_build_header_block(styles, site_settings, invoice_number, booking_id, generated_date, logo_flowable))
    story.append(Spacer(1, 18))
    story.append(_build_party_block(styles, site_settings, guest_name, guest_phone, guest_email))
    story.append(Spacer(1, 14))
    story.extend(_build_booking_info(styles, booking, booking_id, check_in, check_out, nights, booking_status, payment_status, payment_method))
    story.append(Spacer(1, 10))
    story.extend(_build_amounts_table(styles, nights_val, unit_price_val, sub_total_val, total_val, manual_price_is_used, manual_price_val, currency))
    story.append(Spacer(1, 14))
    story.extend(_build_payment_summary(styles, total_val, advance_val, balance_val, currency))
    story.append(Spacer(1, 18))
    story.extend(_build_terms_block(styles, resolved_terms_url))

    footer_note = _safe(site_settings, "invoice_footer_note") or "Thank you for your booking."
    story.append(Spacer(1, 18))
    story.append(SectionDivider(width=560, color="#e5e7eb", thickness=0.5, space_before=2, space_after=8))
    story.append(Paragraph(footer_note, styles["footer"]))
    return story


def build_booking_invoice_pdf(booking, site_settings, terms_url=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Invoice Booking {getattr(booking, 'id', '')}",
        author=_safe(site_settings, "site_name", "Dashboard"),
        subject="Booking Invoice",
    )
    styles = _build_styles()
    story = _build_story(styles, booking, site_settings, terms_url)
    try:
        doc.build(story)
    except Exception:
        buffer = BytesIO()
        doc_fallback = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=f"Invoice Booking {getattr(booking, 'id', '')}",
        )
        fallback_styles = _build_styles()
        fallback_styles["normal"]
        minimal_story = [
            Paragraph("INVOICE", ParagraphStyle("FallbackTitle", parent=fallback_styles["invoice_title"], textColor=colors.HexColor("#2563eb"))),
            Spacer(1, 12),
            Paragraph(f"Invoice No: {get_invoice_number(booking, site_settings)}", fallback_styles["normal"]),
            Paragraph(f"Booking ID: BK-{int(getattr(booking, 'id', 0) or 0):06d}", fallback_styles["normal"]),
            Spacer(1, 12),
            Paragraph("Layout fallback — please check invoice PDF rendering settings.", fallback_styles["muted"]),
        ]
        doc_fallback.build(minimal_story)
    buffer.seek(0)
    return buffer

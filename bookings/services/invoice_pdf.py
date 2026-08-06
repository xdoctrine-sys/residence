from io import BytesIO
from datetime import date
import os
import logging

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfgen import canvas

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


def _resolve_logo_field(site_settings):
    for attr in ("invoice_logo", "logo", "site_logo", "company_logo", "public_logo"):
        candidate = getattr(site_settings, attr, None)
        if candidate and getattr(candidate, "name", None):
            return candidate
    return None


def _draw_invoice_logo(pdf, site_settings, x, y, width=46 * mm, height=24 * mm):
    logo_field = _resolve_logo_field(site_settings)
    if not logo_field:
        return None, None, None
    try:
        logo_path = getattr(logo_field, "path", None)
        if not logo_path or not os.path.isfile(logo_path):
            return None, None, None
        from reportlab.lib.utils import ImageReader
        reader = ImageReader(logo_path)
        orig_w, orig_h = reader.getSize()
        if not orig_w or not orig_h:
            return None, None, None
        scale = min(width / float(orig_w), height / float(orig_h))
        drawn_w = float(orig_w) * scale
        drawn_h = float(orig_h) * scale
        pdf.drawImage(
            reader,
            x,
            y,
            width=drawn_w,
            height=drawn_h,
            preserveAspectRatio=True,
            mask="auto",
        )
        return drawn_w, drawn_h, logo_path
    except Exception as exc:
        logger.warning("Failed to draw invoice logo on booking invoice: %s", exc)
        return None, None, None


def _draw_text_lines(pdf, x, y, lines, font="Helvetica", size=9, color=colors.black, leading=None):
    if leading is None:
        leading = int(size * 1.4)
    pdf.setFont(font, size)
    pdf.setFillColor(color)
    current_y = y
    for ln in lines:
        if ln is None:
            ln = ""
        ln = str(ln)
        pdf.drawString(x, current_y, ln)
        current_y -= leading
    return current_y


def _draw_section_title(pdf, x, y, width, title):
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(colors.HexColor("#0f172a"))
    pdf.drawString(x, y, title)
    line_y = y - 3
    pdf.setStrokeColor(colors.HexColor("#e5e7eb"))
    pdf.setLineWidth(0.6)
    pdf.line(x, line_y, x + width, line_y)
    return line_y - 8


def _draw_label_value(pdf, x, y, label, value, label_color=colors.HexColor("#64748b"), value_color=colors.HexColor("#0f172a")):
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(label_color)
    pdf.drawString(x, y, f"{label}")
    pdf.setFont("Helvetica-Bold", 9)
    pdf.setFillColor(value_color)
    pdf.drawRightString(x + 85 * mm, y, f"{_s(value)}")
    return y - 14


def _draw_info_rows(pdf, x, y, rows):
    cursor_y = y
    for label, value in rows:
        if value is None or (isinstance(value, str) and not value.strip()):
            continue
        cursor_y = _draw_label_value(pdf, x, cursor_y, label, value)
    return cursor_y


def _resolve_terms_url(site_settings, terms_url):
    if terms_url and isinstance(terms_url, str):
        value = terms_url.strip().rstrip('/')
        if value:
            return value + "/"
    base = (getattr(site_settings, "public_base_url", None) or "").strip().rstrip('/')
    if base:
        return base + "/terms-and-rules/"
    return "/terms-and-rules/"


def build_booking_invoice_pdf(booking, site_settings, terms_url=None):
    buffer = BytesIO()
    width, height = A4

    margin_l = 18 * mm
    margin_r = 18 * mm
    content_w = width - margin_l - margin_r

    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setTitle(f"Invoice Booking {getattr(booking, 'id', '')}")
    pdf.setAuthor(_safe(site_settings, "site_name", "Dashboard"))

    company_name = _safe(site_settings, "invoice_company_name") or _safe(site_settings, "residence_name") or _safe(site_settings, "site_name") or "Company"
    company_address = _safe(site_settings, "invoice_company_address") or _safe(site_settings, "address") or ""
    company_phone = _safe(site_settings, "invoice_company_phone") or _safe(site_settings, "phone") or _safe(site_settings, "whatsapp_number") or ""
    company_email = _safe(site_settings, "invoice_company_email") or _safe(site_settings, "email") or ""
    tax_number = _safe(site_settings, "invoice_tax_number") or ""
    footer_note = _safe(site_settings, "invoice_footer_note") or "Thank you for your booking. / شكرًا لحجزك."
    currency = _safe(site_settings, "invoice_currency") or _safe(site_settings, "currency") or "OMR"
    resolved_terms_url = _resolve_terms_url(site_settings, terms_url)

    invoice_number = get_invoice_number(booking, site_settings)
    booking_id = getattr(booking, "id", "")
    generated_date = date.today().strftime("%Y-%m-%d")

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
    rooms = _safe(booking, "rooms_count", 1) or 1
    guests = _safe(booking, "guests_count", 1) or 1
    guest_name = _safe(booking, "full_name") or "Dashboard booking"
    guest_phone = _safe(booking, "phone") or "-"
    guest_email = _safe(booking, "email") or ""
    unit_price = _safe(booking, "price_per_night_snapshot", 0) or 0
    total = _safe(booking, "total_price", 0) or 0
    manual_price = _safe(booking, "manual_price_per_night", None)
    advance = _safe(booking, "advance_amount", 0) or 0
    remaining = _safe(booking, "remaining_amount", None)
    if remaining is None or remaining == "":
        from decimal import Decimal
        try:
            total_val = Decimal(str(total))
        except Exception:
            total_val = Decimal("0")
        try:
            adv_val = Decimal(str(advance))
        except Exception:
            adv_val = Decimal("0")
        diff = total_val - adv_val
        if diff < 0:
            remaining = Decimal("0")
        else:
            remaining = diff

    payment_method = ""
    try:
        payment_method = booking.get_payment_method_display() or ""
    except Exception:
        payment_method = _safe(booking, "payment_method") or ""
    payment_status = ""
    try:
        payment_status = booking.get_payment_status_display() or ""
    except Exception:
        payment_status = _safe(booking, "payment_status") or ""
    booking_status = ""
    try:
        booking_status = booking.get_status_display() or ""
    except Exception:
        booking_status = _safe(booking, "status") or ""

    # ====== Header block ======
    # Top banner background
    banner_h = 46 * mm
    pdf.setFillColor(colors.HexColor("#2563eb"))
    pdf.rect(0, height - banner_h, width, banner_h, stroke=0, fill=1)

    # Logo on the left of the banner
    logo_x = margin_l
    logo_y = height - banner_h + (banner_h - 24 * mm) // 2
    drawn_w, drawn_h, _ = _draw_invoice_logo(pdf, site_settings, logo_x, logo_y, width=46 * mm, height=24 * mm)
    company_title_x = logo_x
    company_title_y = height - 22 * mm
    if drawn_w and drawn_h:
        company_title_x = logo_x + drawn_w + 6 * mm
        company_title_y = logo_y + drawn_h - 4 * mm

    # Company name + Invoice title on the left (to the right of logo)
    pdf.setFont("Helvetica-Bold", 22)
    pdf.setFillColor(colors.white)
    pdf.drawString(company_title_x, company_title_y, "INVOICE")
    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(colors.HexColor("#dbeafe"))
    pdf.drawString(company_title_x, company_title_y - 8 * mm, "Booking Invoice / فاتورة حجز")
    if company_name:
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(colors.HexColor("#bfdbfe"))
        pdf.drawString(company_title_x, company_title_y - 13 * mm, company_name)

    # Invoice meta on the right side of the banner
    meta_x = width - margin_r
    meta_col_label_x = meta_x - 55 * mm
    meta_right = meta_x
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(colors.HexColor("#dbeafe"))

    def _banner_row(y, label, value):
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(colors.HexColor("#dbeafe"))
        pdf.drawString(meta_col_label_x, y, f"{label}:")
        pdf.setFont("Helvetica-Bold", 9)
        pdf.setFillColor(colors.white)
        pdf.drawRightString(meta_right, y, _s(value))

    b_y = height - 18 * mm
    _banner_row(b_y, "Invoice No", invoice_number)
    _banner_row(b_y - 12, "Booking ID", f"BK-{int(booking_id):06d}" if booking_id else "")
    _banner_row(b_y - 24, "Date", generated_date)

    # ====== Company + Customer blocks ======
    block_top = height - banner_h - 12 * mm

    # Column 1: From (Company)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(colors.HexColor("#64748b"))
    pdf.drawString(margin_l, block_top, "FROM")
    cursor = block_top - 14
    company_lines = [company_name]
    if company_address:
        company_lines.append(company_address)
    if company_phone:
        company_lines.append(f"Phone: {company_phone}")
    if company_email:
        company_lines.append(f"Email: {company_email}")
    if tax_number:
        company_lines.append(f"Tax / CR: {tax_number}")
    cursor = _draw_text_lines(pdf, margin_l, cursor, company_lines, font="Helvetica", size=9.5, color=colors.HexColor("#0f172a"))

    # Column 2: Bill to (Customer)
    col2_x = margin_l + content_w // 2 + 8 * mm
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(colors.HexColor("#64748b"))
    pdf.drawString(col2_x, block_top, "BILL TO")
    cursor2 = block_top - 14
    customer_lines = [guest_name]
    if guest_phone:
        customer_lines.append(f"Phone: {guest_phone}")
    if guest_email:
        customer_lines.append(f"Email: {guest_email}")
    cursor2 = _draw_text_lines(pdf, col2_x, cursor2, customer_lines, font="Helvetica", size=9.5, color=colors.HexColor("#0f172a"))

    # ====== Booking info section ======
    section_top = min(cursor, cursor2) - 10 * mm
    section_y = _draw_section_title(pdf, margin_l, section_top, content_w, "BOOKING INFORMATION")

    # Two columns inside
    col_w = content_w // 2 - 6 * mm
    rows_left = [
        ("Arrival", check_in or "-"),
        ("Departure", check_out or "-"),
        ("Nights", f"{nights} night(s)"),
        ("Rooms", f"{rooms} room(s)"),
        ("Guests", f"{guests} guest(s)"),
    ]
    rows_right = [
        ("Payment method", payment_method or "-"),
        ("Payment status", payment_status or "-"),
        ("Booking status", booking_status or "-"),
    ]
    y_after_left = _draw_info_rows(pdf, margin_l, section_y, rows_left)
    y_after_right = _draw_info_rows(pdf, margin_l + content_w // 2 + 4 * mm, section_y, rows_right)

    # ====== Amounts table ======
    table_top = min(y_after_left, y_after_right) - 10 * mm
    table_y = _draw_section_title(pdf, margin_l, table_top, content_w, "AMOUNTS")

    # Table header
    table_x = margin_l
    table_x2 = width - margin_r
    pdf.setFillColor(colors.HexColor("#f1f5f9"))
    pdf.setStrokeColor(colors.HexColor("#e2e8f0"))
    pdf.rect(table_x, table_y - 6, table_x2 - table_x, 14, stroke=1, fill=1)
    pdf.setFont("Helvetica-Bold", 9)
    pdf.setFillColor(colors.HexColor("#0f172a"))
    pdf.drawString(table_x + 4 * mm, table_y - 1, "Description")
    pdf.drawRightString(table_x2 - 108 * mm, table_y - 1, "Qty")
    pdf.drawRightString(table_x2 - 60 * mm, table_y - 1, "Unit")
    pdf.drawRightString(table_x2 - 20 * mm, table_y - 1, "Amount")

    def _row(y, desc, qty, unit, amount, alt=False):
        if alt:
            pdf.setFillColor(colors.HexColor("#f8fafc"))
            pdf.setStrokeColor(colors.HexColor("#e2e8f0"))
            pdf.rect(table_x, y - 1, table_x2 - table_x, 14, stroke=0, fill=1)
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(colors.HexColor("#0f172a"))
        pdf.drawString(table_x + 4 * mm, y + 3, _s(desc))
        pdf.drawRightString(table_x2 - 108 * mm, y + 3, _s(qty))
        pdf.drawRightString(table_x2 - 60 * mm, y + 3, f"{_s(unit)} {currency}")
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawRightString(table_x2 - 20 * mm, y + 3, f"{_s(amount)} {currency}")
        return y - 14

    row_y = table_y - 20
    try:
        nights_val = int(nights)
    except Exception:
        nights_val = 1
    try:
        if manual_price is None or str(manual_price).strip() == "":
            unit_val = float(unit_price)
        else:
            unit_val = float(manual_price)
    except Exception:
        unit_val = 0
    sub_total = round(unit_val * nights_val, 3)
    if manual_price is None or str(manual_price).strip() == "":
        row_y = _row(row_y, "Room stay per nights", nights_val, f"{unit_val:.3f}", f"{sub_total:.3f}", alt=False)
    else:
        row_y = _row(row_y, f"Room stay (manual rate)", nights_val, f"{float(manual_price):.3f}", f"{sub_total:.3f}", alt=False)
        row_y = _row(row_y, "Manual override indicator", 1, "0.000", "0.000", alt=True)

    # Extra rows if any special prices exist are not rendered in detail here.
    # Add separator and total row.
    row_y -= 2
    pdf.setStrokeColor(colors.HexColor("#e2e8f0"))
    pdf.setLineWidth(0.4)
    pdf.line(table_x, row_y, table_x2, row_y)
    row_y -= 14

    try:
        total_val = float(total)
    except Exception:
        total_val = sub_total
    difference = round(total_val - sub_total, 3)

    if abs(difference) > 0.001:
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(colors.HexColor("#0f172a"))
        pdf.drawString(table_x + 4 * mm, row_y + 3, "Adjustments / extras / taxes")
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawRightString(table_x2 - 20 * mm, row_y + 3, f"{difference:+.3f} {currency}")
        row_y -= 14

    try:
        adv_val = float(advance)
    except Exception:
        adv_val = 0
    try:
        rem_val = float(remaining)
    except Exception:
        rem_val = 0

    if adv_val > 0.0005:
        pdf.setFillColor(colors.HexColor("#dcfce7"))
        pdf.setStrokeColor(colors.HexColor("#bbf7d0"))
        pdf.rect(table_x, row_y - 1, table_x2 - table_x, 14, stroke=1, fill=1)
        pdf.setFont("Helvetica", 9)
        pdf.setFillColor(colors.HexColor("#166534"))
        pdf.drawString(table_x + 4 * mm, row_y + 3, "Advance paid (المبلغ المدفوع مقدماً)")
        pdf.setFont("Helvetica-Bold", 9)
        pdf.setFillColor(colors.HexColor("#166534"))
        pdf.drawRightString(table_x2 - 20 * mm, row_y + 3, f"-{adv_val:.3f} {currency}")
        row_y -= 16

    # Total block
    pdf.setFillColor(colors.HexColor("#2563eb"))
    pdf.rect(table_x, row_y - 3, table_x2 - table_x, 22, stroke=0, fill=1)
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(colors.white)
    pdf.drawString(table_x + 4 * mm, row_y + 2, "TOTAL (الإجمالي)")
    pdf.drawRightString(table_x2 - 150 * mm, row_y + 2, f"{adv_val:.3f} {currency} paid")
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawRightString(table_x2 - 20 * mm, row_y + 2, f"{total_val:.3f} {currency}")
    row_y -= 24

    # Balance due
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(colors.HexColor("#0f172a"))
    pdf.drawString(table_x + 4 * mm, row_y, "Balance due (المبلغ المتبقي):")
    pdf.setFont("Helvetica-Bold", 12)
    pdf.setFillColor(colors.HexColor("#b45309"))
    pdf.drawRightString(table_x2 - 20 * mm, row_y, f"{rem_val:.3f} {currency}")
    row_y -= 22

    # ====== Terms and Rules block ======
    terms_y = max(row_y - 6 * mm, 60 * mm)
    terms_y = _draw_section_title(pdf, margin_l, terms_y, content_w, "TERMS AND RULES / الشروط والقوانين")
    pdf.setFont("Helvetica-Bold", 8.5)
    pdf.setFillColor(colors.HexColor("#0f172a"))
    pdf.drawString(margin_l, terms_y - 2, "Please read the Terms and Rules:")
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(colors.HexColor("#2563eb"))
    pdf.drawString(margin_l, terms_y - 14, resolved_terms_url)
    try:
        pdf.linkURL(resolved_terms_url, (margin_l, terms_y - 16, margin_l + 185 * mm, terms_y - 2), relative=0)
    except Exception:
        pass
    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(colors.HexColor("#64748b"))
    pdf.drawString(margin_l, terms_y - 26, "يرجى قراءة الشروط والقوانين:")
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(colors.HexColor("#2563eb"))
    pdf.drawString(margin_l, terms_y - 38, resolved_terms_url)
    try:
        pdf.linkURL(resolved_terms_url, (margin_l, terms_y - 40, margin_l + 185 * mm, terms_y - 26), relative=0)
    except Exception:
        pass

    # ====== Footer ======
    footer_y = 18 * mm
    pdf.setStrokeColor(colors.HexColor("#e5e7eb"))
    pdf.setLineWidth(0.5)
    pdf.line(margin_l, footer_y + 4, width - margin_r, footer_y + 4)

    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(colors.HexColor("#64748b"))
    pdf.drawString(margin_l, footer_y, company_name)
    if company_phone:
        pdf.drawCentredString(width / 2, footer_y, f"Phone: {company_phone}")
    pdf.drawRightString(width - margin_r, footer_y, f"Page 1 of 1")

    footer_note_y = footer_y - 14
    if footer_note:
        note_lines = str(footer_note).splitlines() or [str(footer_note)]
        cursor_note = footer_note_y
        for ln in note_lines:
            if cursor_note < 8 * mm:
                break
            pdf.setFont("Helvetica", 8)
            pdf.setFillColor(colors.HexColor("#475569"))
            pdf.drawString(margin_l, cursor_note, ln)
            cursor_note -= 11

    pdf.showPage()
    pdf.save()

    buffer.seek(0)
    return buffer


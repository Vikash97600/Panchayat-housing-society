import os
import datetime
import logging
from io import BytesIO
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone
from django.template.loader import render_to_string

# ReportLab imports
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.graphics.shapes import Drawing, Rect

from ..models import Invoice, Due

logger = logging.getLogger(__name__)

def generate_invoice_number():
    """
    Generates a unique invoice number of the format INV-YYYY-NNN
    using an atomic lock to prevent duplicates.
    """
    current_year = datetime.datetime.now().year
    prefix = f"INV-{current_year}-"
    
    with transaction.atomic():
        last_invoice = Invoice.objects.filter(
            invoice_number__startswith=prefix
        ).select_for_update().order_by('-invoice_number').first()
        
        if last_invoice:
            try:
                last_num_str = last_invoice.invoice_number.split('-')[-1]
                next_num = int(last_num_str) + 1
            except (ValueError, IndexError):
                next_num = 1
        else:
            next_num = 1
            
        return f"{prefix}{next_num:03d}"

def send_invoice_email(invoice, due, pdf_content):
    """
    Send invoice email notification to the resident with the PDF attached.
    """
    resident_name = due.resident.get_full_name() or due.resident.username
    month_name = due.month.strftime('%B %Y')
    society_name = due.society.name if due.society else "Panchayat Housing Society"
    
    subject = f"{society_name} - Maintenance Invoice {invoice.invoice_number}"
    body = (
        f"Dear {resident_name},\n\n"
        f"Your maintenance payment of ₹{due.amount:,.2f} for the month of {month_name} "
        f"has been received successfully by {society_name}.\n\n"
        f"Please find the official receipt invoice {invoice.invoice_number} attached to this email.\n\n"
        f"Thank you,\n"
        f"Management Committee, {society_name}"
    )
    
    try:
        email = EmailMessage(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'office@panchayat.com',
            to=[due.resident.email]
        )
        filename = f"{invoice.invoice_number}.pdf"
        email.attach(filename, pdf_content, 'application/pdf')
        email.send(fail_silently=False)
        logger.info(f"Invoice email sent successfully to {due.resident.email}")
    except Exception as e:
        logger.error(f"Failed to send invoice email: {e}")

def draw_mock_qr():
    """Draws a vector mock QR code for ReportLab."""
    d = Drawing(60, 60)
    d.add(Rect(0, 0, 60, 60, fillColor=colors.HexColor("#f1f5f9"), strokeColor=colors.HexColor("#cbd5e1"), strokeWidth=1))
    
    # Outer Corners
    d.add(Rect(5, 5, 15, 15, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    d.add(Rect(8, 8, 9, 9, fillColor=colors.white, strokeColor=None))
    d.add(Rect(10, 10, 5, 5, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    
    d.add(Rect(40, 5, 15, 15, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    d.add(Rect(43, 8, 9, 9, fillColor=colors.white, strokeColor=None))
    d.add(Rect(45, 10, 5, 5, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    
    d.add(Rect(5, 40, 15, 15, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    d.add(Rect(8, 43, 9, 9, fillColor=colors.white, strokeColor=None))
    d.add(Rect(10, 45, 5, 5, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    
    # Small inner mock pixel blocks
    d.add(Rect(30, 30, 10, 10, fillColor=colors.HexColor("#4f46e5"), strokeColor=None))
    d.add(Rect(25, 20, 5, 5, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    d.add(Rect(20, 25, 5, 5, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    d.add(Rect(40, 25, 10, 5, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    d.add(Rect(30, 45, 5, 10, fillColor=colors.HexColor("#1e293b"), strokeColor=None))
    return d

def generate_invoice_pdf(due):
    """
    Generates PDF invoice, saves it in the database and MEDIA folder,
    and sends it via email. Uses WeasyPrint with a ReportLab fallback.
    """
    if not due.is_paid:
        logger.warning(f"Attempted to generate invoice for unpaid due ID {due.id}")
        return None

    existing_invoice = Invoice.objects.filter(maintenance=due).first()
    if existing_invoice:
        logger.info(f"Invoice already exists for due ID {due.id}: {existing_invoice.invoice_number}")
        return existing_invoice

    invoice_number = generate_invoice_number()
    logger.info(f"Generating invoice {invoice_number} for due ID {due.id}")
    
    # Save Invoice record first so it has an ID/number
    invoice = Invoice(
        user=due.resident,
        maintenance=due,
        amount=due.amount,
        invoice_number=invoice_number
    )
    
    # Context variables
    society = due.society
    resident_name = due.resident.get_full_name() or due.resident.username
    flat_no = due.resident.flat_no or (due.resident.resident_profile.flat_no if hasattr(due.resident, 'resident_profile') else '-')
    wing = due.resident.wing or (due.resident.resident_profile.wing_no if hasattr(due.resident, 'resident_profile') else '-')
    
    amount_val = float(due.amount)
    maintenance_charge = round(amount_val * 0.75, 2)
    water_charge = round(amount_val * 0.15, 2)
    sinking_fund = round(amount_val * 0.10, 2)
    
    diff = round(amount_val - (maintenance_charge + water_charge + sinking_fund), 2)
    if diff != 0.0:
        maintenance_charge = round(maintenance_charge + diff, 2)
        
    invoice_date = timezone.now().strftime('%d-%b-%Y')
    payment_date = due.paid_at.strftime('%d-%b-%Y %H:%M') if due.paid_at else timezone.now().strftime('%d-%b-%Y %H:%M')
    payment_mode = 'UPI / Net Banking' if due.payment_ref else 'Cash'
    transaction_id = due.payment_ref or 'N/A'
    month_name = due.month.strftime('%B %Y')
    
    # Fetch Secretary and Treasurer names
    secretary_name = "Secretary"
    treasurer_name = "Treasurer"
    if society:
        try:
            from apps.accounts.models import CommitteeMember, CustomUser
            sec_member = CommitteeMember.objects.filter(society=society, role='secretary').select_related('user').first()
            if sec_member:
                secretary_name = sec_member.user.get_full_name() or sec_member.user.username
            else:
                sec_user = CustomUser.objects.filter(society=society, role='secretary').first()
                if sec_user:
                    secretary_name = sec_user.get_full_name() or sec_user.username

            treas_member = CommitteeMember.objects.filter(society=society, role='treasurer').select_related('user').first()
            if treas_member:
                treasurer_name = treas_member.user.get_full_name() or treas_member.user.username
            else:
                treas_user = CustomUser.objects.filter(society=society, role='treasurer').first()
                if treas_user:
                    treasurer_name = treas_user.get_full_name() or treas_user.username
        except Exception as e:
            logger.warning(f"Error resolving committee names: {e}")

    # Signature paths
    secretary_sig_path = None
    treasurer_sig_path = None
    if society:
        if society.secretary_signature:
            try:
                secretary_sig_path = society.secretary_signature.path
            except NotImplementedError:
                secretary_sig_path = society.secretary_signature.url
        if society.treasurer_signature:
            try:
                treasurer_sig_path = society.treasurer_signature.path
            except NotImplementedError:
                treasurer_sig_path = society.treasurer_signature.url

    context = {
        'society': society,
        'invoice': invoice,
        'resident_name': resident_name,
        'flat_no': flat_no,
        'wing': wing,
        'email': due.resident.email,
        'phone': due.resident.phone,
        'invoice_date': invoice_date,
        'payment_date': payment_date,
        'payment_mode': payment_mode,
        'transaction_id': transaction_id,
        'month_name': month_name,
        'maintenance_charge': f"{maintenance_charge:,.2f}",
        'water_charge': f"{water_charge:,.2f}",
        'sinking_fund': f"{sinking_fund:,.2f}",
        'total_amount': f"{amount_val:,.2f}",
        'secretary_signature_url': secretary_sig_path,
        'treasurer_signature_url': treasurer_sig_path,
        'secretary_name': secretary_name,
        'treasurer_name': treasurer_name,
    }
    
    pdf_content = None
    
    # 1. Attempt rendering using WeasyPrint
    try:
        from weasyprint import HTML
        html_content = render_to_string('invoice_pdf.html', context)
        pdf_buffer = BytesIO()
        HTML(string=html_content, base_url=settings.BASE_DIR).write_pdf(pdf_buffer)
        pdf_content = pdf_buffer.getvalue()
        pdf_buffer.close()
        logger.info("Successfully generated invoice PDF via WeasyPrint engine.")
    except Exception as e:
        logger.warning(f"WeasyPrint PDF rendering failed or not installed: {e}. Falling back to ReportLab.")
        
        # 2. ReportLab Fallback Generator
        pdf_content = generate_reportlab_fallback(due, invoice, context)

    # Save PDF contents to FileField and database
    filename = f"{invoice_number}.pdf"
    invoice.invoice_file.save(filename, ContentFile(pdf_content), save=False)
    invoice.save()
    
    logger.info(f"Invoice {invoice_number} saved successfully.")
    
    # Send email notification with attachment
    transaction.on_commit(lambda: send_invoice_email(invoice, due, pdf_content))
    
    return invoice

def generate_reportlab_fallback(due, invoice, context):
    """
    Renders a high-fidelity professional receipt matching the custom layout
    using pure ReportLab.
    """
    society = context['society']
    buffer = BytesIO()
    
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    # Corporate Palette
    primary_color = colors.HexColor("#4f46e5")    # Indigo
    secondary_color = colors.HexColor("#8b5cf6")  # Purple
    text_color = colors.HexColor("#1e293b")
    grey_color = colors.HexColor("#64748b")
    light_bg = colors.HexColor("#f8fafc")
    border_color = colors.HexColor("#e2e8f0")
    
    title_style = ParagraphStyle(
        'SocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=18,
        textColor=primary_color,
        spaceAfter=4
    )
    
    meta_style = ParagraphStyle(
        'SocMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=grey_color,
        leading=12
    )
    
    inv_title_style = ParagraphStyle(
        'InvTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        textColor=colors.HexColor("#1e293b"),
        alignment=2 # Right
    )
    
    body_style = ParagraphStyle(
        'BodyText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        textColor=text_color,
        leading=14
    )
    
    bold_style = ParagraphStyle(
        'BoldText',
        parent=body_style,
        fontName='Helvetica-Bold'
    )
    
    right_body_style = ParagraphStyle(
        'RightBody',
        parent=body_style,
        alignment=2
    )
    
    right_bold_style = ParagraphStyle(
        'RightBold',
        parent=bold_style,
        alignment=2
    )

    story = []
    
    # 1. Header (Society details on left, TAX INVOICE + PAID stamp on right)
    soc_text = (
        f"<b>{society.name if society else 'PANCHAYAT HOUSING SOCIETY'}</b><br/>"
        f"{society.address if society else 'Panchayat Headquarters'}<br/>"
    )
    if society and society.registration_number:
        soc_text += f"Reg No: {society.registration_number}<br/>"
    if society and society.contact:
        soc_text += f"Contact: {society.contact}<br/>"
        
    left_p = Paragraph(soc_text, title_style if not society else ParagraphStyle('SocName', parent=title_style, fontSize=16))
    if society:
        # Wrap address/details in meta style
        left_details = f"{society.address}"
        if society.city: left_details += f", {society.city}"
        if society.state: left_details += f", {society.state}"
        details_text = f"{left_details}<br/>"
        if society.registration_number:
            details_text += f"<b>Reg No:</b> {society.registration_number}<br/>"
        if society.contact:
            details_text += f"<b>Contact:</b> {society.contact}<br/>"
        left_p = Paragraph(f"<font size='16' color='#4f46e5'><b>{society.name}</b></font><br/>{details_text}", meta_style)

    right_p = Paragraph("TAX INVOICE<br/><br/><font color='#10b981'><b>STATUS: PAID ✅</b></font>", inv_title_style)
    
    header_table = Table([[left_p, right_p]], colWidths=[320, 200])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=2, color=primary_color, spaceBefore=0, spaceAfter=15))
    
    # 2. Info Grid (Bill To on left, Invoice Details on right)
    bill_to_html = (
      f"<font color='#4f46e5'><b>BILL TO</b></font><br/>"
      f"<font size='12'><b>{context['resident_name']}</b></font><br/>"
      f"Wing {context['wing']}, Flat {context['flat_no']}<br/>"
      f"Email: {context['email']}"
    )
    if context.get('phone'):
        bill_to_html += f"<br/>Contact: {context['phone']}"
        
    bill_to_p = Paragraph(bill_to_html, body_style)
    
    meta_p = Paragraph(
        f"<font color='#4f46e5'><b>RECEIPT DETAILS</b></font><br/>"
        f"<b>Invoice Number:</b> {invoice.invoice_number}<br/>"
        f"<b>Invoice Date:</b> {context['invoice_date']}<br/>"
        f"<b>Payment Date:</b> {context['payment_date']}<br/>"
        f"<b>Payment Mode:</b> {context['payment_mode']}<br/>"
        f"<b>Transaction ID:</b> {context['transaction_id']}",
        body_style
    )
    
    info_table = Table([[bill_to_p, meta_p]], colWidths=[250, 270])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,0), light_bg),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOX', (0,0), (0,0), 1, border_color),
        ('LINELEFT', (0,0), (0,0), 4, primary_color),
        ('TOPPADDING', (0,0), (-1,-1), 12),
        ('BOTTOMPADDING', (0,0), (-1,-1), 12),
        ('LEFTPADDING', (0,0), (0,0), 12),
        ('LEFTPADDING', (1,0), (1,0), 20),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 20))
    
    # 3. Charges Table
    header_left = ParagraphStyle('HL', parent=bold_style, textColor=colors.white)
    header_right = ParagraphStyle('HR', parent=right_bold_style, textColor=colors.white)
    
    charges_data = [
        [Paragraph("Charge Description", header_left), Paragraph("Amount (INR)", header_right)],
        [
            Paragraph(f"Monthly Maintenance Charges (Period: {context['month_name']})", body_style),
            Paragraph(f"₹{context['maintenance_charge']}", right_body_style)
        ],
        [
            Paragraph("Water & Sewerage Utility Contribution", body_style),
            Paragraph(f"₹{context['water_charge']}", right_body_style)
        ],
        [
            Paragraph("Sinking & Repairs Fund Contribution", body_style),
            Paragraph(f"₹{context['sinking_fund']}", right_body_style)
        ],
        [
            Paragraph("<b>TOTAL AMOUNT PAID</b>", bold_style),
            Paragraph(f"<b>₹{context['total_amount']}</b>", right_bold_style)
        ]
    ]
    
    charges_table = Table(charges_data, colWidths=[380, 140])
    charges_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), primary_color),
        ('TOPPADDING', (0,0), (-1,0), 8),
        ('BOTTOMPADDING', (0,0), (-1,0), 8),
        ('TOPPADDING', (0,1), (-1,-1), 10),
        ('BOTTOMPADDING', (0,1), (-1,-1), 10),
        ('LINEBELOW', (0,1), (-1,-2), 0.5, border_color),
        ('BACKGROUND', (0,4), (-1,4), colors.HexColor("#f5f3ff")),
        ('LINEABOVE', (0,4), (-1,4), 1.5, primary_color),
        ('LINEBELOW', (0,4), (-1,4), 1.5, primary_color),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(charges_table)
    story.append(Spacer(1, 25))
    
    # 4. Footer Section (QR code + signature columns)
    qr_flowable = draw_mock_qr()
    
    secretary_name = context.get('secretary_name', 'Secretary')
    treasurer_name = context.get('treasurer_name', 'Treasurer')
    
    # Secretary Signature
    sec_sig_element = Paragraph(f"<font name='Times-Italic' size='14'>{secretary_name}</font>", body_style)
    if society and society.secretary_signature:
        try:
            sec_sig_element = RLImage(society.secretary_signature.path, width=110, height=40)
        except Exception:
            pass
            
    # Treasurer Signature
    treas_sig_element = Paragraph(f"<font name='Times-Italic' size='14'>{treasurer_name}</font>", body_style)
    if society and society.treasurer_signature:
        try:
            treas_sig_element = RLImage(society.treasurer_signature.path, width=110, height=40)
        except Exception:
            pass
            
    # Create Signature layouts
    sig_layout_data = [
        [sec_sig_element, treas_sig_element],
        [Paragraph(f"<b>{secretary_name}</b><br/><font size='8' color='gray'>Secretary</font>", body_style), 
         Paragraph(f"<b>{treasurer_name}</b><br/><font size='8' color='gray'>Treasurer</font>", body_style)]
    ]
    sig_subtable = Table(sig_layout_data, colWidths=[150, 150])
    sig_subtable.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'BOTTOM'),
        ('LINEABOVE', (0,1), (-1,1), 1, colors.HexColor("#cbd5e1")),
        ('TOPPADDING', (0,1), (-1,1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2),
    ]))
    
    footer_table_data = [
        [qr_flowable, sig_subtable]
    ]
    
    footer_table = Table(footer_table_data, colWidths=[150, 370])
    footer_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN', (1,0), (1,0), 'RIGHT'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(footer_table)
    story.append(Spacer(1, 10))
    
    # 5. System generated note
    story.append(HRFlowable(width="100%", thickness=0.5, color=border_color, spaceBefore=10, spaceAfter=8))
    
    footer_style = ParagraphStyle(
        'InvoiceFooter',
        parent=body_style,
        fontSize=8,
        textColor=grey_color,
        alignment=1,
        leading=10
    )
    
    story.append(Paragraph("This is a computer-generated tax invoice/receipt and does not require a physical stamp.", footer_style))
    story.append(Paragraph(f"For billing inquiries, please contact the management office of {society.name if society else 'the society'}.", footer_style))
    if society and society.contact:
        story.append(Paragraph(f"Email/Phone: {society.contact}", footer_style))
        
    doc.build(story)
    pdf_content = buffer.getvalue()
    buffer.close()
    return pdf_content

import os
from io import BytesIO
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage, HRFlowable
)
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing

# Constants
LOGO_PATH = os.path.join("app", "static", "emr", "logo.png")
COMPANY_NAME = "PawsPalConnect"
CEO_NAME = "Rakeesh Jha"

# Modern 2027 Color Palette
COLOR_PRIMARY = colors.HexColor('#0F172A')       # Deep Slate
COLOR_SECONDARY = colors.HexColor('#64748B')     # Cool Slate
COLOR_ACCENT = colors.HexColor('#3B82F6')        # Crisp Blue
COLOR_BG_LIGHT = colors.HexColor('#F8FAFC')      # Off-white
COLOR_BORDER = colors.HexColor('#E2E8F0')        # Light Gray Border

COLOR_FLAG_HIGH = colors.HexColor('#F59E0B')     # Amber
COLOR_FLAG_LOW = colors.HexColor('#3B82F6')      # Blue
COLOR_FLAG_CRITICAL = colors.HexColor('#EF4444') # Red
COLOR_FLAG_NORMAL = colors.HexColor('#10B981')   # Emerald
COLOR_SIGNATURE_INK = colors.HexColor('#1E40AF') # Signature Blue (Indigo-800)


class LabResultPDFGenerator:
    """Class to generate premium 2027-style PDF Lab Reports."""

    def __init__(self):
        self.styles = getSampleStyleSheet()
        
        # Typography Hierarchy
        self.styles.add(ParagraphStyle(
            name='ModernTitle',
            parent=self.styles['Heading1'],
            alignment=1, # Center
            textColor=COLOR_PRIMARY,
            fontName='Helvetica-Bold',
            fontSize=26,
            spaceAfter=12,
            textTransform='uppercase',
            letterSpacing=2
        ))
        
        self.styles.add(ParagraphStyle(
            name='ModernSubTitle',
            parent=self.styles['Normal'],
            alignment=1,
            textColor=COLOR_ACCENT,
            fontName='Helvetica',
            fontSize=12,
            spaceAfter=28,
            letterSpacing=3
        ))
        
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            textColor=COLOR_PRIMARY,
            fontName='Helvetica-Bold',
            fontSize=14,
            spaceAfter=8,
            spaceBefore=16,
        ))
        
        self.styles.add(ParagraphStyle(
            name='LabelText',
            parent=self.styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9,
            textColor=COLOR_SECONDARY,
            textTransform='uppercase'
        ))
        
        self.styles.add(ParagraphStyle(
            name='ValueText',
            parent=self.styles['Normal'],
            fontName='Helvetica',
            fontSize=11,
            textColor=COLOR_PRIMARY,
        ))
        
        self.styles.add(ParagraphStyle(
            name='SummaryText',
            parent=self.styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            leading=14,
            textColor=COLOR_PRIMARY,
        ))
        
        self.styles.add(ParagraphStyle(
            name='SignatureName',
            parent=self.styles['Normal'],
            alignment=1,
            fontSize=12,
            fontName='Helvetica-Bold',
            textColor=COLOR_PRIMARY,
            spaceBefore=10
        ))
        
        self.styles.add(ParagraphStyle(
            name='SignatureRole',
            parent=self.styles['Normal'],
            alignment=1,
            fontSize=10,
            fontName='Helvetica',
            textColor=COLOR_SECONDARY,
        ))
        
        self.styles.add(ParagraphStyle(
            name='VerifiedStamp',
            parent=self.styles['Normal'],
            alignment=1,
            fontSize=7,
            textColor=colors.white,
            fontName='Helvetica-Bold',
            textTransform='uppercase',
            leading=8
        ))

        self.styles.add(ParagraphStyle(
            name='SignatureInk',
            parent=self.styles['Normal'],
            alignment=1,
            fontSize=22, # Larger for better visibility
            fontName='Times-BoldItalic', 
            textColor=COLOR_SIGNATURE_INK,
            leading=24
        ))
        
    def _create_header(self, elements):
        """Adds a sleek modern header."""
        if os.path.exists(LOGO_PATH):
            try:
                # Add elegant top spacing
                elements.append(Spacer(1, 0.2*inch))
                # Adjust width and height to maintain logo aspect ratio better
                logo = RLImage(LOGO_PATH, width=2.5*inch, height=2.5*inch)
                logo.hAlign = 'CENTER'
                elements.append(logo)
                elements.append(Spacer(1, 0.1*inch))
            except Exception:
                pass
        
        elements.append(Paragraph(COMPANY_NAME, self.styles['ModernTitle']))
        elements.append(Paragraph("Diagnostic Medical Report", self.styles['ModernSubTitle']))
        # Clean separator line
        elements.append(HRFlowable(width="100%", thickness=1, color=COLOR_BORDER, spaceAfter=24, spaceBefore=4))

    def _create_patient_info(self, pet_name, owner_name, date_str, panel_name, pet_details=None):
        """Creates a modern patient info grid with detailed vitals and profile."""
        pet_details = pet_details or {}
        
        # Extract pet info
        weight = pet_details.get('weight', 'N/A')
        temp = pet_details.get('temperature', 'N/A')
        gender = pet_details.get('gender', 'Unknown')
        breed = pet_details.get('breed', 'Unknown')
        species = pet_details.get('species', 'Unknown')
        
        data = [
            # Row 1
            [Paragraph("PATIENT NAME", self.styles['LabelText']), 
             Paragraph("SPECIES / BREED", self.styles['LabelText']),
             Paragraph("REPORT DATE", self.styles['LabelText'])],
            
            [Paragraph(pet_name, self.styles['ValueText']), 
             Paragraph(f"{species} / {breed}", self.styles['ValueText']),
             Paragraph(date_str, self.styles['ValueText'])],
            
            # Row 2
            [Paragraph("OWNER NAME", self.styles['LabelText']), 
             Paragraph("GENDER", self.styles['LabelText']),
             Paragraph("TEST PANEL(S)", self.styles['LabelText'])],
            
            [Paragraph(owner_name, self.styles['ValueText']), 
             Paragraph(gender, self.styles['ValueText']),
             Paragraph(panel_name, self.styles['ValueText'])],
            
            # Row 3 (Vitals)
            [Paragraph("WEIGHT", self.styles['LabelText']), 
             Paragraph("TEMPERATURE", self.styles['LabelText']),
             Paragraph("", self.styles['LabelText'])],
            
            [Paragraph(f"{weight} kg" if weight != 'N/A' else 'N/A', self.styles['ValueText']), 
             Paragraph(f"{temp} \u00b0C" if temp != 'N/A' else 'N/A', self.styles['ValueText']),
             Paragraph("", self.styles['ValueText'])],
        ]
        
        # Adjust column widths for 3-column layout
        col_width = 7.5 * inch / 3.0
        info_table = Table(data, colWidths=[col_width, col_width, col_width])
        info_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('BOTTOMPADDING', (0,0), (-1,0), 2),
            ('TOPPADDING', (0,1), (-1,1), 0),
            ('BOTTOMPADDING', (0,1), (-1,1), 12),
            ('BOTTOMPADDING', (0,2), (-1,2), 2),
            ('TOPPADDING', (0,3), (-1,3), 0),
            ('BOTTOMPADDING', (0,3), (-1,3), 12),
            ('BOTTOMPADDING', (0,4), (-1,4), 2),
            ('TOPPADDING', (0,5), (-1,5), 0),
            ('BOTTOMPADDING', (0,5), (-1,5), 12),
        ]))
        return info_table

    def _create_results_table(self, items):
        """Creates a gorgeous, minimalistic data table."""
        # Header Row
        data = [['ANALYTE', 'RESULT', 'REFERENCE RANGE', 'FLAG']]
        
        # Data Rows
        for it in items:
            analyte_name = it.analyte_name if hasattr(it, 'analyte_name') else it.get('analyte_name', '')
            val = it.value if hasattr(it, 'value') else it.get('value', '')
            unit = it.unit if hasattr(it, 'unit') else it.get('unit', '')
            ref_low = it.reference_low if hasattr(it, 'reference_low') else it.get('reference_low')
            ref_high = it.reference_high if hasattr(it, 'reference_high') else it.get('reference_high')
            flag = it.flag if hasattr(it, 'flag') else it.get('flag', 'normal')
            
            val_str = f"{val} {unit}"
            # Ensure reference string is clean
            ref_low_str = f"{ref_low}" if ref_low is not None else "0"
            ref_high_str = f"{ref_high}" if ref_high is not None else "∞"
            ref_str = f"{ref_low_str} - {ref_high_str}"

            # Clean up Enum strings (e.g., "ResultFlag.normal" -> "NORMAL")
            raw_flag = getattr(flag, 'value', flag)
            flag_str = str(raw_flag).split('.')[-1].upper()
            if flag_str == "NORMAL" and "RESULTFLAG" in str(raw_flag).upper():
                flag_str = "NORMAL"

            data.append([analyte_name, val_str, ref_str, flag_str])

        table = Table(data, colWidths=[2.5*inch, 2.0*inch, 2.0*inch, 1.0*inch])
        
        # Modern Table Style
        base_style = [
            # Header
            ('TEXTCOLOR', (0,0), (-1,0), COLOR_SECONDARY),
            ('ALIGN', (0,0), (-1,0), 'LEFT'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 9),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('TOPPADDING', (0,0), (-1,0), 12),
            ('LINEBELOW', (0,0), (-1,0), 1.5, COLOR_PRIMARY), # Strong header line
            
            # Body
            ('ALIGN', (0,1), (-1,-1), 'LEFT'),
            ('FONTNAME', (0,1), (-1,-1), 'Helvetica'),
            ('FONTSIZE', (0,1), (-1,-1), 10.5),
            ('BOTTOMPADDING', (0,1), (-1,-1), 10),
            ('TOPPADDING', (0,1), (-1,-1), 10),
            ('LINEBELOW', (0,1), (-1,-1), 0.5, COLOR_BORDER), # Subtle row dividers
            
            # Subtle row alternates
        ]
        
        # Apply conditional formatting
        for i, row in enumerate(data[1:], start=1):
            if i % 2 == 0:
                base_style.append(('BACKGROUND', (0, i), (-1, i), COLOR_BG_LIGHT))
                
            flag_val = row[3]
            # Flag column centering and bolding
            base_style.append(('ALIGN', (3, i), (3, i), 'CENTER'))
            base_style.append(('FONTNAME', (3, i), (3, i), 'Helvetica-Bold'))
            base_style.append(('FONTSIZE', (3, i), (3, i), 9))
            
            if flag_val == 'HIGH':
                base_style.append(('TEXTCOLOR', (3, i), (3, i), COLOR_FLAG_HIGH))
            elif flag_val == 'LOW':
                base_style.append(('TEXTCOLOR', (3, i), (3, i), COLOR_FLAG_LOW))
            elif flag_val == 'CRITICAL':
                base_style.append(('TEXTCOLOR', (3, i), (3, i), COLOR_FLAG_CRITICAL))
                base_style.append(('FONTNAME', (0, i), (-1, i), 'Helvetica-Bold')) # Bold entire row if critical
            else:
                base_style.append(('TEXTCOLOR', (3, i), (3, i), COLOR_FLAG_NORMAL))

        table.setStyle(TableStyle(base_style))
        return table

    def _create_signature_drawing(self, name):
        """Creates a stylized drawing with the name and a pen-stroke flourish."""
        d = Drawing(2.0*inch, 0.6*inch)
        
        # Add the name
        # We use a slightly randomized rotation for authenticity
        import random
        rot = random.uniform(-2, 2)
        
        from reportlab.graphics.shapes import String, PolyLine, Group
        
        s = String(1.0*inch, 0.25*inch, name, 
                   fontName='Times-BoldItalic', 
                   fontSize=20, 
                   fillColor=COLOR_SIGNATURE_INK)
        # Center the string manually (rough approximation)
        s.textAnchor = 'middle'
        
        # Add pen-stroke flourish (Bézier-like curve using PolyLine for simpler control or actual Bezier)
        # We'll use a series of points to create a "sweep"
        flourish_points = [
            0.3*inch, 0.15*inch,
            0.8*inch, 0.1*inch,
            1.2*inch, 0.12*inch,
            1.7*inch, 0.2*inch
        ]
        p = PolyLine(flourish_points, strokeColor=COLOR_SIGNATURE_INK, strokeWidth=1.5, strokeLineCap=1)
        
        # Add a tail flourish
        p2 = PolyLine([1.5*inch, 0.18*inch, 1.8*inch, 0.25*inch, 1.6*inch, 0.1*inch], 
                     strokeColor=COLOR_SIGNATURE_INK, strokeWidth=1, strokeLineCap=1)
        
        g = Group(s, p, p2)
        g.transform = [1, 0, 0, 1, 0, 0] # Identity
        # Apply rotation
        import math
        rad = rot * math.pi / 180
        g.transform = [math.cos(rad), math.sin(rad), -math.sin(rad), math.cos(rad), 0, 0]
        
        d.add(g)
        return d

    def _create_footer(self, lab_tech_name, ordered_by_name, result_id):
        """Creates an elegant 3-column signature footer with handwritten flourishes."""
        # Generate QR Code
        qr_data = f"https://pawspalconnect.com/verify/lab-results/{result_id}"
        qr_widget = qr.QrCodeWidget(qr_data)
        bounds = qr_widget.getBounds()
        qr_width = bounds[2] - bounds[0]
        qr_height = bounds[3] - bounds[1]
        
        target_size = 0.8 * inch
        qr_drawing = Drawing(target_size, target_size, transform=[target_size/qr_width, 0, 0, target_size/qr_height, 0, 0])
        qr_drawing.add(qr_widget)
        
        lines = [
            [Spacer(1, 0.4*inch), Spacer(1, 0.4*inch), Spacer(1, 0.4*inch)],
            
            # Row 1: Handwritten Drawings (ABOVE THE LINE)
            [self._create_signature_drawing(ordered_by_name or "Dr. Vet"),
             self._create_signature_drawing(lab_tech_name), 
             self._create_signature_drawing(CEO_NAME)],
            
            # Row 2: Signature Lines
            [HRFlowable(width="85%", thickness=1, color=COLOR_SECONDARY, spaceBefore=0),
             HRFlowable(width="85%", thickness=1, color=COLOR_SECONDARY, spaceBefore=0),
             HRFlowable(width="85%", thickness=1, color=COLOR_SECONDARY, spaceBefore=0)],
             
            # Row 3: Roles
            [Paragraph("Ordering Physician", self.styles['SignatureRole']), 
             Paragraph("Chief Lab Technician", self.styles['SignatureRole']), 
             Paragraph("CEO & Founder", self.styles['SignatureRole'])],

            # Row 4: Verification Section
            [Spacer(1, 0.2*inch), 
             qr_drawing,
             Paragraph("<font color='white'>●</font> DIGITALLY VERIFIED", self.styles['VerifiedStamp'])]
        ]
        
        sig_table = Table(lines, colWidths=[2.5*inch, 2.5*inch, 2.5*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            
            # Spacing adjustments
            ('TOPPADDING', (0,1), (-1,1), 30), # Space above drawings
            ('BOTTOMPADDING', (0,1), (-1,1), -10), # Pull drawings closer to line
            ('TOPPADDING', (0,2), (-1,2), 0),
            ('TOPPADDING', (0,3), (-1,3), 4),
            ('BOTTOMPADDING', (0,3), (-1,3), 12),
            
            # Badge Background
            ('BACKGROUND', (2, 4), (2, 4), COLOR_FLAG_NORMAL),
            ('VALIGN', (2, 4), (2, 4), 'MIDDLE'),
            ('TOPPADDING', (2, 4), (2, 4), 6),
            ('BOTTOMPADDING', (2, 4), (2, 4), 6),
        ]))
        return sig_table

    def generate_pdf_bytes(self, pet_name, owner_name, panel_name, items, lab_tech_name, result_id, ordered_by_name=None, summary=None, pet_details=None) -> bytes:
        """
        Generates the PDF in memory and returns the raw bytes.
        """
        buffer = BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=letter,
            rightMargin=0.5*inch, leftMargin=0.5*inch,
            topMargin=0.0*inch, bottomMargin=0.5*inch # Reduced top margin for cleaner header flow 
        )

        elements = []
        
        # 1. Header
        self._create_header(elements)
        
        # 2. Patient Info
        elements.append(self._create_patient_info(
            pet_name, owner_name, 
            datetime.now().strftime("%B %d, %Y - %I:%M %p"), 
            panel_name,
            pet_details=pet_details
        ))
        elements.append(Spacer(1, 0.2*inch))
        
        # 3. Clinical Summary (If provided)
        if summary:
            elements.append(Paragraph("Clinical Summary", self.styles['SectionHeader']))
            elements.append(Paragraph(summary, self.styles['SummaryText']))
            elements.append(Spacer(1, 0.2*inch))
            
        # 4. Results Table
        elements.append(Paragraph("Analysis Results", self.styles['SectionHeader']))
        elements.append(self._create_results_table(items))
        
        # 5. Footer / Signatures
        elements.append(Spacer(1, 0.4*inch))
        elements.append(self._create_footer(lab_tech_name, ordered_by_name, result_id))

        # Build PDF
        doc.build(elements)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes

"""
excel_export.py - Export applications to Excel
"""

import os
import logging
from datetime import datetime

logger = logging.getLogger("excel_export")

EXCEL_PATH = "data/Applications.xlsx"


def export_applications(applications: list):
    """Export applications list to Applications.xlsx"""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Applications"

        headers = [
            "DateFound", "PostedDate", "Company", "JobTitle", "Location",
            "Source", "JobURL", "RecruiterEmail", "MatchScore", "Status",
            "DateApplied", "Notes"
        ]

        # Header styling
        header_fill = PatternFill(start_color="1a1a2e", end_color="1a1a2e", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, name="Calibri", size=11)
        thin_border = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC"),
        )

        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")

        # Data rows
        for row_idx, app in enumerate(applications, 2):
            fill_color = "F8F9FA" if row_idx % 2 == 0 else "FFFFFF"
            row_fill = PatternFill(start_color=fill_color, end_color=fill_color, fill_type="solid")
            row_data = [
                app.get("date_found", ""),
                app.get("posted_date", ""),
                app.get("company", ""),
                app.get("job_title", ""),
                app.get("location", ""),
                app.get("source", ""),
                app.get("job_url", ""),
                app.get("recruiter_email", ""),
                app.get("match_score", 0),
                app.get("status", ""),
                app.get("date_applied", ""),
                app.get("notes", ""),
            ]
            for col, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col, value=value)
                cell.fill = row_fill
                cell.border = thin_border
                cell.alignment = Alignment(vertical="center")

        # Column widths
        widths = [12, 12, 25, 35, 20, 12, 45, 30, 12, 15, 12, 30]
        for col, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width

        ws.row_dimensions[1].height = 22
        ws.freeze_panes = "A2"

        os.makedirs("data", exist_ok=True)
        wb.save(EXCEL_PATH)
        logger.info(f"[EXCEL] Exported {len(applications)} applications to {EXCEL_PATH}")
        return True

    except ImportError:
        logger.warning("[EXCEL] openpyxl not installed, skipping Excel export")
        return False
    except Exception as e:
        logger.error(f"[EXCEL] Export failed: {e}", exc_info=True)
        return False

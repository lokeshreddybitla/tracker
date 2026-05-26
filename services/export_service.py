"""
export_service.py — export expenses/income to CSV or Excel.
"""
import io
import csv
from datetime import datetime


def export_to_csv(rows: list, columns: list = None) -> bytes:
    """Convert list-of-dicts to CSV bytes."""
    if not rows:
        return b""
    buf = io.StringIO()
    cols = columns or list(rows[0].keys())
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8')


def export_to_excel(expenses: list, income: list = None) -> bytes:
    """Create an Excel workbook with Expenses (and optionally Income) sheet."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()

        def write_sheet(ws, data: list, header_color: str = "4472C4"):
            if not data:
                ws.append(["No data"])
                return
            headers = list(data[0].keys())
            ws.append(headers)
            # Style header row
            fill = PatternFill(fill_type="solid", fgColor=header_color)
            for col_idx, _ in enumerate(headers, 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = fill
                cell.alignment = Alignment(horizontal="center")
            # Data rows
            for row in data:
                ws.append([row.get(h, '') for h in headers])
            # Auto-width
            for col_idx, col in enumerate(headers, 1):
                max_len = len(str(col))
                for row in data:
                    val = str(row.get(col, ''))
                    max_len = max(max_len, len(val))
                ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 40)

        # Expenses sheet
        ws_exp = wb.active
        ws_exp.title = "Expenses"
        write_sheet(ws_exp, expenses, "C0392B")

        # Income sheet
        if income:
            ws_inc = wb.create_sheet("Income")
            write_sheet(ws_inc, income, "27AE60")

        # Summary sheet
        ws_sum = wb.create_sheet("Summary")
        ws_sum.append(["Generated", datetime.now().strftime("%Y-%m-%d %H:%M")])
        ws_sum.append(["Total Expenses", sum(e.get('amount', 0) for e in expenses)])
        if income:
            ws_sum.append(["Total Income", sum(i.get('amount', 0) for i in income)])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()
    except Exception as e:
        raise RuntimeError(f"Excel export failed: {e}")

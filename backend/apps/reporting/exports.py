from decimal import Decimal, InvalidOperation
from io import BytesIO
from re import sub
from textwrap import wrap
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from django.http import HttpResponse


MONEY_COLUMNS = {
    "amount", "approved_budget", "approved_expenses", "recorded_contractor_payments",
    "total_expenditure", "pending_payment_requests", "remaining_budget",
}


def _tables(payload):
    rows = payload.get("rows", [])
    if isinstance(rows, list):
        return [("Report Data", rows)]
    tables = []
    for name, values in rows.items():
        if isinstance(values, list):
            tables.append((name.replace("_", " ").title(), values))
        elif isinstance(values, dict):
            scalar_values = {key: value for key, value in values.items() if not isinstance(value, (dict, list))}
            if name.endswith("_counts"):
                tables.append((name.replace("_", " ").title(), [
                    {"status": key, "count": count} for key, count in values.items()
                ]))
            elif scalar_values:
                tables.append((name.replace("_", " ").title(), [scalar_values]))
            for child_name, child_values in values.items():
                if isinstance(child_values, list):
                    tables.append((f"{name} {child_name}".replace("_", " ").title(), child_values))
                elif isinstance(child_values, dict):
                    tables.append((f"{name} {child_name}".replace("_", " ").title(), [
                        {"status": key, "count": count} for key, count in child_values.items()
                    ]))
        elif values is not None:
            tables.append((name.replace("_", " ").title(), [{"value": values}]))
    return tables or [("Report Data", [])]


def _columns(rows):
    columns = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    return columns or ["No records"]


def _cell_value(column, value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    if column in MONEY_COLUMNS and isinstance(value, str):
        try:
            return str(Decimal(value))
        except InvalidOperation:
            pass
    return str(value)


def _column_name(index):
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _clean_xml_text(value):
    return "".join(char for char in str(value) if ord(char) in (9, 10, 13) or ord(char) >= 32)


def _sheet_xml(rows):
    columns = _columns(rows)
    xml_rows = []
    matrix = [columns] + [[row.get(column) for column in columns] for row in rows]
    if not rows:
        matrix.append(["No records"])
    for row_number, values in enumerate(matrix, 1):
        cells = []
        for column_number, value in enumerate(values, 1):
            if value is None:
                continue
            reference = f"{_column_name(column_number)}{row_number}"
            column_key = columns[column_number - 1] if row_number > 1 else ""
            text = _cell_value(column_key, value)
            try:
                numeric = isinstance(value, (int, float, Decimal)) or (
                    column_key in MONEY_COLUMNS and isinstance(value, str) and text == str(Decimal(value))
                )
            except InvalidOperation:
                numeric = isinstance(value, (int, float, Decimal))
            if numeric:
                cells.append(f'<c r="{reference}"><v>{escape(text)}</v></c>')
            else:
                safe_text = escape(_clean_xml_text(text))
                cells.append(f'<c r="{reference}" t="inlineStr"><is><t xml:space="preserve">{safe_text}</t></is></c>')
        xml_rows.append(f'<row r="{row_number}">{"".join(cells)}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>').encode("utf-8")


def build_xlsx(payload):
    tables = _tables(payload)
    if payload.get("data_notice"):
        tables.insert(0, ("Data Notice", [{
            "classification": "SYNTHETIC DEMO DATA",
            "notice": payload["data_notice"],
        }]))
    filters = payload.get("filters", {})
    metadata = [
        {"field": "report_type", "value": payload.get("report_type", "")},
        {"field": "as_of", "value": payload.get("as_of", "")},
    ]
    metadata.extend({"field": key, "value": value} for key, value in filters.items() if value not in (None, ""))
    tables.append(("Filters", metadata))
    sheet_entries = []
    workbook_sheets = []
    relationships = []
    content_overrides = []
    for index, (name, rows) in enumerate(tables, 1):
        safe_name = name[:31]
        sheet_entries.append((f"xl/worksheets/sheet{index}.xml", _sheet_xml(rows)))
        workbook_sheets.append(f'<sheet name="{escape(safe_name)}" sheetId="{index}" r:id="rId{index}"/>')
        relationships.append(f'<Relationship Id="rId{index}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{index}.xml"/>')
        content_overrides.append(f'<Override PartName="/xl/worksheets/sheet{index}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')

    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            + "".join(content_overrides) + "</Types>"
        ))
        archive.writestr("_rels/.rels", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'
        ))
        archive.writestr("xl/workbook.xml", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(workbook_sheets)}</sheets></workbook>'
        ))
        archive.writestr("xl/_rels/workbook.xml.rels", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(relationships) + '</Relationships>'
        ))
        for path, data in sheet_entries:
            archive.writestr(path, data)
    return output.getvalue()


def _pdf_text(value):
    text = _clean_xml_text(value).encode("cp1252", errors="replace").decode("cp1252")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _pdf_lines(payload):
    lines = [
        f"{payload.get('report_type', '').replace('-', ' ').title()} Report",
        f"As of: {payload.get('as_of', '')}",
    ]
    if payload.get("data_notice"):
        lines.insert(1, "SYNTHETIC DEMO DATA — NOT VERIFIED OPERATIONAL RECORDS")
        lines.insert(2, payload["data_notice"])
    selected = [f"{key}: {value}" for key, value in payload.get("filters", {}).items() if value not in (None, "")]
    lines.extend(wrap("Filters: " + ("; ".join(selected) if selected else "None"), 110))
    for name, rows in _tables(payload):
        lines.extend(["", name])
        if not rows:
            lines.append("No records")
            continue
        for row in rows:
            content = " | ".join(f"{key.replace('_', ' ')}: {_cell_value(key, value)}" for key, value in row.items())
            lines.extend(wrap(content, 112) or [""])
    return lines


def build_pdf(payload):
    lines = _pdf_lines(payload)
    pages = [lines[index:index + 36] for index in range(0, len(lines), 36)] or [[]]
    objects = [b"", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    page_ids = []
    for page_lines in pages:
        page_id = len(objects) + 1
        content_id = page_id + 1
        page_ids.append(page_id)
        commands = ["BT", "/F1 9 Tf", "40 555 Td", "12 TL"]
        for line in page_lines:
            commands.append(f"({_pdf_text(line)}) Tj")
            commands.append("T*")
        commands.append("ET")
        stream = "\n".join(commands).encode("cp1252", errors="replace")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 842 595] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>".encode("ascii")
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream")
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Count {len(page_ids)} /Kids [{ ' '.join(f'{page_id} 0 R' for page_id in page_ids) }] >>".encode("ascii")

    output = BytesIO()
    output.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(output.tell())
        output.write(f"{index} 0 obj\n".encode("ascii"))
        output.write(obj)
        output.write(b"\nendobj\n")
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode("ascii")
    )
    return output.getvalue()


def export_response(payload, file_format):
    report_type = sub(r"[^a-z0-9_-]+", "-", payload.get("report_type", "report").lower()).strip("-")
    date_stamp = payload.get("as_of", "export")
    if payload.get("contains_synthetic_demo_data"):
        report_type = f"synthetic_demo_{report_type}"
    if file_format == "xlsx":
        content = build_xlsx(payload)
        content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        extension = "xlsx"
    else:
        content = build_pdf(payload)
        content_type = "application/pdf"
        extension = "pdf"
    response = HttpResponse(content, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{report_type}_{date_stamp}.{extension}"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response

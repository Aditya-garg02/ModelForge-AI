"""Small vector/text PDF writer. Reports never parse or embed uploaded images."""

import textwrap
from .report_charts import coordinates


def literal(value):
    value = str(value).encode("latin-1", "backslashreplace").decode("latin-1")
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def report_pdf(title, sections, importance=(), plots=()):
    pages = []
    commands = []
    y = 790

    def page():
        nonlocal commands, y
        if commands:
            pages.append("\n".join(commands))
        commands = ["0.18 0.14 0.27 rg", "BT /F1 10 Tf 48 815 Td (ModelForge AI) Tj ET"]
        y = 790

    def line(value, size=10):
        nonlocal y
        if y < 65:
            page()
        commands.append(f"BT /F1 {size} Tf 48 {y} Td ({literal(value)}) Tj ET")
        y -= size + 6

    page()
    for value in textwrap.wrap(title, 64) or [""]:
        line(value, 16)
    for heading, body in sections:
        line("", 6)
        line(heading, 12)
        for paragraph in str(body).splitlines() or [""]:
            for value in textwrap.wrap(paragraph, 88, replace_whitespace=True) or [""]:
                line(value)
    if importance:
        line("", 6)
        line("Permutation importance", 12)
        scale = 120 / (max(abs(row["importance"]) for row in importance) or 1)
        for row in importance[:12]:
            if y < 90:
                page()
            line(f"{row['feature'][:32]}: {row['importance']:.5g}")
            width = abs(row["importance"] * scale)
            x = 320 + min(0, row["importance"] * scale)
            commands.append(f"0.47 0.33 0.78 rg {x:.3f} {y + 3} {width:.3f} 8 re f 0.18 0.14 0.27 rg")
            y -= 4
    for plot in plots:
        if y < 270:
            page()
        for heading in textwrap.wrap(plot["title"], 76):
            line(heading, 11)
        bottom = y - 160
        points, bounds = coordinates(plot, left=70, bottom=bottom, width=430, height=140)
        commands.append(f"0.5 G 70 {bottom} m 70 {bottom+140} l S 70 {bottom} m 500 {bottom} l S")
        commands.append("0.47 0.33 0.78 RG 0.47 0.33 0.78 rg")
        if plot["scatter"]:
            commands.extend(f"{x:.3f} {point_y:.3f} 2 2 re f" for x, point_y in points)
        else:
            commands.append(" ".join(f"{x:.3f} {point_y:.3f} {'m' if index == 0 else 'l'}"
                                     for index, (x, point_y) in enumerate(points)) + " S")
        low_x, high_x, low_y, high_y = bounds
        for label, x, point_y in [(low_x,70,bottom-15), (high_x,460,bottom-15),
                                  (low_y,35,bottom), (high_y,35,bottom+140)]:
            commands.append(f"BT /F1 8 Tf {x} {point_y} Td ({label:.3g}) Tj ET")
        commands.append("0.18 0.14 0.27 rg")
        y = bottom - 35
    pages.append("\n".join(commands))

    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    page_ids = []
    for index, content in enumerate(pages, 1):
        content += f"\nBT /F1 9 Tf 48 35 Td (ModelForge AI - Page {index} of {len(pages)}) Tj ET"
        stream = content.encode("latin-1")
        page_id, stream_id = len(objects) + 1, len(objects) + 2
        page_ids.append(page_id)
        objects.extend([
            (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
             f"/Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>").encode(),
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
        ])
    children = " ".join(f"{number} 0 R" for number in page_ids)
    objects[1] = f"<< /Type /Pages /Count {len(pages)} /Kids [{children}] >>".encode()
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, body in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend((f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode())
    return bytes(output)

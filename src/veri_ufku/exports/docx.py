"""Dependency-free DOCX writer for the report export.

A DOCX file is a ZIP container of OOXML parts. The writer emits the minimal,
valid part set needed for a text report: no macros, no external references and
no network access. Only report text produced by the report builder is written.
"""

import io
import struct
import zipfile

NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
DRAW = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="png" ContentType="image/png"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOCUMENT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="40"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Meta"><w:name w:val="Meta"/><w:rPr><w:color w:val="5B6675"/><w:sz w:val="18"/></w:rPr></w:style>
</w:styles>"""


def escape(value):
    """XML text escape; control characters are dropped, not silently kept."""
    out = []
    for char in str(value):
        if char in ("&", "<", ">"):
            out.append({"&": "&amp;", "<": "&lt;", ">": "&gt;"}[char])
        elif char == '"':
            out.append("&quot;")
        elif char == "\t" or ord(char) >= 32:
            out.append(char)
    return "".join(out)


def _paragraph(text, style=None, bold=False):
    properties = ""
    if style:
        properties += '<w:pPr><w:pStyle w:val="' + style + '"/></w:pPr>'
    run = "<w:r>"
    if bold:
        run += "<w:rPr><w:b/></w:rPr>"
    run += '<w:t xml:space="preserve">' + escape(text) + "</w:t></w:r>"
    return "<w:p>" + properties + run + "</w:p>"


def _table(headers, rows):
    """Kenarlıklı, sayfa genişliğinde bir Word tablosu."""

    def row(cells, bold):
        return (
            "<w:tr>"
            + "".join("<w:tc>" + _paragraph(c, bold=bold) + "</w:tc>" for c in cells)
            + "</w:tr>"
        )

    edges = "".join(
        f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="C9D2DC"/>'
        for side in ("top", "left", "bottom", "right", "insideH", "insideV")
    )
    grid = "".join('<w:gridCol w:w="1800"/>' for _ in headers)
    return (
        '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>'
        + edges
        + "</w:tblBorders></w:tblPr><w:tblGrid>"
        + grid
        + "</w:tblGrid>"
        + row(headers, True)
        + "".join(row(cells, False) for cells in rows)
        + "</w:tbl>"
        + _paragraph("")
    )


def _picture(ident, number, alt, raw):
    """PNG'yi metin genişliğine sığdırarak satır içine koyar."""
    width, height = struct.unpack(">II", raw[16:24])
    # Word ölçüsü EMU'dur; 15 cm = 5400000 EMU.
    cx = min(5400000, width * 9525)
    cy = round(cx * height / max(1, width))
    size = f'cx="{cx}" cy="{cy}"'
    name = escape(alt)
    return (
        f'<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent {size}/><wp:docPr id="{number}" name="Grafik {number}" '
        f'descr="{name}"/><a:graphic><a:graphicData uri="{PIC}"><pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{number}" name="Grafik {number}"/>'
        f'<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{ident}"/>'
        "<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm>"
        f'<a:off x="0" y="0"/><a:ext {size}/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
    )


def _body(value, images):
    """Belge gövdesi ve gövdenin kullandığı görseller."""
    from veri_ufku.exports.report_view import intro, sections

    out = [_paragraph(value["spec"]["title"], style="Title")]
    out.extend(_paragraph(line) for line in intro(value))
    used = []
    for section in sections(value):
        out.append(_paragraph(section["title"], style="Heading1"))
        for part in section["parts"]:
            kind = part[0]
            if kind == "heading":
                out.append(_paragraph(part[1], style="Heading2"))
            elif kind == "list":
                out.extend(_paragraph("• " + item) for item in part[1])
            elif kind == "table":
                out.append(_table(part[1], part[2]))
            elif kind == "link":
                out.append(_paragraph(part[1] + " — " + part[2]))
            elif kind != "image":
                out.append(
                    _paragraph(part[1], style="Meta" if kind == "meta" else None)
                )
            elif images.get(part[1], b"").startswith(b"\x89PNG"):
                used.append(images[part[1]])
                number = len(used)
                out.append(
                    _picture(f"rIdImage{number}", number, part[2], images[part[1]])
                )
    return "".join(out), used


def document(value, images=None):
    """Return the DOCX bytes for a scientific report value."""
    body, used = _body(value, images or {})
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{NS}" xmlns:r="{REL}" xmlns:wp="{WP}" '
        f'xmlns:a="{DRAW}" xmlns:pic="{PIC}"><w:body>' + body + "<w:sectPr/>"
        "</w:body></w:document>"
    )
    relations = "".join(
        f'<Relationship Id="rIdImage{n}" Type="{REL}/image" Target="media/image{n}.png"/>'
        for n in range(1, len(used) + 1)
    )
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr(
            "word/_rels/document.xml.rels",
            DOCUMENT_RELS.replace("</Relationships>", relations + "</Relationships>"),
        )
        archive.writestr("word/styles.xml", STYLES)
        for n, raw in enumerate(used, 1):
            archive.writestr(f"word/media/image{n}.png", raw)
        archive.writestr("word/document.xml", document_xml)
    raw = out.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None:
            raise ValueError("DOCX paket doğrulaması başarısız.")
        if "word/document.xml" not in archive.namelist():
            raise ValueError("DOCX belge parçası eksik.")
    return raw

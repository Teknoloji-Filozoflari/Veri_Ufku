"""Single-file offline interactive HTML report.

The document is produced from the recorded report value only: no network
request, no external asset, no script library. Images travel as base64 data
URIs so the file opens from a local disk without a server. Sections are
collapsible, tables are sortable and filterable with plain inline
JavaScript that the document's own content-security policy allows.
"""

import base64
import html
import json

STYLE = """
:root{color-scheme:light dark}
body{font-family:DejaVu Sans,sans-serif;font-size:10.5pt;line-height:1.5;
margin:0;padding:0 0 3rem;background:#f6f7f9;color:#14181f}
header{background:#12233a;color:#f4f7fb;padding:1.4rem 1.6rem}
header h1{margin:0 0 .3rem;font-size:1.4rem}
header p{margin:.15rem 0;color:#c3d2e4}
nav{position:sticky;top:0;background:#ffffff;border-bottom:1px solid #d7dde5;
padding:.5rem 1.6rem;display:flex;flex-wrap:wrap;gap:.4rem;z-index:2}
nav a{font-size:.85rem;text-decoration:none;color:#1b4f8a;background:#eef3fa;
border:1px solid #ccd8e6;border-radius:.4rem;padding:.2rem .5rem}
main{padding:1.2rem 1.6rem;max-width:1100px;margin:0 auto}
section,details{background:#ffffff;border:1px solid #dde3ea;border-radius:.5rem;
margin:0 0 .9rem;padding:.8rem 1rem}
details>summary{cursor:pointer;font-weight:bold;font-size:1.05rem}
h2{margin:.2rem 0 .6rem;font-size:1.1rem}
h3{margin:.6rem 0 .3rem;font-size:.95rem;color:#33465e}
pre{white-space:pre-wrap;word-wrap:break-word;background:#f2f4f7;border:1px solid
#e2e7ee;border-radius:.35rem;padding:.55rem;font-size:8.6pt;overflow-x:auto}
table{border-collapse:collapse;width:100%;margin:.5rem 0;font-size:9pt}
th,td{border:1px solid #d7dde5;padding:.28rem .45rem;text-align:left}
th{background:#eef2f7}
th button{background:none;border:0;font:inherit;font-weight:bold;cursor:pointer;
padding:0;color:#1b4f8a}
.tools{margin:.4rem 0}
.tools input{font:inherit;padding:.25rem .45rem;border:1px solid #c3ccd8;
border-radius:.3rem;width:14rem}
.check{border-left:4px solid #d08a1e;background:#fdf6e8;padding:.5rem .7rem;
margin:0 0 .5rem;border-radius:.25rem}
.check h3{margin:0 0 .25rem;color:#8a5a08}
.check ul{margin:.2rem 0;padding-left:1.1rem}
.check li{font-size:9.4pt}
.empty{color:#5b6675;font-style:italic}
img{max-width:100%;height:auto}
.meta{color:#5b6675;font-size:9pt}
@media print{nav{display:none}details{break-inside:avoid}}
"""

SCRIPT = """
(function(){
  function bindFilter(box){
    var table = box.closest('.table-wrap').querySelector('table');
    if(!table){return;}
    var rows = table.tBodies[0] ? table.tBodies[0].rows : [];
    box.addEventListener('input', function(){
      var q = box.value.toLocaleLowerCase('tr');
      for (var i = 0; i < rows.length; i++){
        var hit = rows[i].textContent.toLocaleLowerCase('tr').indexOf(q) >= 0;
        rows[i].style.display = hit ? '' : 'none';
      }
    });
  }
  function bindSort(table){
    var head = table.tHead;
    if(!head){return;}
    var buttons = head.querySelectorAll('button[data-col]');
    for (var b = 0; b < buttons.length; b++){
      buttons[b].addEventListener('click', function(){
        var index = parseInt(this.getAttribute('data-col'), 10);
        var body = table.tBodies[0];
        if(!body){return;}
        var rows = Array.prototype.slice.call(body.rows);
        var down = this.getAttribute('data-dir') !== 'asc';
        rows.sort(function(a, b){
          var x = (a.cells[index] ? a.cells[index].textContent : '').trim();
          var y = (b.cells[index] ? b.cells[index].textContent : '').trim();
          var nx = parseFloat(x.replace(',', '.'));
          var ny = parseFloat(y.replace(',', '.'));
          var out;
          if (!isNaN(nx) && !isNaN(ny)) { out = nx - ny; }
          else { out = x.localeCompare(y, 'tr'); }
          return down ? out : -out;
        });
        for (var r = 0; r < rows.length; r++){ body.appendChild(rows[r]); }
        for (var o = 0; o < buttons.length; o++){
          buttons[o].removeAttribute('data-dir');
        }
        this.setAttribute('data-dir', down ? 'asc' : 'desc');
      });
    }
  }
  var boxes = document.querySelectorAll('.filter');
  for (var i = 0; i < boxes.length; i++){ bindFilter(boxes[i]); }
  var tables = document.querySelectorAll('table.sortable');
  for (var t = 0; t < tables.length; t++){ bindSort(tables[t]); }
  var links = document.querySelectorAll('nav a');
  var sections = document.querySelectorAll('main section, main details');
  for (var l = 0; l < links.length; l++){
    links[l].addEventListener('click', function(){
      for (var s = 0; s < sections.length; s++){
        sections[s].style.outline = '';
      }
      var target = document.querySelector(this.getAttribute('href'));
      if (target){ target.style.outline = '2px solid #1b4f8a'; }
    });
  }
})();
"""

CSP = (
    "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'"
)


def escape(value):
    return html.escape("" if value is None else str(value), quote=True)


def data_uri(name, files):
    raw = files.get(name)
    if not raw:
        return ""
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def preflight_html(preflight):
    if not preflight:
        return ""
    parts = ["<section id='preflight'><h2>Rapor öncesi kontrol</h2>"]
    for check in preflight.get("checks") or []:
        parts.append("<div class='check'><h3>" + escape(check["title"]))
        parts.append(" · " + escape(check["count"]) + "</h3>")
        items = check.get("items") or []
        if not items:
            parts.append("<p class='empty'>" + escape(check["empty"]) + "</p>")
        else:
            parts.append("<ul>")
            parts.extend("<li>" + escape(item) + "</li>" for item in items)
            parts.append("</ul>")
        parts.append("</div>")
    refresh = preflight.get("refresh")
    if refresh:
        from veri_ufku.exports.report_preflight import refresh_line

        parts.append("<p class='meta'>" + escape(refresh_line(refresh)) + "</p>")
    parts.append("</section>")
    return "".join(parts)


def table_html(block):
    rows = block.get("data") or []
    if not rows:
        return "<p class='empty'>Bu blokta tablo satırı yok.</p>"
    names = list(rows[0])
    head = "".join(
        "<th><button type='button' data-col='"
        + str(index)
        + "'>"
        + escape(name)
        + "</button></th>"
        for index, name in enumerate(names)
    )
    body = []
    for row in rows:
        cells = "".join(
            "<td>"
            + escape("null" if row.get(name) is None else row.get(name))
            + "</td>"
            for name in names
        )
        body.append("<tr>" + cells + "</tr>")
    return (
        "<div class='table-wrap'><div class='tools'>"
        "<input class='filter' type='search' placeholder='Tabloda ara' "
        "aria-label='Tabloda ara'></div>"
        "<table class='sortable'><thead><tr>"
        + head
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def block_html(block, files):
    parts = ["<details id='b" + escape(block.get("index", 0)) + "' open><summary>"]
    parts.append(escape(block["title"]))
    parts.append("</summary>")
    if block["kind"] == "table":
        parts.append(table_html(block))
        parts.append("<p class='meta'>" + escape(block.get("caption", "")) + "</p>")
    for key, item in block.items():
        if key in (
            "title",
            "kind",
            "image",
            "attachments",
            "references",
            "findings",
            "data",
            "caption",
            "index",
        ):
            continue
        if isinstance(item, str):
            text = item
        else:
            text = json.dumps(item, ensure_ascii=False, indent=2, default=str)
        parts.append("<h3>" + escape(key) + "</h3>")
        parts.append("<pre>" + escape(text) + "</pre>")
    if block.get("image"):
        uri = data_uri(block["image"], files)
        if uri:
            parts.append("<img src='" + uri + "' alt='" + escape(block["title"]) + "'>")
    for name in block.get("attachments") or []:
        parts.append("<p class='meta'>Ek: " + escape(name) + "</p>")
    for ref in block.get("references") or []:
        parts.append("<p>" + escape(ref["title"]) + " — " + escape(ref["url"]) + "</p>")
    parts.append("</details>")
    return "".join(parts)


def document(value, files):
    """Return the interactive single-file HTML document of a report value."""
    spec = value["spec"]
    blocks = []
    for index, block in enumerate(value["blocks"]):
        entry = dict(block)
        entry["index"] = index
        blocks.append(entry)
    nav = "".join(
        "<a href='#b" + str(index) + "'>" + escape(block["title"]) + "</a>"
        for index, block in enumerate(blocks)
    )
    body = "".join(block_html(block, files) for block in blocks)
    head = (
        "<header><h1>"
        + escape(spec["title"])
        + "</h1><p>Protokol: "
        + escape(spec["protocol"])
        + "</p><p>"
        + escape(spec["protocol_note"])
        + "</p></header>"
    )
    nav_bar = "<nav>" + nav + "</nav>"
    limitations = "".join(
        "<li>" + escape(item) + "</li>" for item in value.get("limitations") or []
    )
    tail = (
        "<section id='limitations'><h2>Sınırlamalar</h2><ul>"
        + limitations
        + "</ul></section>"
    )
    return (
        "<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
        "<meta http-equiv='Content-Security-Policy' content=\""
        + CSP
        + '"><title>'
        + escape(spec["title"])
        + "</title><style>"
        + STYLE
        + "</style></head><body>"
        + head
        + nav_bar
        + "<main>"
        + preflight_html(value.get("preflight"))
        + body
        + tail
        + "</main><script>"
        + SCRIPT
        + "</script></body></html>"
    )

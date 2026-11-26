"""Single-file offline HTML slide deck of a recorded report.

Every slide carries a title, the recorded content of one report block and, when
the block has one, the embedded figure. Navigation is previous/next with a
slide counter and keyboard arrows. No network request and no external asset:
the file opens from a local disk on its own.
"""

import base64
import html
import json

STYLE = """
:root{color-scheme:dark}
body{margin:0;background:#0d1420;color:#eef3fa;font-family:DejaVu Sans,sans-serif}
.deck{position:relative;min-height:100vh;display:flex;flex-direction:column}
.slide{display:none;flex:1;padding:3.2rem 4rem 5.5rem;max-width:1200px;margin:0 auto}
.slide.active{display:block}
.slide h1{font-size:2.1rem;margin:0 0 .6rem}
.slide h2{font-size:1.6rem;margin:0 0 .8rem}
.slide p{font-size:1.05rem;color:#c8d6e8;white-space:pre-wrap}
.slide pre{white-space:pre-wrap;word-wrap:break-word;background:#141f30;
border:1px solid #25354c;border-radius:.4rem;padding:.8rem;font-size:.82rem;
max-height:44vh;overflow:auto}
.slide img{max-width:100%;max-height:52vh;background:#fff;border-radius:.4rem;padding:6px}
.controls{position:fixed;left:0;right:0;bottom:0;display:flex;gap:.6rem;
align-items:center;justify-content:center;padding:.8rem;background:#0d1420;
border-top:1px solid #25354c}
.controls button{font:inherit;background:#1c2b42;color:#eef3fa;border:1px solid #33455f;
border-radius:.4rem;padding:.35rem .9rem;cursor:pointer}
.controls button:disabled{opacity:.4;cursor:default}
.counter{color:#9fb3cc;font-size:.9rem;min-width:7rem;text-align:center}
.index{display:flex;flex-wrap:wrap;gap:.3rem;padding:.5rem 1rem;background:#101a29;
border-bottom:1px solid #25354c}
.index button{font:inherit;font-size:.75rem;background:#1c2b42;color:#c8d6e8;
border:1px solid #33455f;border-radius:.3rem;padding:.15rem .5rem;cursor:pointer}
.index button.active{background:#2b6cb0;color:#fff}
ul{font-size:1rem;color:#c8d6e8}
li{margin:.2rem 0}
"""

SCRIPT = """
(function(){
  var slides = document.querySelectorAll('.slide');
  var index = 0;
  var counter = document.querySelector('.counter');
  var buttons = document.querySelectorAll('.index button');
  var prev = document.querySelector('.prev');
  var next = document.querySelector('.next');
  function show(n){
    if (n < 0) { n = 0; }
    if (n >= slides.length) { n = slides.length - 1; }
    index = n;
    for (var i = 0; i < slides.length; i++){
      slides[i].classList.toggle('active', i === index);
    }
    for (var b = 0; b < buttons.length; b++){
      buttons[b].classList.toggle('active', b === index);
    }
    counter.textContent = (index + 1) + ' / ' + slides.length;
    prev.disabled = index === 0;
    next.disabled = index === slides.length - 1;
  }
  prev.addEventListener('click', function(){ show(index - 1); });
  next.addEventListener('click', function(){ show(index + 1); });
  for (var b = 0; b < buttons.length; b++){
    buttons[b].addEventListener('click', function(){
      show(parseInt(this.getAttribute('data-slide'), 10));
    });
  }
  document.addEventListener('keydown', function(e){
    if (e.key === 'ArrowRight' || e.key === 'PageDown') { show(index + 1); }
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') { show(index - 1); }
  });
  show(0);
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


def block_text(block):
    parts = []
    if block["kind"] == "table":
        rows = block.get("data") or []
        names = list(rows[0]) if rows else []
        parts.append(
            "Tablo: "
            + str(len(rows))
            + " satır · sütunlar: "
            + (", ".join(names) if names else "not_recorded")
        )
        if block.get("caption"):
            parts.append(str(block["caption"]))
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
        parts.append(text)
    return "\n\n".join(part for part in parts if part)


def slides_of(value):
    """Ordered (title, body, image) triples of the deck."""
    spec = value["spec"]
    out = [
        (
            spec["title"],
            "Protokol: "
            + spec["protocol"]
            + "\n\n"
            + spec["protocol_note"]
            + "\n\nBulgular: "
            + str((value.get("preflight") or {}).get("finding_total", 0))
            + " kayıt rapora taşındı.",
            "",
        )
    ]
    preflight = value.get("preflight") or {}
    if preflight:
        body = []
        for check in preflight.get("checks") or []:
            body.append(check["title"] + ": " + str(check["count"]))
            body.extend(check.get("items") or [check["empty"]])
        out.append(("Rapor öncesi kontrol", "\n".join(body), ""))
    for block in value["blocks"]:
        out.append((block["title"], block_text(block), block.get("image") or ""))
    limitations = value.get("limitations") or []
    if limitations:
        out.append(("Sınırlamalar", "\n".join(limitations), ""))
    return out


def document(value, files):
    """Return the single-file HTML slide deck of a report value."""
    spec = value["spec"]
    slides = slides_of(value)
    parts = []
    for index, (title, body, image) in enumerate(slides):
        parts.append("<section class='slide" + (" active" if index == 0 else "") + "'>")
        parts.append("<h1>" + escape(title) + "</h1>")
        if body:
            parts.append("<pre>" + escape(body) + "</pre>")
        if image:
            uri = data_uri(image, files)
            if uri:
                parts.append("<img src='" + uri + "' alt='" + escape(title) + "'>")
        parts.append("</section>")
    index_buttons = "".join(
        "<button type='button' data-slide='"
        + str(index)
        + "'>"
        + escape(str(index + 1))
        + "</button>"
        for index in range(len(slides))
    )
    controls = (
        "<div class='controls'>"
        "<button type='button' class='prev'>Geri</button>"
        "<span class='counter'>1 / " + str(len(slides)) + "</span>"
        "<button type='button' class='next'>İleri</button>"
        "</div>"
    )
    return (
        "<!doctype html><html lang='tr'><head><meta charset='utf-8'>"
        "<meta http-equiv='Content-Security-Policy' content=\""
        + CSP
        + '"><title>'
        + escape(spec["title"])
        + " — sunum</title><style>"
        + STYLE
        + "</style></head><body><div class='deck'>"
        + "".join(parts)
        + "</div><div class='index'>"
        + index_buttons
        + "</div>"
        + controls
        + "<script>"
        + SCRIPT
        + "</script></body></html>"
    )

"""Chart sentences built only from numbers already in the result."""

import math
from decimal import Decimal

CORE_KINDS = frozenset(
    {"histogram", "box", "bar", "line", "scatter", "missing", "correlation"}
)
RELATION_KINDS = frozenset(
    {"scatter", "correlation", "line", "step", "joint", "dot-shape"}
)

PHASE_H_KINDS = frozenset(
    {
        "step",
        "stem-leaf",
        "dot-matrix",
        "marimekko",
        "target",
        "circle-packing",
        "pyramid",
        "radial-column",
        "radial-bar",
        "rose",
        "candlestick",
        "ohlc",
        "kama",
        "gantt",
        "spiral",
        "stream",
        "joint",
        "dot-shape",
        "parallel-sets",
        "venn",
        "arc",
        "chord",
        "map-connection",
        "map-flow",
        "area",
        "range",
        "proportional-area",
        "pictogram",
        "tally",
        "word-cloud",
        "network",
        "tree-diagram",
        "timeline",
        "kagi",
    }
)


def chart_explanation(result):
    """Return four template sentences. Unsupported kinds do not invent a statistic."""
    result = result or {}
    kind = str((result.get("spec") or {}).get("kind") or "")
    used = result.get("used_n")
    points = result.get("points") or []
    if (
        kind not in CORE_KINDS
        and kind not in PHASE_H_KINDS
        or not isinstance(used, int)
        or not points
    ):
        return _empty(
            "Bu grafik türü için hazır açıklama yok."
            if kind
            else "Grafik yok. Açıklama üretilmez."
        )
    details = result.get("details") or {}
    if kind in PHASE_H_KINDS:
        text = _phase_h(kind, result, points, used, details)
    elif kind == "histogram":
        text = _histogram(result, points, used, details)
    elif kind == "box":
        text = _box(points, used)
    elif kind == "bar":
        text = _bar(points, used)
    elif kind == "line":
        text = _line(points, used)
    elif kind == "scatter":
        text = _scatter(result, points, used, details)
    elif kind == "missing":
        text = _missing(points, used)
    else:
        text = _correlation(points, used)
    if text is None:
        return _empty("Bu grafiğin sayıları için hazır açıklama yok.")
    if kind in RELATION_KINDS and "Nedensellik kanıtlamaz" not in text["caution"]:
        text["caution"] += " Nedensellik kanıtlamaz."
    text["ready"] = True
    return text


def _empty(see):
    return {"ready": False, "see": see, "read": "", "caution": "", "next": ""}


def _fmt(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, float) and math.isfinite(value):
        return f"{value:.4g}"
    return None


def _label(value):
    text = str(value or "").replace("\n", " ").strip()
    return text[:80] or "adsız"


def _peak(points, key):
    usable = [point for point in points if _fmt(point.get(key)) is not None]
    if not usable:
        return None
    return max(usable, key=lambda point: point.get(key))


def _summary_pair(result):
    rows = result.get("summary") or []
    lines = []
    for row in rows[:2]:
        numeric = (row or {}).get("numeric") or {}
        mean = _fmt(numeric.get("mean"))
        if mean is None:
            continue
        name = _label(row.get("column_name") or row.get("name"))
        lines.append(f"{name} ortalama {mean}")
    return lines


def _histogram(result, points, used, details):
    peak = _peak(points, "n")
    if peak is None:
        return None
    excluded = details.get("excluded_rows")
    excluded_text = _fmt(excluded) or "0"
    pair = _summary_pair(result)
    read = (
        "Nasıl yorumlamalıyım? " + " · ".join(pair) + "."
        if pair
        else f"Nasıl yorumlamalıyım? Aralık sayısı {len(points)}."
    )
    return {
        "see": (
            f"Ne görüyorum? {used} kayıt, {len(points)} aralık. "
            f"En yoğun aralık n={_fmt(peak.get('n'))}."
        ),
        "read": read,
        "caution": (
            f"Neye dikkat etmeliyim? Dışlanan kayıt {excluded_text}. "
            "Az görülen aralıklar hata olmayabilir."
        ),
        "next": (
            f"Sonraki adım: aynı {used} kayıtta kutu grafiğine bak. Veri değişmez."
        ),
    }


def _box_groups(points, used):
    """Birden çok kutu: her grubun medyanı ve en geniş yayılım; yalnız ilk grup değil."""
    rows = []
    for point in points:
        q1, q3, mid = point.get("q1"), point.get("q3"), point.get("y")
        if all(isinstance(v, (int, float)) for v in (q1, q3, mid)):
            rows.append((_label(point.get("label")), point, q3 - q1))
    if not rows:
        return None
    counts = [p.get("n") for _, p, _ in rows if isinstance(p.get("n"), int)]
    n = sum(counts) if len(counts) == len(rows) else used
    shown = "; ".join(f"{name}: {_fmt(p.get('y'))}" for name, p, _ in rows[:6])
    more = f" ve {len(rows) - 6} grup daha" if len(rows) > 6 else ""
    widest = max(rows, key=lambda row: row[2])
    lows = [
        p.get("whislo") for _, p, _ in rows if isinstance(p.get("whislo"), (int, float))
    ]
    highs = [
        p.get("whishi") for _, p, _ in rows if isinstance(p.get("whishi"), (int, float))
    ]
    return {
        "see": f"Ne görüyorum? {len(rows)} grup, toplam n={n}. Medyanlar: {shown}{more}.",
        "read": (
            f"Nasıl yorumlamalıyım? Çeyrekler arası açıklık en geniş olan grup "
            f"{widest[0]} ({_fmt(widest[2])})."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Kutulardan çıkan çizgiler {_fmt(min(lows)) or 'yok'} ile "
            f"{_fmt(max(highs)) or 'yok'} arasında. Dışarıda kalan noktalar yalnız adaydır; silmeden önce tek tek bak."
            if lows and highs
            else "Neye dikkat etmeliyim? Dışarıda kalan noktalar yalnız adaydır; silmeden önce tek tek bak."
        ),
        "next": f"Sonraki adım: uç değerlere Temizle adımında önizleme ile bakabilirsin. n={n}.",
    }


def _box(points, used):
    if len(points) > 1:
        return _box_groups(points, used)
    point = points[0]
    q1, mid, q3 = _fmt(point.get("q1")), _fmt(point.get("y")), _fmt(point.get("q3"))
    n = _fmt(point.get("n")) or str(used)
    if not (q1 and mid and q3):
        return None
    width = None
    if isinstance(point.get("q1"), (int, float)) and isinstance(
        point.get("q3"), (int, float)
    ):
        width = _fmt(point["q3"] - point["q1"])
    return {
        "see": f"Ne görüyorum? n={n}. Medyan {mid}, çeyrekler {q1} ve {q3}.",
        "read": (
            f"Nasıl yorumlamalıyım? Çeyrekler arası açıklık {width}."
            if width
            else f"Nasıl yorumlamalıyım? Medyan {mid}."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Kutudan çıkan çizgiler {_fmt(point.get('whislo')) or 'yok'} ile "
            f"{_fmt(point.get('whishi')) or 'yok'} arasında. Dışarıda kalan noktalar yalnız adaydır; silmeden önce tek tek bak."
        ),
        "next": f"Sonraki adım: uç değerlere Temizle adımında önizleme ile bakabilirsin. n={n}.",
    }


def _bar(points, used):
    peak = _peak(points, "y") or _peak(points, "n")
    if peak is None:
        return None
    return {
        "see": (
            f"Ne görüyorum? {len(points)} sütun. En yüksek {_label(peak.get('label'))}: "
            f"y={_fmt(peak.get('y')) or _fmt(peak.get('n'))}, n={_fmt(peak.get('n'))}."
        ),
        "read": f"Nasıl yorumlamalıyım? Karşılaştırılan sütun sayısı {len(points)}.",
        "caution": (
            f"Neye dikkat etmeliyim? Yükseklik bu {used} kaydın özetidir, "
            "nedensel etki değildir."
        ),
        "next": f"Sonraki adım: farkın rastlantı olup olmadığını Analiz adımında sına. Kayıt {used}.",
    }


def _line(points, used):
    first, last = points[0], points[-1]
    start, end = _fmt(first.get("y")), _fmt(last.get("y"))
    if start is None or end is None:
        return None
    delta = None
    if isinstance(first.get("y"), (int, float)) and isinstance(
        last.get("y"), (int, float)
    ):
        delta = _fmt(last["y"] - first["y"])
    return {
        "see": (
            f"Ne görüyorum? {len(points)} nokta. İlk {_label(first.get('label'))} y={start}, "
            f"son {_label(last.get('label'))} y={end}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? İlk ve son değer farkı {delta}."
            if delta
            else f"Nasıl yorumlamalıyım? Nokta sayısı {len(points)}."
        ),
        "caution": f"Neye dikkat etmeliyim? Nedensellik kanıtlamaz. Kullanılan kayıt {used}.",
        "next": f"Sonraki adım: bulguyu nota ekleyin. Nokta sayısı {len(points)}.",
    }


def _scatter(result, points, used, details):
    pair = _summary_pair(result)
    omitted = _fmt(details.get("omitted_rows"))
    caution = f"Neye dikkat etmeliyim? Nedensellik kanıtlamaz. Kullanılan kayıt {used}."
    if omitted is not None:
        caution += f" Dışarıda kalan {omitted}."
    return {
        "see": f"Ne görüyorum? {len(points)} nokta, kullanılan kayıt {used}.",
        "read": (
            "Nasıl yorumlamalıyım? " + " · ".join(pair) + "."
            if pair
            else f"Nasıl yorumlamalıyım? Çizilen nokta sayısı {len(points)}."
        ),
        "caution": caution,
        "next": f"Sonraki adım: ilişkiyi Analiz adımında sına. Nokta {len(points)}.",
    }


def _missing(points, used):
    peak = _peak(points, "y")
    if peak is None:
        return None
    nulls = _fmt(peak.get("null_count")) or "0"
    return {
        "see": (
            f"Ne görüyorum? {len(points)} sütun. En yüksek eksik {_label(peak.get('label'))}: "
            f"null={nulls}, oran={_fmt(peak.get('y'))}."
        ),
        "read": f"Nasıl yorumlamalıyım? Oran {used} kayıt içindedir.",
        "caution": (
            f"Neye dikkat etmeliyim? {used} satırda boş metin eksik sayılmaz. "
            "Oran tek başına sütunu silmek için yeterli değildir."
        ),
        "next": f"Sonraki adım: eksikleri Temizle adımında doldur ya da çıkar. Eksik sayısı {nulls}.",
    }


def _correlation(points, used):
    pairs = [
        point
        for point in points
        if _fmt(point.get("coefficient")) is not None
        and point.get("x") != point.get("y")
    ]
    if pairs:
        best = max(pairs, key=lambda point: abs(point["coefficient"]))
        see = (
            f"Ne görüyorum? {_label(best.get('label'))} katsayı="
            f"{_fmt(best.get('coefficient'))}, n={_fmt(best.get('n')) or used}."
        )
    else:
        see = (
            f"Ne görüyorum? {len(points)} hücre. Tanımlı katsayı yok. "
            f"Kullanılan kayıt {used}."
        )
    return {
        "see": see,
        "read": f"Nasıl yorumlamalıyım? Hücre sayısı {len(points)}.",
        "caution": f"Neye dikkat etmeliyim? Nedensellik kanıtlamaz. Kullanılan kayıt {used}.",
        "next": f"Sonraki adım: katsayıyı nota yazın. Hücre {len(points)}.",
    }


def _values(points, key="y"):
    return [
        point[key]
        for point in points
        if isinstance(point.get(key), (int, float))
        and not isinstance(point.get(key), bool)
    ]


def _peak_of(points, key="y"):
    usable = [point for point in points if _fmt(point.get(key)) is not None]
    if not usable:
        return None
    return max(usable, key=lambda point: point.get(key))


def _sum_of(values):
    return math.fsum(values) if values else 0.0


def _phase_h(kind, result, points, used, details):
    """Faz H türleri: dört cümle, her biri sonuçtan hesaplanmış sayı içerir."""
    handler = _PHASE_H_HANDLERS.get(kind)
    if handler is None:
        return None
    return handler(result, points, used, details)


def _step(result, points, used, details):
    ys = _values(points)
    first, last = ys[0], ys[-1]
    delta = last - first
    return {
        "see": f"Ne görüyorum? {len(points)} basamak noktası, {used} kayıt. Son y={_fmt(last)}.",
        "read": f"Nasıl yorumlamalıyım? İlk basamak {_fmt(first)}, son basamak {_fmt(last)}; fark {_fmt(delta)}.",
        "caution": (
            f"Neye dikkat etmeliyim? {len(points) - 1} aralıkta değer sabittir; ara gözlem yok. "
            f"Kullanılan kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(points)} basamağı notunu yazın.",
    }


def _stem_leaf(result, points, used, details):
    info = details.get("stem_leaf") or {}
    stems = info.get("stems") or len(points)
    observations = info.get("observations") or len(points)
    peak = _peak_of(points, "stem")
    rounded = info.get("rounded_values") or 0
    return {
        "see": f"Ne görüyorum? {stems} gövde, {observations} yaprak gözlem.",
        "read": (
            f"Nasıl yorumlamalıyım? En yoğun gövde {_fmt(peak.get('stem')) if peak else 'yok'}, "
            f"{_fmt(peak.get('leaf_count')) if peak else '0'} yaprak."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? {rounded} gözlemde yaprak rakamı tek ondalığa yuvarlandı; "
            f"gözlem sayısı {observations} korunur."
        ),
        "next": f"Sonraki adım: {stems} gövde için kutu grafiğine bak.",
    }


def _dot_matrix(result, points, used, details):
    info = details.get("dot_matrix") or {}
    rows = info.get("rows") or 0
    observations = info.get("observations") or len(points)
    stack = max((point.get("stack") or 0 for point in points), default=0)
    return {
        "see": f"Ne görüyorum? {rows} kategori satırı, {observations} nokta.",
        "read": f"Nasıl yorumlamalıyım? En kalabalık hücrede {stack} nokta üst üste.",
        "caution": (
            f"Neye dikkat etmeliyim? Hücre genişliği {_fmt(info.get('cell_width'))}; "
            f"nokta yığını birikim değildir. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {rows} satırın dağılımını karşılaştırın.",
    }


def _marimekko(result, points, used, details):
    denominators = details.get("denominators") or {}
    grand = details.get("grand_total") or 0
    order = details.get("category_order") or []
    top = order[0] if order else "yok"
    share = 100 * denominators.get(top, 0) / grand if grand else 0
    return {
        "see": f"Ne görüyorum? {len(order)} kategori, {len(points)} segment, toplam {_fmt(grand)}.",
        "read": f"Nasıl yorumlamalıyım? En geniş sütun {_label(top)}: toplamın %{_fmt(share)}'i.",
        "caution": (
            f"Neye dikkat etmeliyim? Genişlik toplam payıdır, yükseklik mutlak değer; "
            f"ikisi aynı ölçekte değildir. Kayıt {used}."
        ),
        "next": (
            f"Sonraki adım: {_label(top)} sütununun toplam payını %{_fmt(share)} "
            "olarak notlayın."
        ),
    }


def _target(result, points, used, details):
    info = details.get("target") or {}
    rows = info.get("rows") or []
    attainment = info.get("attainment")
    reached = sum(1 for row in rows if row[1] >= row[2])
    return {
        "see": (
            f"Ne görüyorum? {len(rows)} kategori, gerçekleşen toplam "
            f"{_fmt(info.get('actual_total'))}, hedef toplam {_fmt(info.get('goal_total'))}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? Toplam erişim oranı {_fmt(attainment * 100 if attainment is not None else None)}%; "
            f"{reached}/{len(rows)} kategori hedefi geçti."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Hedef sütunu kategori başına tek değerdir; "
            f"hedefi geçmek başarı anlamına gelmez. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(rows)} kategorinin erişim oranını notlayın.",
    }


def _circle_packing(result, points, used, details):
    info = details.get("hierarchy") or {}
    leaves = [point for point in points if point.get("group") != "parent"]
    peak = max((point.get("value") or 0 for point in leaves), default=0)
    return {
        "see": (
            f"Ne görüyorum? {len(leaves)} yaprak dairesi, toplam {_fmt(info.get('leaf_total'))}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En büyük daire {_fmt(peak)} değer taşır; "
            f"alan ebeveyn değeriyle orantılıdır."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? {info.get('structural_rows', 0)} iç düğüm sadece yaprak toplamıdır; "
            f"ikinci kez toplanmaz. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(leaves)} daireyi treemap ile karşılaştırın.",
    }


def _pyramid(result, points, used, details):
    info = details.get("pyramid") or {}
    totals = info.get("side_totals") or {}
    left, right = info.get("left_series"), info.get("right_series")
    return {
        "see": (
            f"Ne görüyorum? {info.get('bands', 0)} yaş bandı, 2 seri "
            f"({_label(left)} ve {_label(right)})."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? {_label(left)} toplamı {_fmt(totals.get(left))}, "
            f"{_label(right)} toplamı {_fmt(totals.get(right))}."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? İki taraf kendi toplamını kullanır, ortak payda yoktur; "
            f"kayıt {used}."
        ),
        "next": (
            f"Sonraki adım: {_label(left)} {_fmt(totals.get(left))} ile "
            f"{_label(right)} {_fmt(totals.get(right))} farkını notlayın."
        ),
    }


def _radial_column(result, points, used, details):
    details.get("radial") or {}
    ys = _values(points)
    peak = max(ys) if ys else 0
    return {
        "see": f"Ne görüyorum? {len(points)} kategori, en büyük değer {_fmt(peak)}.",
        "read": (
            f"Nasıl yorumlamalıyım? Yarıçap değerle orantılıdır; "
            f"{len(points)} dilim eşit açılıdır."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Dilim alanı uzunluğun karesidir; alanı değer sanmayın. "
            f"Kayıt {used}."
        ),
        "next": f"Sonraki adım: en büyük {_fmt(peak)} kategoriyi notlayın.",
    }


def _radial_bar(result, points, used, details):
    series = details.get("series_order") or []
    ys = [point.get("value") or 0 for point in points]
    peak = max(ys) if ys else 0
    return {
        "see": f"Ne görüyorum? {len(series)} halka, {len(points)} dilim, en büyük {_fmt(peak)}.",
        "read": (
            f"Nasıl yorumlamalıyım? Her halka bir seriyi gösterir; "
            f"{len(series)} seri aynı ölçekte karşılaştırılır."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Halkalar toplanmaz; yarıçap halka içinde ölçeklenir. "
            f"Kayıt {used}."
        ),
        "next": (
            f"Sonraki adım: {_label(series[0] if series else '')} halkasının "
            f"{len(points)} dilimini notlayın."
        ),
    }


def _rose(result, points, used, details):
    ys = _values(points)
    peak = max(ys) if ys else 0
    total = _sum_of(ys)
    return {
        "see": f"Ne görüyorum? {len(points)} dilim, toplam {_fmt(total)}, en büyük {_fmt(peak)}.",
        "read": (
            f"Nasıl yorumlamalıyım? Dilim alanı değerle orantılıdır; "
            f"en büyük dilim toplamın %{_fmt(100 * peak / total if total else None)}'i."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Yarıçap değerin kareköküdür; uzunluğu doğrudan okumayın. "
            f"Kayıt {used}."
        ),
        "next": f"Sonraki adım: {_len_text(len(points))} dilimden en büyüğünü notlayın.",
    }


def _len_text(value):
    return str(value)


def _price(result, points, used, details):
    info = details.get("price") or {}
    closes = _values(points)
    highs = [point.get("high") for point in points if point.get("high") is not None]
    lows = [point.get("low") for point in points if point.get("low") is not None]
    spread = (max(highs) - min(lows)) if highs and lows else 0
    last = closes[-1] if closes else None
    return {
        "see": (
            f"Ne görüyorum? {info.get('count', len(points))} dönem, son kapanış {_fmt(last)}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? Gözlenen en yüksek {_fmt(max(highs) if highs else None)}, "
            f"en düşük {_fmt(min(lows) if lows else None)}; aralık {_fmt(spread)}."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Gövde açılış-kapanış farkıdır, fitil aralıktır; "
            f"hacim yoktur. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {info.get('count', len(points))} dönemin kapanışlarını notlayın.",
    }


def _gantt(result, points, used, details):
    info = details.get("gantt") or {}
    spans = [(point.get("right") or 0) - (point.get("left") or 0) for point in points]
    longest = max(spans) if spans else 0
    return {
        "see": f"Ne görüyorum? {info.get('tasks', len(points))} görev, {used} kayıt.",
        "read": (
            f"Nasıl yorumlamalıyım? En uzun görev {_fmt(longest)} birim; "
            f"{len(points)} çubuk başlangıç-bitiş aralığı gösterir."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Çubuk ilerleme yüzdesi değildir; "
            f"birim {info.get('unit', 'koordinat')} cinsindendir. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {info.get('tasks', len(points))} görevin bitiş tarihini notlayın.",
    }


def _spiral(result, points, used, details):
    info = details.get("spiral") or {}
    values = [point.get("original_value") for point in points]
    values = [v for v in values if isinstance(v, (int, float))]
    return {
        "see": f"Ne görüyorum? {info.get('points', len(points))} gözlem, {info.get('turns', 0)} tur.",
        "read": (
            f"Nasıl yorumlamalıyım? Yarıçap değere göre {_fmt(min(values) if values else None)}–"
            f"{_fmt(max(values) if values else None)} aralığında değişir."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Sarmal koordinatı bir ölçüm birimi değildir; "
            f"sıralama X'e göre artandır. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {info.get('points', len(points))} gözlemin sırasını notlayın.",
    }


def _stream(result, points, used, details):
    info = details.get("stream") or {}
    series = info.get("series_order") or []
    widths = [point.get("value") or 0 for point in points]
    peak = max(widths) if widths else 0
    return {
        "see": (
            f"Ne görüyorum? {len(series)} seri, {info.get('points', 0)} zaman noktası, "
            f"{used} kayıt."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En kalın katman {_fmt(peak)}; "
            f"{len(series)} katman merkezlenmiş tabanda akar."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Alt taban negatif veri anlamına gelmez, "
            f"yalnız görsel kaydırmadır. Kayıt {used}."
        ),
        "next": (
            f"Sonraki adım: {_label(series[0] if series else '')} katmanının "
            f"en kalın ölçümü {_fmt(peak)} değerini notlayın."
        ),
    }


def _dot_shape(result, points, used, details):
    info = details.get("dot_shape") or {}
    shapes = info.get("shapes") or []
    areas = [point.get("marker_area") for point in points if point.get("marker_area")]
    return {
        "see": (
            f"Ne görüyorum? {len(points)} nokta, {len(shapes)} işaret şekli, {used} kayıt."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En büyük işaret alanı {_fmt(max(areas) if areas else None)}; "
            f"şekil {len(shapes)} kategoriyi kodlar."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? İşaret alanı değerle orantılıdır, yarıçapla değil; "
            f"boyut ölçümü yoksa sabit alan kullanılır. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(shapes)} şekli ayrı ayrı notlayın.",
    }


def _joint(result, points, used, details):
    info = details.get("joint") or {}
    valid = info.get("valid_pairs") or len(points)
    return {
        "see": (
            f"Ne görüyorum? {valid} ortak sonlu gözlem, 3 panel: saçılım ve iki kenar dağılımı."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? Panel eksenleri bağımsızdır; "
            f"{len(points)} çizim noktası hesaplandı."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? {info.get('excluded_rows', 0)} kayıt ortak sonlu gözlem "
            f"değildir ve çizilmez. Kullanılan kayıt {used}."
        ),
        "next": f"Sonraki adım: {valid} gözlemin saçılım dağılımını notlayın.",
    }


def _parallel_sets(result, points, used, details):
    info = details.get("parallel_sets") or {}
    axes = info.get("axes") or []
    values = [point.get("value") or 0 for point in points]
    peak = max(values) if values else 0
    return {
        "see": (
            f"Ne görüyorum? {len(axes)} eksen, {len(points)} akış bandı, {used} kayıt."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En geniş bant {_fmt(peak)} kayıt; "
            f"{len(axes)} eksen soldan sağa akar."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Bant genişliği kayıt sayısıdır, akış hızı değil; "
            f"eksik kategori sessizce atılmaz. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(axes)} eksenin başlıklarını notlayın.",
    }


def _venn(result, points, used, details):
    info = details.get("venn") or {}
    regions = info.get("regions") or []
    total = sum(region.get("count") or 0 for region in regions)
    sets = info.get("sets") or []
    biggest = max(regions, key=lambda r: r.get("count") or 0, default=None)
    return {
        "see": (
            f"Ne görüyorum? {len(sets)} küme, {len(regions)} bölge, {total} kayıt."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En büyük bölge {_label(biggest.get('label')) if biggest else 'yok'}: "
            f"{_fmt(biggest.get('count')) if biggest else '0'} kayıt."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? {_fmt(info.get('excluded_rows', 0))} kayıt hiçbir kümeye girmiyor; "
            f"bölge toplamları küme toplamlarından büyük olabilir. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(regions)} bölge sayısını notlayın.",
    }


def _arc(result, points, used, details):
    info = details.get("arc") or {}
    values = [point.get("value") or 0 for point in points]
    peak = max(values) if values else 0
    return {
        "see": (
            f"Ne görüyorum? {info.get('node_count', 0)} düğüm, {info.get('edges', 0)} kenar, "
            f"{used} kayıt."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En ağır bağ {_fmt(peak)}; "
            f"{info.get('node_count', 0)} düğüm ilk görülme sırasıyla dizilir."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Yay yüksekliği mesafe değildir, kenar ağırlığıdır; "
            f"yön bilgisi yoktur. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {info.get('edges', 0)} kenarı notlayın.",
    }


def _chord(result, points, used, details):
    info = details.get("chord") or {}
    incident = info.get("incident") or {}
    total = info.get("total") or 0
    busiest = max(incident, key=lambda key: incident[key], default="")
    return {
        "see": (
            f"Ne görüyorum? {len(info.get('nodes', []))} düğüm, {info.get('edges', 0)} kenar, "
            f"toplam ağırlık {_fmt(total)}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? En çok bağlı düğüm {_label(busiest)}: "
            f"toplam ağırlığın %{_fmt(100 * incident.get(busiest, 0) / total if total else None)}'i."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Yay uzunluğu toplam bağ ağırlığıdır, düğüm değeri değil; "
            f"yön yoktur. Kayıt {used}."
        ),
        "next": (
            f"Sonraki adım: {_label(busiest)} düğümünü {_fmt(incident.get(busiest, 0))} "
            "ağırlıkla notlayın."
        ),
    }


def _map_connection(result, points, used, details):
    geo = details.get("geospatial") or {}
    extent = geo.get("extent") or []
    return {
        "see": (
            f"Ne görüyorum? {len(points)} kenar, {used} kayıt, CRS {geo.get('authority', 'yok')}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? Kapsam {len(extent)} koordinat sınırıyla verilir; "
            f"{len(points)} çizgi birer kayıttır."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Çizgi bir yol veya güzergâh değildir; "
            f"CRS ataması koordinatı dönüştürmez. Kayıt {used}."
        ),
        "next": f"Sonraki adım: {len(points)} kenarı notlayın.",
    }


def _map_flow(result, points, used, details):
    geo = details.get("geospatial") or {}
    magnitudes = [point.get("magnitude") or 0 for point in points]
    peak = max(magnitudes) if magnitudes else 0
    return {
        "see": (
            f"Ne görüyorum? {len(points)} akış, en büyük büyüklük {_fmt(peak)}, {used} kayıt."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? Çizgi kalınlığı büyüklükle orantılıdır; "
            f"{len(points)} akış aynı ölçekte çizilir."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Büyüklük negatif olamaz ve mesafe değildir; "
            f"CRS {geo.get('authority', 'yok')} dönüştürmez. Kayıt {used}."
        ),
        "next": f"Sonraki adım: en büyük {_fmt(peak)} akışı notlayın.",
    }


def _peak_label(points, key="y"):
    usable = [p for p in points if isinstance(p.get(key), (int, float))]
    if not usable:
        return None, None
    best = max(usable, key=lambda p: p[key])
    return best.get("label"), best[key]


def _area_chart(result, points, used, details):
    ys = _values(points)
    return {
        "see": f"Ne görüyorum? {len(points)} X değeri, en büyük {_fmt(max(ys))}, en küçük {_fmt(min(ys))}.",
        "read": (
            "Nasıl yorumlamalıyım? Çizginin yüksekliği değeri gösterir; "
            f"altı sıfır tabanına kadar doldurulur. Kayıt {used}."
        ),
        "caution": (
            "Neye dikkat etmeliyim? Dolu alan toplamı değil yalnız çizgiyi vurgular; "
            f"taban sıfırdır. İlk değer {_fmt(ys[0])}, son değer {_fmt(ys[-1])}."
        ),
        "next": f"Sonraki adım: {_fmt(max(ys))} zirvesinin tarihine bakıp nedenini notlayın.",
    }


def _range_chart(result, points, used, details):
    spans = _values(points, "span")
    widest = max(points, key=lambda p: p.get("span") or 0)
    return {
        "see": (
            f"Ne görüyorum? {len(points)} kategori; en geniş aralık {_label(widest.get('label'))} "
            f"({_fmt(widest.get('span'))})."
        ),
        "read": (
            "Nasıl yorumlamalıyım? Çubuk en küçük ile en büyük gözlemi, elmas ortalamayı gösterir. "
            f"En dar aralık {_fmt(min(spans))}."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Aralık yalnız iki uç değere bağlıdır; kayıt {used}. "
            "Güven aralığı değildir."
        ),
        "next": f"Sonraki adım: {_label(widest.get('label'))} kategorisindeki {_fmt(widest.get('low'))} ve {_fmt(widest.get('high'))} uç değerlerini kontrol edin.",
    }


def _proportional_chart(result, points, used, details):
    name, peak = _peak_label(points)
    total = details.get("denominator")
    return {
        "see": f"Ne görüyorum? {len(points)} daire; en büyüğü {_label(name)} ({_fmt(peak)}).",
        "read": (
            "Nasıl yorumlamalıyım? Daire alanı değerle orantılıdır; "
            f"toplam {_fmt(total)}, kayıt {used}."
        ),
        "caution": (
            "Neye dikkat etmeliyim? İnsan gözü alanı uzunluktan zayıf kıyaslar; "
            f"küçük farklar için çubuk daha güvenlidir. {len(points)} kategori var."
        ),
        "next": f"Sonraki adım: {_label(name)} değerini ({_fmt(peak)}) diğerleriyle çubukta da karşılaştırın.",
    }


def _pictogram_chart(result, points, used, details):
    unit = (details.get("pictogram") or {}).get("unit")
    name, peak = _peak_label(points)
    return {
        "see": f"Ne görüyorum? {len(points)} satır; en uzunu {_label(name)} ({_fmt(peak)}).",
        "read": (
            f"Nasıl yorumlamalıyım? Her simge {_fmt(unit)} birimdir; "
            f"kesirli simge genişlikle orantılıdır. Kayıt {used}."
        ),
        "caution": (
            "Neye dikkat etmeliyim? Simge sayısı yuvarlanmış görünür; "
            f"kesin değerler {len(points)} satırın sağında yazılıdır."
        ),
        "next": f"Sonraki adım: birimi {_fmt(unit)} olarak raporunuza yazın.",
    }


def _tally_chart(result, points, used, details):
    name, peak = _peak_label(points)
    return {
        "see": f"Ne görüyorum? {len(points)} kategori, toplam {used} kayıt; en çok {_label(name)} ({_fmt(peak)}).",
        "read": "Nasıl yorumlamalıyım? Her çizgi bir kayıttır; dört çizgiyi beşincisi çaprazlayarak 5'li gruplar oluşturur.",
        "caution": (
            f"Neye dikkat etmeliyim? Çetele yalnız küçük sayımlar içindir; en çok {_fmt(peak)} çizgi okunabilir. "
            "Büyük sayımlarda çubuk kullanın."
        ),
        "next": f"Sonraki adım: {_label(name)} sayısını ({_fmt(peak)}) beklediğiniz değerle karşılaştırın.",
    }


def _word_cloud_chart(result, points, used, details):
    cloud = details.get("word_cloud") or {}
    name, peak = _peak_label(points)
    return {
        "see": (
            f"Ne görüyorum? {len(points)} kelime; en sık '{_label(name)}' ({_fmt(peak)} kez), "
            f"toplam {cloud.get('tokens')} kelime."
        ),
        "read": (
            "Nasıl yorumlamalıyım? Yazı boyutu sıklığın karekökü ile büyür; "
            f"konum ve renk anlam taşımaz. Kayıt {used}."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? {cloud.get('distinct')} farklı kelimeden yalnız {len(points)} tanesi gösterilir; "
            "çekim ekleri ayrı kelime sayılır."
        ),
        "next": f"Sonraki adım: '{_label(name)}' kelimesinin geçtiği {_fmt(peak)} yeri seçip okuyun.",
    }


def _network_chart(result, points, used, details):
    net = details.get("network") or {}
    name, peak = _peak_label(points)
    return {
        "see": (
            f"Ne görüyorum? {len(net.get('nodes') or [])} düğüm, {net.get('edges')} bağlantı, "
            f"{net.get('components')} bağlı parça."
        ),
        "read": (
            "Nasıl yorumlamalıyım? Çizgi kalınlığı ağırlığı, düğüm boyutu ağırlıklı dereceyi gösterir. "
            f"En ağır bağlantı {_label(name)} ({_fmt(peak)})."
        ),
        "caution": (
            "Neye dikkat etmeliyim? Düğüm konumları yerleşim algoritmasından gelir; yakınlık ilişki gücü değildir. "
            f"Kayıt {used}."
        ),
        "next": f"Sonraki adım: en ağır {_fmt(peak)} bağlantının iki ucunu inceleyin.",
    }


def _tree_chart(result, points, used, details):
    tree = details.get("tree") or {}
    return {
        "see": (
            f"Ne görüyorum? {tree.get('nodes')} düğüm, {tree.get('leaves')} yaprak, "
            f"{tree.get('depth')} düzey derinlik; kök {_label(tree.get('root'))}."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? {max((tree.get('nodes') or 1) - 1, 0)} çizginin her biri bir "
            "üst-alt ilişkisidir; yatay sıra yalnız çizim düzenidir."
        ),
        "caution": (
            "Neye dikkat etmeliyim? Ağaç miktar göstermez; boyut için treemap veya sunburst kullanın. "
            f"Kayıt {used}."
        ),
        "next": f"Sonraki adım: en derin {tree.get('depth')}. düzeydeki düğümleri kontrol edin.",
    }


def _timeline_chart(result, points, used, details):
    line = details.get("timeline") or {}
    return {
        "see": f"Ne görüyorum? {line.get('events')} olay, {len(line.get('lanes') or [])} şerit.",
        "read": (
            "Nasıl yorumlamalıyım? Yatay konum zamanı gösterir, aralıklar ölçekle orantılıdır. "
            f"Toplam aralık {_fmt(line.get('span'))} birim."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? Çok sıkışık olaylarda etiketler üst üste biner; kayıt {used}. "
            "Süreli işler için gantt kullanın."
        ),
        "next": f"Sonraki adım: {line.get('events')} olay arasındaki en uzun boşluğu notlayın.",
    }


def _kagi_chart(result, points, used, details):
    kagi = details.get("kagi") or {}
    thick = sum(1 for p in points if p.get("thick"))
    return {
        "see": (
            f"Ne görüyorum? {kagi.get('segments')} çizgi parçası; {thick} tanesi kalın, "
            f"{len(points) - thick} tanesi ince."
        ),
        "read": (
            f"Nasıl yorumlamalıyım? Yön yalnız değer {_fmt(kagi.get('reversal'))} kadar geri dönünce değişir; "
            "kalın çizgi güçlü, ince çizgi zayıf dönemdir."
        ),
        "caution": (
            f"Neye dikkat etmeliyim? X zaman değil dönüş sırasıdır; eşik veri aralığının %4'üdür. Kayıt {used}."
        ),
        "next": f"Sonraki adım: kalın/ince geçişlerinin {kagi.get('segments')} dönüş içindeki yerini notlayın.",
    }


_PHASE_H_HANDLERS = {
    "step": _step,
    "stem-leaf": _stem_leaf,
    "dot-matrix": _dot_matrix,
    "marimekko": _marimekko,
    "target": _target,
    "circle-packing": _circle_packing,
    "pyramid": _pyramid,
    "radial-column": _radial_column,
    "radial-bar": _radial_bar,
    "rose": _rose,
    "candlestick": _price,
    "ohlc": _price,
    "kama": _price,
    "gantt": _gantt,
    "spiral": _spiral,
    "stream": _stream,
    "joint": _joint,
    "dot-shape": _dot_shape,
    "parallel-sets": _parallel_sets,
    "venn": _venn,
    "arc": _arc,
    "chord": _chord,
    "map-connection": _map_connection,
    "map-flow": _map_flow,
    "area": _area_chart,
    "range": _range_chart,
    "proportional-area": _proportional_chart,
    "pictogram": _pictogram_chart,
    "tally": _tally_chart,
    "word-cloud": _word_cloud_chart,
    "network": _network_chart,
    "tree-diagram": _tree_chart,
    "timeline": _timeline_chart,
    "kagi": _kagi_chart,
}

"""Data Viz Catalogue'da olup uygulamada eksik olan on grafik türünün hesabı.

Alan, aralık, orantılı alan, piktogram, tally, kelime bulutu, ağ, ağaç diyagramı,
zaman çizelgesi ve kagi. Hepsi yerel çalışır (ağ/veri bağlantısı yok); yerleşim
(daire, simge, kelime, düğüm) burada deterministik hesaplanır ve her noktaya
``glyph_x``/``glyph_y`` olarak yazılır, böylece tıklama/üyelik çizilen şekle uyar.
"""

import math
import re
from collections import defaultdict
from datetime import date, datetime

import numpy as np

from veri_ufku.charts.distributions import labels
from veri_ufku.storage.project_model import ProjectError

STOPWORDS = frozenset(
    "ve veya ile için bir bu şu o da de ki mi mı mu mü ama fakat gibi çok daha en "
    "ne nasıl ben sen biz siz onlar var yok olarak olan olur oldu ise her kadar "
    "the and for with that this are was were from have has not but you your its "
    "of to in on at by an as is it be or".split()
)

MAX_CATEGORIES = 100
MAX_CIRCLES = 30
MAX_TALLY = 200
MAX_NODES = 60
MAX_EDGES = 200
MAX_TREE = 200
MAX_EVENTS = 100
MAX_POINTS = 2000


def coordinate(value):
    """Sıralı eksen için sayı/tarih → float (gün sıra numarası)."""
    if isinstance(value, bool) or value is None:
        raise ProjectError("X sıralı sayı veya Date/Datetime olmalı.")
    if isinstance(value, datetime):
        return value.toordinal() + (
            value.hour / 24
            + value.minute / 1440
            + value.second / 86400
            + value.microsecond / 86400000000
        )
    if isinstance(value, date):
        return float(value.toordinal())
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise ProjectError("X sonlu olmalı.")
        return float(value)
    raise ProjectError(
        "X sıralı sayı veya Date/Datetime fiziksel tür ister; metin sessiz çevrilmez."
    )


def _uses_y(spec):
    """Sayımda Y ölçümü okunmaz; seçili olsa bile sayısal olması gerekmez."""
    return bool(spec.y) and spec.aggregation != "count"


def calculate(spec, values, numbers, add, used, details, warnings, control):
    """Seçilen türü hesaplar ve kullanılan satır indekslerini döndürür."""
    details["catalogue"] = dict(kind=spec.kind, version=1)
    function = {
        "area": area,
        "range": value_range,
        "proportional-area": proportional_area,
        "pictogram": pictogram,
        "tally": tally,
        "word-cloud": word_cloud,
        "network": network,
        "tree-diagram": tree_diagram,
        "timeline": timeline,
        "kagi": kagi,
    }[spec.kind]
    included = function(spec, values, numbers, add, used, details, warnings, control)
    details["missing_measure_n"] = (
        sum(v is None for v in numbers(spec.y)) if _uses_y(spec) else 0
    )
    details["missing_category_n"] = sum(v is None for v in values[spec.x])
    details["count_policy"] = (
        "count satırı sayar; eksik Y ve eksik kategori ayrıca bildirilir"
        if spec.aggregation == "count"
        else "eksik Y toplamdan ve paydadan çıkar; hesap açık"
    )
    return set(included)


def category_amounts(spec, values, numbers, used, limit, details, nonnegative=True):
    """Kategori başına toplam/sayım: ``order, amounts, buckets, included``."""
    raw = values[spec.x]
    categories = labels(raw)
    measure = numbers(spec.y) if _uses_y(spec) else [1.0] * used
    buckets = defaultdict(list)
    for i in range(used):
        if raw[i] is None and spec.missing_category == "exclude":
            continue
        if measure[i] is None and spec.aggregation != "count":
            continue
        buckets[categories[i]].append(i)
    if not buckets:
        raise ProjectError("Seçili kapsamda uygun katkı yok.")
    order = list(buckets)
    if spec.category_order:
        if set(spec.category_order) != set(order):
            raise ProjectError("Sıra tüm farklı kategori etiketlerini tam içermeli.")
        order = list(spec.category_order)
    if len(order) > limit:
        raise ProjectError(
            f"En fazla {limit} kategori çizilir. Veriyi filtrele ya da sınırı büyüt."
        )
    amounts = {}
    for c in order:
        if spec.aggregation == "count":
            amounts[c] = float(len(buckets[c]))
        else:
            amounts[c] = math.fsum(measure[i] for i in buckets[c])
    if nonnegative and any(v < 0 for v in amounts.values()):
        raise ProjectError(
            "Bu grafik negatif katkı kabul etmez; dot/lollipop/waterfall seç."
        )
    if not all(math.isfinite(v) for v in amounts.values()):
        raise ProjectError("Toplam sonlu değil; veri sessizce düzeltilmedi.")
    details["category_order"] = order
    included = {i for c in order for i in buckets[c]}
    return order, amounts, buckets, included


# --- Alan grafiği -----------------------------------------------------------


def area(spec, values, numbers, add, used, details, warnings, control):
    raw = values[spec.x]
    measure = numbers(spec.y) if _uses_y(spec) else [1.0] * used
    groups = defaultdict(list)
    for i in range(used):
        if raw[i] is None:
            continue
        if measure[i] is None and spec.aggregation != "count":
            continue
        groups[coordinate(raw[i])].append(i)
    if len(groups) < 2:
        raise ProjectError("Alan grafiği en az iki farklı X değeri ister.")
    if len(groups) > MAX_POINTS:
        raise ProjectError("Alan grafiği 2000 farklı X sınırını aşıyor; filtre seç.")
    included = set()
    for x, indices in sorted(groups.items()):
        control.check()
        if spec.aggregation == "count":
            amount = float(len(indices))
        elif spec.aggregation == "sum":
            amount = math.fsum(measure[i] for i in indices)
        else:
            amount = math.fsum(measure[i] for i in indices) / len(indices)
        first = raw[indices[0]]
        add(
            x,
            amount,
            indices,
            label=first.isoformat() if hasattr(first, "isoformat") else str(first),
            bottom=0.0,
            top=amount,
        )
        included.update(indices)
    details["area"] = dict(
        baseline=0.0,
        interpolation="doğrusal; gözlenen X noktaları arası, birleşik alan integral değildir",
        aggregation=spec.aggregation,
        temporal=any(isinstance(v, (date, datetime)) for v in raw if v is not None),
    )
    warnings.append(
        "Alan grafiği çizginin altını doldurur; taban sıfırdır. Alan büyüklüğü toplamı göstermez, kısalmış taban abartı yaratır."
    )
    return included


# --- Aralık grafiği ---------------------------------------------------------


def value_range(spec, values, numbers, add, used, details, warnings, control):
    raw = values[spec.x]
    categories = labels(raw)
    measure = numbers(spec.y)
    buckets = defaultdict(list)
    for i in range(used):
        if raw[i] is None and spec.missing_category == "exclude":
            continue
        if measure[i] is None:
            continue
        buckets[categories[i]].append(i)
    if not buckets:
        raise ProjectError("Seçili kapsamda uygun ölçüm yok.")
    order = list(buckets)
    if spec.category_order:
        if set(spec.category_order) != set(order):
            raise ProjectError("Sıra tüm farklı kategori etiketlerini tam içermeli.")
        order = list(spec.category_order)
    if len(order) > MAX_CATEGORIES:
        raise ProjectError(
            "Bu grafik en çok 100 kategori gösterir. Veriyi filtreyle daralt."
        )
    included = set()
    for k, c in enumerate(order):
        data = [measure[i] for i in buckets[c]]
        low, high = min(data), max(data)
        mean = math.fsum(data) / len(data)
        add(
            k,
            mean,
            buckets[c],
            label=c,
            bottom=low,
            top=high,
            low=low,
            high=high,
            mean=mean,
            span=high - low,
        )
        included.update(buckets[c])
    details.update(
        category_order=order,
        range=dict(
            rule="her kategoride gözlenen en küçük ve en büyük değer; işaret = ortalama",
            note="aralık kesin gözlem sınırıdır, güven aralığı değildir",
        ),
    )
    warnings.append(
        "Aralık yalnız uç değerleri gösterir; tek bir aykırı değer çubuğu uzatır. Dağılım için kutu/violin da bakın."
    )
    return included


# --- Orantılı alan ----------------------------------------------------------


def proportional_area(spec, values, numbers, add, used, details, warnings, control):
    order, amounts, buckets, included = category_amounts(
        spec, values, numbers, used, MAX_CIRCLES, details
    )
    grand = math.fsum(amounts.values())
    peak = max(amounts.values())
    if grand <= 0 or peak <= 0:
        raise ProjectError("Orantılı alan pozitif toplam ister.")
    columns = max(1, math.ceil(math.sqrt(len(order))))
    cell = 2.4
    for k, c in enumerate(order):
        row, col = divmod(k, columns)
        radius = math.sqrt(amounts[c] / peak)
        add(
            k,
            amounts[c],
            buckets[c],
            label=c,
            percent=100 * amounts[c] / grand,
            radius=radius,
            glyph_x=col * cell,
            glyph_y=-row * cell,
        )
    details.update(
        denominator=grand,
        proportional_area=dict(
            rule="daire alanı değerle orantılı; yarıçap = karekök(değer / en büyük değer)",
            columns=columns,
            cell=cell,
            maximum=peak,
        ),
    )
    warnings.append(
        "Alan algısı uzunluktan zayıftır; küçük farkları görmek için çubuk veya dot grafiği daha güvenlidir."
    )
    return included


# --- Piktogram --------------------------------------------------------------


def nice_unit(peak, max_icons=20):
    """1, 2, 5 × 10^k basamağından, en uzun satır en çok 20 simge olacak en küçük birim."""
    if peak <= 0:
        return 1.0
    exponent = math.floor(math.log10(peak / max_icons)) if peak > max_icons else 0
    for scale in (10**exponent * m for m in (1, 2, 5, 10)):
        if peak / scale <= max_icons:
            return float(scale)
    return float(10 ** (exponent + 1))


def pictogram(spec, values, numbers, add, used, details, warnings, control):
    order, amounts, buckets, included = category_amounts(
        spec, values, numbers, used, 20, details
    )
    peak = max(amounts.values())
    if peak <= 0:
        raise ProjectError("Piktogram pozitif değer ister.")
    unit = nice_unit(peak)
    for k, c in enumerate(order):
        icons = amounts[c] / unit
        add(
            k,
            amounts[c],
            buckets[c],
            label=c,
            icons=icons,
            full_icons=int(icons),
            fraction=icons - int(icons),
            unit=unit,
            glyph_x=max(icons, 0.5) / 2 + 0.5,
            glyph_y=-k,
        )
    details["pictogram"] = dict(
        unit=unit,
        rule="1 simge = birim; kesirli simge genişlikle orantılı; birim 1/2/5×10^k seçilir, satır ≤ 20 simge",
        max_icons=math.ceil(peak / unit),
    )
    warnings.append(
        f"Her simge {unit:g} birimdir. Kesirli simge yaklaşık okunur; kesin değer veri tablosunda."
    )
    return included


# --- Tally ------------------------------------------------------------------


def tally(spec, values, numbers, add, used, details, warnings, control):
    order, amounts, buckets, included = category_amounts(
        spec, values, numbers, used, 30, details
    )
    if any(v > MAX_TALLY for v in amounts.values()):
        raise ProjectError(
            "Tally küçük sayımlar içindir (kategori başına en çok 200); histogram/çubuk seç."
        )
    for k, c in enumerate(order):
        count = int(amounts[c])
        add(
            k,
            count,
            buckets[c],
            label=c,
            groups_of_five=count // 5,
            remainder=count % 5,
            glyph_x=(count // 5 + (1 if count % 5 else 0)) * 1.5 / 2,
            glyph_y=-k,
        )
    details["tally"] = dict(
        rule="her çizgi bir kayıt; dört çizgiyi beşinci çizgi çaprazlar",
        total=int(sum(amounts.values())),
        max_per_category=MAX_TALLY,
    )
    return included


# --- Kelime bulutu ----------------------------------------------------------

_TOKEN = re.compile(r"[^\W\d_]{3,}", re.UNICODE)


def lower_tr(text):
    return text.replace("İ", "i").replace("I", "ı").lower()


def word_cloud(spec, values, numbers, add, used, details, warnings, control):
    raw = values[spec.x]
    if any(v is not None and not isinstance(v, str) for v in raw):
        raise ProjectError("Kelime bulutu metin (String) sütunu ister.")
    counts = defaultdict(int)
    rows = defaultdict(set)
    tokens = 0
    for i in range(used):
        control.check()
        if raw[i] is None:
            continue
        for token in _TOKEN.findall(lower_tr(raw[i])):
            tokens += 1
            if token in STOPWORDS:
                continue
            counts[token] += 1
            rows[token].add(i)
    if not counts:
        raise ProjectError("Kelime bulutu için uygun kelime bulunamadı.")
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[
        : max(1, min(spec.top_n, 100))
    ]
    width = max(400.0, spec.width / spec.dpi * 72 * 0.92)
    height = max(260.0, spec.height / spec.dpi * 72 * 0.80)
    peak = top[0][1]
    placed = []
    included = set()
    for k, (word, count) in enumerate(top):
        control.check()
        size = 10 + 38 * math.sqrt(count / peak)
        w, h = 0.58 * size * len(word) + 6, size * 1.25
        spot = None
        for step in range(0, 4000):
            angle = 0.35 * step
            radius = 0.9 * angle
            cx = width / 2 + radius * math.cos(angle) * 1.5
            cy = height / 2 + radius * math.sin(angle)
            box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
                continue
            if all(
                box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]
                for b in placed
            ):
                spot = (cx, cy, box)
                break
        if spot is None:
            warnings.append(
                f"Kelime bulutunda {len(top) - k} kelime sığmadı; en sık kelimeler çizildi."
            )
            break
        placed.append(spot[2])
        members = sorted(rows[word])
        included.update(members)
        add(
            k,
            count,
            members,
            label=word,
            size=size,
            share=count / tokens,
            glyph_x=spot[0],
            glyph_y=spot[1],
        )
    details["word_cloud"] = dict(
        tokens=tokens,
        distinct=len(counts),
        shown=len(placed),
        min_length=3,
        stopwords="yerleşik kısa Türkçe/İngilizce liste (%d kelime) çıkarıldı"
        % len(STOPWORDS),
        size_rule="yazı boyutu karekök(sıklık) ile artar; konum anlam taşımaz",
        canvas=[width, height],
    )
    warnings.append(
        "Kelime bulutunda yalnız yazı boyutu bilgi taşır; konum ve renk anlamsızdır. Kesin sıklıklar veri tablosunda."
    )
    return included


# --- Ağ diyagramı -----------------------------------------------------------


def spring_layout(nodes, weights, iterations=200):
    """Fruchterman-Reingold; başlangıç çember olduğu için sonuç belirlidir."""
    n = len(nodes)
    index = {name: i for i, name in enumerate(nodes)}
    angle = 2 * np.pi * np.arange(n) / n
    pos = np.column_stack([np.cos(angle), np.sin(angle)])
    if n == 1:
        return pos
    k = 1.0 / math.sqrt(n)
    heaviest = max(weights.values())
    temperature = 0.1
    for _ in range(iterations):
        delta = pos[:, None, :] - pos[None, :, :]
        distance = np.maximum(np.linalg.norm(delta, axis=2), 1e-6)
        force = (k * k / distance**2)[:, :, None] * delta
        displacement = force.sum(axis=1)
        for (a, b), w in weights.items():
            i, j = index[a], index[b]
            d = pos[i] - pos[j]
            dist = max(float(np.linalg.norm(d)), 1e-6)
            pull = (dist / k) * (0.5 + 0.5 * w / heaviest) * d / dist
            displacement[i] -= pull
            displacement[j] += pull
        length = np.maximum(np.linalg.norm(displacement, axis=1), 1e-9)
        pos += displacement / length[:, None] * np.minimum(length, temperature)[:, None]
        temperature = max(temperature * 0.97, 0.002)
    pos -= pos.mean(axis=0)
    span = np.abs(pos).max() or 1.0
    return pos / span


def network(spec, values, numbers, add, used, details, warnings, control):
    sources, targets = values[spec.x], values[spec.target]
    amounts = numbers(spec.y) if _uses_y(spec) else [1.0] * used
    if any(not isinstance(v, str) or not v for v in sources + targets):
        raise ProjectError("Ağ kaynak/hedef boş olmayan metin olmalı.")
    if any(v is None or v < 0 for v in amounts):
        raise ProjectError("Ağ bağlantı ağırlığı sonlu ve negatif olmayan olmalı.")
    edges = defaultdict(list)
    for i, (s, t) in enumerate(zip(sources, targets)):
        if s == t:
            raise ProjectError("Ağ kendine dönen bağlantı (self-loop) desteklemez.")
        if amounts[i] > 0:
            edges[tuple(sorted((s, t)))].append(i)
    nodes = sorted({n for pair in edges for n in pair})
    if not edges:
        raise ProjectError("Ağ pozitif ağırlıklı bağlantı ister.")
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        raise ProjectError("Ağ en fazla 60 düğüm ve 200 bağlantı çizer; filtre seç.")
    weight = {pair: math.fsum(amounts[i] for i in rows) for pair, rows in edges.items()}
    positions = spring_layout(nodes, weight)
    where = {name: positions[i] for i, name in enumerate(nodes)}
    degree = defaultdict(float)
    connections = defaultdict(int)
    for (a, b), w in weight.items():
        degree[a] += w
        degree[b] += w
        connections[a] += 1
        connections[b] += 1
    components = _components(nodes, list(weight))
    included = set()
    for k, (pair, rows) in enumerate(sorted(edges.items())):
        control.check()
        a, b = pair
        mid = (where[a] + where[b]) / 2
        add(
            k,
            weight[pair],
            rows,
            label=f"{a} — {b}",
            source=a,
            target=b,
            glyph_x=float(mid[0]),
            glyph_y=float(mid[1]),
        )
        included.update(rows)
    details["network"] = dict(
        nodes=[
            dict(
                id=name,
                x=float(where[name][0]),
                y=float(where[name][1]),
                weighted_degree=degree[name],
                connections=connections[name],
            )
            for name in nodes
        ],
        edges=len(weight),
        components=components,
        layout="Fruchterman-Reingold; başlangıç çember, sabit yineleme — konum anlam taşımaz",
        direction="yönsüz; A–B ve B–A tek bağlantıda toplanır",
    )
    warnings.append(
        "Ağda düğüm konumları yerleşim algoritmasının ürünüdür; yakınlık ilişki gücü sayılmaz. Düğüm boyutu = ağırlıklı derece."
    )
    return included


def _components(nodes, pairs):
    parent = {n: n for n in nodes}

    def find(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for a, b in pairs:
        parent[find(a)] = find(b)
    return len({find(n) for n in nodes})


# --- Ağaç diyagramı ---------------------------------------------------------


def tree_diagram(spec, values, numbers, add, used, details, warnings, control):
    ids, parents = values[spec.x], values[spec.parent]
    if any(not isinstance(v, str) or not v for v in ids):
        raise ProjectError("Ağaç düğüm kimliği boş olmayan metin olmalı.")
    if len(set(ids)) != len(ids):
        raise ProjectError("Ağaç düğüm kimlikleri benzersiz olmalı.")
    if used > MAX_TREE:
        raise ProjectError("Ağaç diyagramı en fazla 200 düğüm çizer; filtre seç.")
    row = {n: i for i, n in enumerate(ids)}
    children = defaultdict(list)
    roots = []
    for n, p in zip(ids, parents):
        if p is None or p == "":
            roots.append(n)
        elif p not in row:
            raise ProjectError("Ağaç üst düğümü düğüm listesinde yok: " + str(p))
        elif p == n:
            raise ProjectError("Ağaç düğümü kendi üst düğümü olamaz.")
        else:
            children[p].append(n)
    if len(roots) != 1:
        raise ProjectError("Ağaç tam bir kök (üst düğümü boş) ister.")
    depth, order, leaf = {roots[0]: 0}, [], {}
    stack = [roots[0]]
    while stack:
        n = stack.pop()
        order.append(n)
        for c in reversed(children[n]):
            depth[c] = depth[n] + 1
            stack.append(c)
    if len(order) != len(ids):
        raise ProjectError("Ağaç döngü içeriyor veya köke bağlanmayan düğüm var.")
    if max(depth.values()) > 8:
        raise ProjectError("Ağaç en fazla 8 düzey çizer.")
    cursor = [0]

    def place(n):
        kids = children[n]
        if not kids:
            leaf[n] = float(cursor[0])
            cursor[0] += 1
        else:
            for c in kids:
                place(c)
            leaf[n] = (leaf[kids[0]] + leaf[kids[-1]]) / 2

    place(roots[0])
    for k, n in enumerate(order):
        control.check()
        add(
            leaf[n],
            -depth[n],
            [row[n]],
            label=n,
            parent=parents[row[n]] or "",
            depth=depth[n],
            children=len(children[n]),
            glyph_x=leaf[n],
            glyph_y=-float(depth[n]),
        )
    details["tree"] = dict(
        root=roots[0],
        depth=max(depth.values()),
        leaves=cursor[0],
        nodes=len(ids),
        layout="yapraklar eşit aralıklı, ebeveyn çocuklarının ortasında",
    )
    return set(range(used))


# --- Zaman çizelgesi --------------------------------------------------------


def timeline(spec, values, numbers, add, used, details, warnings, control):
    raw = values[spec.x]
    if any(v is None for v in raw):
        raise ProjectError("Zaman çizelgesinde olay zamanı eksik olamaz.")
    if used > MAX_EVENTS:
        raise ProjectError("Zaman çizelgesi en fazla 100 olay çizer; filtre seç.")
    lanes_raw = labels(values[spec.group]) if spec.group else ["Olaylar"] * used
    lanes = list(dict.fromkeys(lanes_raw))
    if len(lanes) > 8:
        raise ProjectError("Zaman çizelgesi en fazla 8 şerit ister.")
    names = values[spec.target] if spec.target else [None] * used
    events = sorted(range(used), key=lambda i: (coordinate(raw[i]), i))
    for i in events:
        control.check()
        x = coordinate(raw[i])
        name = names[i]
        when = raw[i].isoformat() if hasattr(raw[i], "isoformat") else str(raw[i])
        add(
            x,
            lanes.index(lanes_raw[i]),
            [i],
            label=str(name) if name not in (None, "") else when,
            group=lanes_raw[i],
            when=when,
        )
    first, last = coordinate(raw[events[0]]), coordinate(raw[events[-1]])
    details["timeline"] = dict(
        lanes=lanes,
        events=len(events),
        span=last - first,
        temporal=any(isinstance(v, (date, datetime)) for v in raw),
        rule="olaylar zamana göre sıralı; aralıklar zaman ölçeğiyle orantılı",
    )
    return set(range(used))


# --- Kagi -------------------------------------------------------------------


def kagi(spec, values, numbers, add, used, details, warnings, control):
    raw = values[spec.x]
    price = numbers(spec.y)
    rows = [
        (coordinate(raw[i]), price[i], i)
        for i in range(used)
        if raw[i] is not None and price[i] is not None
    ]
    rows.sort()
    if len(rows) < 3:
        raise ProjectError("Kagi en az üç sıralı gözlem ister.")
    if len(rows) > MAX_POINTS:
        raise ProjectError("Kagi 2000 gözlem sınırını aşıyor; filtre seç.")
    if len({r[0] for r in rows}) != len(rows):
        raise ProjectError(
            "Kagi her X için tek değer ister; yinelenen zamanlar sessizce birleştirilmez."
        )
    data = [r[1] for r in rows]
    reversal = 0.04 * (max(data) - min(data))
    if reversal <= 0:
        raise ProjectError("Kagi sabit seriyi çizemez; en az iki farklı değer ister.")
    segments = []
    direction = 0
    start = data[0]
    extreme = data[0]
    first_row = 0
    extreme_row = 0
    for position in range(1, len(rows)):
        value = data[position]
        if direction == 0:
            if abs(value - start) >= reversal:
                direction = 1 if value > start else -1
                extreme, extreme_row = value, position
        elif direction == 1:
            if value > extreme:
                extreme, extreme_row = value, position
            elif extreme - value >= reversal:
                segments.append((start, extreme, 1, first_row, extreme_row))
                start, first_row = extreme, extreme_row
                direction, extreme, extreme_row = -1, value, position
        else:
            if value < extreme:
                extreme, extreme_row = value, position
            elif value - extreme >= reversal:
                segments.append((start, extreme, -1, first_row, extreme_row))
                start, first_row = extreme, extreme_row
                direction, extreme, extreme_row = 1, value, position
    if direction == 0:
        raise ProjectError(
            "Kagi için dönüş eşiğine (veri aralığının %4'ü) ulaşan hareket yok."
        )
    segments.append((start, extreme, direction, first_row, extreme_row))
    thick = False
    shoulder = waist = None
    included = set()
    for k, (a, b, d, r0, r1) in enumerate(segments):
        control.check()
        if d == 1:
            if shoulder is not None and b > shoulder:
                thick = True
            shoulder_candidate = b
        else:
            if waist is not None and b < waist:
                thick = False
            waist_candidate = b
        members = [rows[r][2] for r in range(r0, r1 + 1)]
        included.update(members)
        add(
            k,
            b,
            members,
            label=f"{a:g} → {b:g}",
            start=a,
            end=b,
            direction="yukarı" if d == 1 else "aşağı",
            thick=thick,
            glyph_x=float(k),
            glyph_y=(a + b) / 2,
        )
        if d == 1:
            shoulder = shoulder_candidate
        else:
            waist = waist_candidate
    details["kagi"] = dict(
        reversal=reversal,
        rule="dönüş eşiği = veri aralığının %4'ü; kalın çizgi önceki omzu aşınca, ince çizgi önceki dibi kırınca başlar",
        segments=len(segments),
        source_order="X artan; zaman ölçeği yok, yalnız yön değişimleri",
    )
    warnings.append(
        "Kagi zamanı değil fiyat dönüşlerini gösterir; eşik %4 sabittir. X ekseni zaman değildir."
    )
    return included

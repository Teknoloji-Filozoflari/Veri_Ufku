"""Validated additive composition, hierarchy and flow; no implicit data repair."""

import math
from collections import defaultdict
from dataclasses import replace
from datetime import date, datetime, timedelta

import numpy as np

from veri_ufku.charts.contracts import CATALOGUE_KINDS, COMPOSITION_SCHEMAS
from veri_ufku.charts.distributions import labels
from veri_ufku.storage.project_model import ProjectError


def total(values):
    try:
        result = math.fsum(values)
    except OverflowError:
        raise ProjectError(
            "Toplam çizilemeyecek kadar büyük. Sütunu daha büyük bir birime çevir."
        ) from None
    if not math.isfinite(result):
        raise ProjectError("Toplam hesaplanamadı; sayılar çok büyük.")
    return result


def ordered(spec, categories, required=False):
    unique = list(dict.fromkeys(categories))
    if spec.category_order:
        if set(spec.category_order) != set(unique):
            raise ProjectError(
                "Sıra tüm farklı kategori/aşama etiketlerini tam içermeli."
            )
        return list(spec.category_order)
    if required:
        raise ProjectError("Aşamaların sırasını yaz.")
    return unique


def calculate(spec, values, numbers, add, used, details, warnings, control):
    details.update(
        composition_version=1,
        input_schema=COMPOSITION_SCHEMAS[spec.kind],
        aggregation=spec.aggregation,
        normalization="none",
        missing_category=spec.missing_category,
        missing_measure_policy="excluded, not in denominator; no imputation",
        denominator_scope="selected version + explicit view/sample; included additive values",
        structural_rows=0,
    )
    included = set()
    if spec.kind in ("treemap", "sunburst", "circle-packing"):
        t_spec, t_values, t_numbers, t_add, t_used, rows = (
            spec,
            values,
            numbers,
            add,
            used,
            None,
        )
        if spec.auto_path():
            t_spec, t_values, t_numbers, t_add, t_used, rows = path_tree(
                spec, values, numbers, add, used, details, control
            )
        if spec.kind == "circle-packing":
            circle_packing(t_spec, t_values, t_numbers, t_add, t_used, details, control)
        else:
            hierarchy(t_spec, t_values, t_numbers, t_add, t_used, details, control)
        indices = details.pop("included_indices")
        if rows is not None:
            indices = {r for n in indices for r in rows[n]}
        included.update(indices)
    elif spec.kind in ("sankey", "alluvial"):
        flow(spec, values, numbers, add, used, details, control)
        included.update(details.pop("included_indices"))
    elif spec.kind in CATALOGUE_KINDS:
        from veri_ufku.charts.catalogue import calculate as catalogue_calculate

        included.update(
            catalogue_calculate(
                spec, values, numbers, add, used, details, warnings, control
            )
        )
    elif spec.kind == "target":
        target_bullet(spec, values, numbers, add, used, details, warnings)
        included.update(details.pop("included_indices"))
    elif spec.kind == "pyramid":
        pyramid(spec, values, numbers, add, used, details, warnings)
        included.update(details.pop("included_indices"))
    elif spec.kind == "radar":
        arrays = {c: numbers(c) for c in spec.columns}
        eligible = [
            i
            for i in range(used)
            if all(arrays[c][i] is not None for c in spec.columns)
        ]
        if not eligible:
            raise ProjectError(
                "Radar için seçili sütunların hepsi dolu olan satır gerekir."
            )
        groups = labels(values[spec.group]) if spec.group else ["All"] * used
        order = ordered(spec, [groups[i] for i in eligible])
        if len(order) > 6:
            raise ProjectError("Radar en fazla 6 grup; dot/parallel seç.")
        scales = {}
        for c in spec.columns:
            data = [arrays[c][i] for i in eligible]
            scales[c] = [min(data), max(data)]
        for g in order:
            indices = [i for i in eligible if groups[i] == g]
            for k, c in enumerate(spec.columns):
                lo, hi = scales[c]
                normalized = [
                    (arrays[c][i] - lo) / (hi - lo) if hi != lo else 0.5
                    for i in indices
                ]
                add(
                    2 * math.pi * k / len(spec.columns),
                    total(normalized) / len(indices),
                    indices,
                    label=g,
                    group=g,
                    column=c,
                )
        included.update(eligible)
        details.update(
            aggregation="group mean of complete-case per-column minmax",
            radar=dict(
                scales=scales,
                constant=0.5,
                columns=list(spec.columns),
                group_order=order,
                advanced=True,
                alternative="dot / parallel coordinates",
            ),
        )
        warnings.append(
            "Radar alanı eksen sırasına bağlıdır; farklı birimler per-column minmax ile normalize edilir. Dot/parallel daha açık alternatif."
        )
    elif spec.kind == "funnel":
        if any(v is None or not isinstance(v, str) or not v for v in values[spec.x]):
            raise ProjectError(
                "Aşama sütununda boş satır var. Önce onları doldur ya da filtrele."
            )
        stages = labels(values[spec.x])
        order = ordered(spec, stages, required=True)
        if len(order) > 12:
            raise ProjectError("Huni en fazla 12 aşama gösterir.")
        entities = values[spec.entity] if spec.funnel_unit == "people" else None
        previous = None
        duplicates = 0
        first = None
        for k, stage in enumerate(order):
            indices = [i for i in range(used) if stages[i] == stage]
            if entities is not None:
                if any(
                    entities[i] is None
                    or isinstance(entities[i], float)
                    and not math.isfinite(entities[i])
                    for i in indices
                ):
                    raise ProjectError("Huni için kişi sütununda boş değer olamaz.")
                identities = {
                    (type(entities[i]).__name__, str(entities[i])) for i in indices
                }
                if previous is not None and not identities <= previous:
                    raise ProjectError(
                        "Bazı kişiler önceki aşamada yokken sonraki aşamada görünüyor. Aşama sırasını denetle."
                    )
                duplicates += len(indices) - len(identities)
                amount = len(identities)
                previous = identities
            else:
                amount = len(indices)
                if previous is not None and amount > previous:
                    raise ProjectError(
                        "Olay sayısı ilerleyen aşamada artıyor; bu huni bir dönüşüm göstermez. Kişi sayısını seç."
                    )
                previous = amount
            first = amount if first is None else first
            add(
                k,
                amount,
                indices,
                label=stage,
                percent=100 * amount / first if first else 0,
            )
        included.update(range(used))
        details.update(
            aggregation="distinct entity per stage"
            if entities is not None
            else "event row count; repeats included",
            funnel=dict(
                unit=spec.funnel_unit,
                stage_order=order,
                duplicate_person_stage_events=duplicates,
                denominator=first,
                cohort="nested source identities"
                if entities is not None
                else "event counts; not individual conversion",
            ),
            denominator=first,
        )
    else:
        raw = values[spec.x]
        categories = labels(raw)
        measure = numbers(spec.y)
        groups = labels(values[spec.group]) if spec.group else [""] * used
        eligible = []
        for i in range(used):
            if (
                raw[i] is None
                and spec.missing_category == "exclude"
                or spec.group
                and values[spec.group][i] is None
                and spec.missing_category == "exclude"
            ):
                continue
            if measure[i] is None:
                if spec.aggregation == "count":
                    eligible.append(i)
                continue
            eligible.append(i)
        if spec.kind in (
            "pie",
            "donut",
            "pareto",
            "stacked-bar",
            "percent-bar",
            "stacked-area",
            "percent-area",
            "marimekko",
            "radial-bar",
            "radial-column",
            "rose",
        ) and any(measure[i] is not None and measure[i] < 0 for i in eligible):
            raise ProjectError(
                "Bu grafik eksi değer gösteremez. Şelale ya da nokta grafiği seç."
            )
        if not eligible:
            raise ProjectError("Seçili satırlarda çizilecek değer yok.")
        included.update(eligible)
        buckets = defaultdict(list)
        for i in eligible:
            buckets[categories[i], groups[i]].append(i)
        if len(buckets) > min(spec.point_limit, 500):
            raise ProjectError(
                "Kategori ve seri birleşimi 500’ü aşıyor. Veriyi filtreyle daralt."
            )

        def aggregate(indices):
            if spec.aggregation == "count":
                return len(indices)
            a = [measure[i] for i in indices]
            if spec.aggregation == "sum":
                return total(a)
            if spec.aggregation == "mean":
                return total(a) / len(a)
            result = float(getattr(np, spec.aggregation)(a))
            if not math.isfinite(result):
                raise ProjectError("Özet değer hesaplanamadı; sayılar çok büyük.")
            return result

        if spec.kind == "waterfall":
            if any(v is None for v in measure):
                raise ProjectError("Şelale grafiğinde her adımın bir değeri olmalı.")
            order = ordered(spec, [categories[i] for i in eligible], required=True)
            if len(order) != len(eligible) or len(eligible) != used:
                raise ProjectError(
                    "Şelale grafiği her adım için tek ve dolu bir satır ister."
                )
            roles = values[spec.waterfall_role]
            by = {categories[i]: i for i in eligible}
            if (
                len(order) < 2
                or roles[by[order[0]]] != "start"
                or roles[by[order[-1]]] != "end"
                or any(roles[by[k]] != "change" for k in order[1:-1])
            ):
                raise ProjectError(
                    "Adımların sırası başlangıç, değişimler ve bitiş olmalı."
                )
            start = measure[by[order[0]]]
            current = start
            for k, label in enumerate(order):
                i = by[label]
                value = measure[i]
                role = roles[i]
                before = 0 if role in ("start", "end") else current
                if role == "change":
                    current = total([current, value])
                if role == "end" and not math.isclose(
                    current, value, rel_tol=1e-9, abs_tol=1e-12
                ):
                    raise ProjectError(
                        "Şelalenin bitiş değeri, başlangıç ve ara değişimlerin toplamına eşit değil."
                    )
                after = value if role in ("start", "end") else current
                add(
                    k,
                    after,
                    [i],
                    label=label,
                    bottom=min(before, after),
                    top=max(before, after),
                    delta=value,
                    role=role,
                )
            details.update(
                waterfall=dict(
                    start=start,
                    end=current,
                    order=order,
                    tolerance="rtol1e-9;atol1e-12",
                ),
                aggregation="verified start/change/end; no total double counting",
            )
        elif spec.kind == "calendar":
            if any(not isinstance(raw[i], (date, datetime)) for i in eligible):
                raise ProjectError(
                    "Takvim grafiği tarih sütunu ister. Sütunun türünü önce tarihe çevir."
                )
            days = defaultdict(list)
            for i in eligible:
                d = raw[i].date() if isinstance(raw[i], datetime) else raw[i]
                days[d].append(i)
            first, last = min(days), max(days)
            if (last - first).days > 366 or len({d.year for d in days}) > 1:
                raise ProjectError(
                    "Takvim grafiği tek bir yıl gösterir. Veriyi bir yıla filtrele."
                )
            origin = date(first.year, 1, 1)
            origin -= timedelta(days=origin.weekday())
            for day, indices in sorted(days.items()):
                add(
                    (day - origin).days // 7,
                    day.weekday(),
                    indices,
                    label=day.isoformat(),
                    z=aggregate(indices),
                )
            details["calendar"] = dict(
                year=first.year,
                week_start="Monday",
                origin=origin.isoformat(),
                missing_days="blank: unknown, not zero",
                timezone="Datetime local calendar date; no implicit UTC conversion",
            )
        else:
            order = ordered(spec, [categories[i] for i in eligible])
            series = list(dict.fromkeys(groups[i] for i in eligible))
            if len(order) > 100 or len(series) > min(spec.top_n, 12):
                raise ProjectError(
                    "Bu grafik en çok 100 kategori ve 12 seri gösterir. Veriyi filtreyle daralt."
                )
            if spec.kind in ("stacked-area", "percent-area"):
                if any(
                    raw[i] is None
                    or not isinstance(raw[i], (int, float, date, datetime))
                    or isinstance(raw[i], bool)
                    for i in eligible
                ):
                    raise ProjectError(
                        "Alan grafiğinin yatay ekseni sayı ya da tarih olmalı."
                    )
                coordinate = {categories[i]: raw[i] for i in eligible}
                if spec.category_order:
                    if any(
                        coordinate[a] >= coordinate[b] for a, b in zip(order, order[1:])
                    ):
                        raise ProjectError("Area X sırası artan olmalı.")
                else:
                    order.sort(key=coordinate.get)
                if any((c, g) not in buckets for c in order for g in series):
                    raise ProjectError(
                        "Bazı gruplarda bazı noktaların değeri yok; alan grafiği boşlukları sıfır saymaz. Çizgi grafiği seç."
                    )
            amounts = {
                (c, g): aggregate(indices) for (c, g), indices in buckets.items()
            }
            grand = total(amounts.values())
            if spec.kind in ("pie", "donut", "pareto"):
                if spec.group:
                    raise ProjectError(
                        "Bu grafik tek kategori ister. “Gruplara ayır” alanını boş bırak."
                    )
                if grand <= 0 or spec.kind in ("pie", "donut") and len(order) > 6:
                    raise ProjectError(
                        "Pasta ve halka grafiği en çok 6 kategori gösterir; toplam sıfırdan büyük olmalı."
                    )
                if spec.kind == "pareto":
                    order.sort(key=lambda c: -amounts[c, ""])
                cumulative = 0
                for k, c in enumerate(order):
                    amount = amounts[c, ""]
                    cumulative = total([cumulative, amount])
                    add(
                        k,
                        amount,
                        buckets[c, ""],
                        label=c,
                        percent=100 * amount / grand,
                        cumulative_percent=100 * cumulative / grand,
                    )
                details.update(
                    denominator=grand,
                    category_order=order,
                    parts_policy="mutually exclusive X categories; each source row once",
                )
            elif spec.kind in ("dot", "lollipop", "radial-column", "rose"):
                if spec.group:
                    raise ProjectError(
                        "Bu grafik tek kategori gösterir. Grupları karşılaştırmak için küçük grafiklere böl."
                    )
                for k, c in enumerate(order):
                    add(k, amounts[c, ""], buckets[c, ""], label=c)
                details["category_order"] = order
                if spec.kind in ("radial-column", "rose"):
                    peak = max(amounts.values())
                    details["radial"] = dict(
                        radius_rule="radius proportional to value"
                        if spec.kind == "radial-column"
                        else "radius proportional to sqrt(value); sector area proportional to value",
                        maximum=peak,
                        categories=len(order),
                    )
            else:
                denominators = {
                    c: total(amounts.get((c, g), 0) for g in series) for c in order
                }
                if any(v <= 0 for v in denominators.values()):
                    raise ProjectError("Her kategorinin toplamı sıfırdan büyük olmalı.")
                for k, c in enumerate(order):
                    bottom = 0
                    for g in series:
                        amount = amounts.get((c, g), 0)
                        display = (
                            100 * amount / denominators[c]
                            if spec.kind.startswith("percent")
                            else amount
                        )
                        indices = buckets.get((c, g), [])
                        x = k
                        if "area" in spec.kind:
                            v = coordinate[c]
                            x = (
                                v.toordinal()
                                + (
                                    v.hour / 24
                                    + v.minute / 1440
                                    + v.second / 86400
                                    + v.microsecond / 86400000000
                                    if isinstance(v, datetime)
                                    else 0
                                )
                                if isinstance(v, date)
                                else float(v)
                            )
                        add(
                            x,
                            bottom + display,
                            indices,
                            label=c,
                            group=g,
                            bottom=bottom,
                            top=bottom + display,
                            value=amount,
                            percent=100 * amount / denominators[c],
                        )
                        bottom += display
                details.update(
                    denominators=denominators,
                    grand_total=grand,
                    category_order=order,
                    series_order=series,
                    normalization="100 percent per X"
                    if spec.kind.startswith("percent")
                    else "additive; baseline zero",
                    area_interpolation="linear between observed ordered coordinates; not integrated total"
                    if "area" in spec.kind
                    else "none",
                )
        details["missing_measure_n"] = sum(v is None for v in measure)
        details["missing_category_n"] = sum(v is None for v in raw)
        details["count_policy"] = (
            "count includes rows with missing Y"
            if spec.aggregation == "count"
            else "missing Y excluded from aggregate and denominator"
        )
    details.update(included_n=len(included), excluded_rows=used - len(included))
    control.check()


def path_tree(spec, values, numbers, add, used, details, control):
    """Kategori sütunlarından düğüm/üst düğüm tablosunu kurar; kaynak satırlar yaprağa bağlanır.

    Her satır sütun sırasıyla bir yol izler (ör. ülke > şirket > durum). Yaprak değeri satırların
    toplamı (veya sayısı) olur; iç düğümler 0 kalır, çifte sayım olmaz. Satır üyeliği yapraklarda tutulur.
    """
    columns = list(spec.columns)
    counting = spec.aggregation == "count"
    measure = [1.0] * used if counting else numbers(spec.y)
    exclude_missing = spec.missing_category == "exclude"
    leaf_rows, skipped_missing, skipped_measure = {}, 0, 0
    for i in range(used):
        control.check()
        parts = [values[c][i] for c in columns]
        if any(v is None for v in parts):
            if exclude_missing:
                skipped_missing += 1
                continue
            parts = ["(eksik)" if v is None else v for v in parts]
        if measure[i] is None:
            skipped_measure += 1
            continue
        path = tuple(str(v) if str(v) else "(boş)" for v in parts)
        leaf_rows.setdefault(path, []).append(i)
    if not leaf_rows:
        raise ProjectError("Hiyerarşi için uygun satır yok.")
    prefixes = {(): []}
    for path in leaf_rows:
        for depth in range(1, len(path)):
            prefixes.setdefault(path[:depth], [])
    keys = [()] + [k for k in prefixes if k] + list(leaf_rows)
    if len(keys) > 200:
        raise ProjectError(
            f"Hiyerarşi {len(keys)} düğüm üretir (en fazla 200). Daha az kategorili sütun seç veya veriyi filtrele."
        )
    ids, used_ids = {}, set()
    for key in keys:
        text = "Tümü" if not key else " › ".join(key)
        base, k = text, 1
        while text in used_ids:
            k += 1
            text = f"{base} [{k}]"
        used_ids.add(text)
        ids[key] = text
    nodes = [ids[k] for k in keys]
    parents = [None if not k else ids[k[:-1]] for k in keys]
    rows = [leaf_rows.get(k, []) for k in keys]
    values_out = [total(measure[i] for i in r) if r else 0.0 for r in rows]
    short = {ids[k]: (k[-1] if k else "Tümü") for k in keys}
    cols = {"__vu_node": nodes, "__vu_parent": parents}
    t_values = {**values, **cols}
    t_spec = replace(spec, x="__vu_node", parent="__vu_parent", y="__vu_value")

    def t_numbers(c):
        return values_out if c == "__vu_value" else numbers(c)

    def t_add(x, y, members, label="", **extras):
        flat = sorted({r for n in members for r in rows[n]})
        return add(x, y, flat, label=short.get(label, label), **extras)

    details["path_hierarchy"] = dict(
        columns=columns,
        measure="count" if counting else "sum",
        nodes=len(nodes),
        excluded_missing_category=skipped_missing,
        excluded_missing_measure=skipped_measure,
        double_counting="satırlar yalnız yaprağa bağlanır; iç düğüm değeri 0, toplamlar görüntüdür",
    )
    return t_spec, t_values, t_numbers, t_add, len(nodes), rows


def tree(spec, values, numbers, used, control):
    """Hiyerarşi ağacını doğrular; sonuç çizim düzenine bağlı değildir."""
    nodes = values[spec.x]
    parents = values[spec.parent]
    measure = numbers(spec.y)
    if (
        used > 200
        or any(not isinstance(n, str) or not n for n in nodes)
        or len(set(nodes)) != used
    ):
        raise ProjectError(
            "Bu grafik en çok 200 parça gösterir ve her parçanın adı bir kez geçmeli, boş olmamalı."
        )
    indices = {n: i for i, n in enumerate(nodes)}
    children = defaultdict(list)
    roots = []
    if any(v is None or v < 0 for v in measure):
        raise ProjectError("Hiyerarşi değerleri eksik/nonfinite/negatif olamaz.")
    for n, p in zip(nodes, parents):
        if p is None:
            roots.append(n)
        elif p not in indices:
            raise ProjectError(
                "Üst parça sütunundaki her ad, parça adları arasında bulunmalı; en üst parçada boş kalmalı."
            )
        else:
            children[p].append(n)
    colors = {}
    depth = {}
    desc = {}
    sums = {}

    def visit(n, d):
        if colors.get(n) == 1:
            raise ProjectError(
                "Bir parça kendi altında yer alıyor. Üst parça sütununu düzelt."
            )
        if colors.get(n) == 2:
            return
        if d > 8:
            raise ProjectError("Hiyerarşi en çok 8 kat olabilir.")
        colors[n] = 1
        depth[n] = d
        members = [indices[n]]
        for c in children[n]:
            visit(c, d + 1)
            members.extend(desc[c])
        if children[n] and measure[indices[n]] != 0:
            raise ProjectError(
                "Üst başlıkların değeri 0 olmalı; yoksa aynı değer iki kez toplanır."
            )
        sums[n] = (
            total(sums[c] for c in children[n]) if children[n] else measure[indices[n]]
        )
        desc[n] = members
        colors[n] = 2

    # Audit every component, including a disconnected cycle.
    for n in roots:
        visit(n, 0)
    for n in nodes:
        if colors.get(n) != 2:
            visit(n, 0)
    if len(roots) != 1 or sums[roots[0]] <= 0:
        raise ProjectError("Tek bir en üst parça ve sıfırdan büyük bir toplam gerekir.")
    return dict(
        nodes=nodes,
        parents=parents,
        indices=indices,
        children=children,
        roots=roots,
        depth=depth,
        desc=desc,
        sums=sums,
        root=roots[0],
    )


def hierarchy(spec, values, numbers, add, used, details, control):
    t = tree(spec, values, numbers, used, control)
    nodes, parents, indices = t["nodes"], t["parents"], t["indices"]
    children, depth, desc, sums, root = (
        t["children"],
        t["depth"],
        t["desc"],
        t["sums"],
        t["root"],
    )
    numbers(spec.y)

    rects = {}
    angles = {}

    def layout(n, x, y, w, h, a, b):
        rects[n] = [float(v) for v in (x, y, w, h)]
        angles[n] = [float(a), float(b)]
        cursor = x if depth[n] % 2 == 0 else y
        angle = a
        for c in children[n]:
            fraction = sums[c] / sums[n] if sums[n] else 0
            if depth[n] % 2 == 0:
                layout(c, cursor, y, w * fraction, h, angle, angle + (b - a) * fraction)
                cursor += w * fraction
            else:
                layout(c, x, cursor, w, h * fraction, angle, angle + (b - a) * fraction)
                cursor += h * fraction
            angle += (b - a) * fraction

    layout(root, 0, 0, 1, 1, 0, 360)
    represented = set()
    for n in nodes:
        control.check()
        if sums[n] <= 0:
            continue
        if spec.kind == "treemap" and children[n]:
            continue
        x, y, w, h = rects[n]
        a, b = angles[n]
        r = depth[n] + 0.5
        members = (
            desc[n]
            if spec.kind == "sunburst"
            else [indices[n]]
            + [indices[p] for p in ancestor_chain(n, indices, parents)]
        )
        represented.update(members)
        px, py = (
            (x + w / 2, y + h / 2)
            if spec.kind == "treemap"
            else (
                r * math.cos(math.radians((a + b) / 2)),
                r * math.sin(math.radians((a + b) / 2)),
            )
        )
        add(
            px,
            py,
            members,
            label=n,
            value=sums[n],
            rect=rects[n],
            theta=[a, b],
            depth=depth[n],
            percent=100 * sums[n] / sums[root],
        )
    details.update(
        denominator=sums[root],
        included_indices=list(represented),
        structural_rows=sum(bool(children[n]) for n in nodes),
        hierarchy=dict(
            root=root,
            zero_nodes=[n for n in nodes if sums[n] == 0],
            leaf_total=sums[root],
            node_totals=sums,
            depth=depth,
            parent=dict(zip(nodes, parents)),
            layout="slice-and-dice alternating depth"
            if spec.kind == "treemap"
            else "angular fraction of parent; radial depth rings",
            double_counting="internal source values must be0; descendant sums are display totals, never re-summed",
        ),
    )


def find_spot(cx, cy, radius, r, placed):
    """Ebeveyn dairesi içinde çakışmayan bir konum ara; deterministik ızgara."""
    angles, steps = 36, 12
    for a in range(angles):
        theta = 2 * math.pi * a / angles
        for s in range(steps + 1):
            d = (radius - r) * s / steps
            px, py = cx + d * math.cos(theta), cy + d * math.sin(theta)
            if all(
                (px - ox) ** 2 + (py - oy) ** 2 >= (r + or_) ** 2 - 1e-12
                for ox, oy, or_ in placed
            ):
                return px, py, r
    return None


def pack_children(cx, cy, radius, shares):
    """Çocuk daireleri ebeveyn dairesine paketler; ortak faktör alan oranını korur."""
    for factor in (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2):
        items = sorted(
            ((key, math.sqrt(share) * radius * factor) for key, share in shares),
            key=lambda item: -item[1],
        )
        placed, result = [], {}
        for key, r in items:
            spot = find_spot(cx, cy, radius, r, placed)
            if spot is None:
                break
            placed.append(spot)
            result[key] = spot
        if len(result) == len(items):
            return result, factor
    return {}, None


def circle_packing(spec, values, numbers, add, used, details, control):
    """Daire paketleme: iç içe daireler, çocuk alanı ebeveyn değeriyle orantılı."""
    t = tree(spec, values, numbers, used, control)
    nodes, indices, parents = t["nodes"], t["indices"], t["parents"]
    children, depth, sums, root = t["children"], t["depth"], t["sums"], t["root"]
    circles = {root: (0.5, 0.5, 0.5)}
    factors = {}
    order = sorted(nodes, key=lambda n: depth[n])
    for n in order:
        control.check()
        kids = children.get(n, [])
        if not kids or sums[n] <= 0:
            continue
        cx, cy, radius = circles[n]
        shares = [(c, sums[c] / sums[n] if sums[n] else 0) for c in kids]
        packed, factor = pack_children(cx, cy, radius, shares)
        factors[n] = factor
        for key, spot in packed.items():
            circles[key] = spot
    represented = set(indices.values())
    for n in nodes:
        if n not in circles or children.get(n):
            continue
        cx, cy, radius = circles[n]
        members = [indices[n]] + [
            indices[p] for p in ancestor_chain(n, indices, parents)
        ]
        add(
            cx,
            cy,
            members,
            label=n,
            value=sums[n],
            radius=radius,
            depth=depth[n],
            percent=100 * sums[n] / sums[root],
        )
    for n in nodes:
        if n not in circles or not children.get(n):
            continue
        cx, cy, radius = circles[n]
        add(
            cx,
            cy,
            [indices[n]],
            label=n,
            value=sums[n],
            radius=radius,
            depth=depth[n],
            group="parent",
            percent=100 * sums[n] / sums[root],
        )
    if not represented:
        raise ProjectError("Daire paketleme için yerleştirilebilir yaprak yok.")
    details.update(
        denominator=sums[root],
        included_indices=list(represented),
        structural_rows=sum(bool(children[n]) for n in nodes),
        hierarchy=dict(
            root=root,
            zero_nodes=[n for n in nodes if sums[n] == 0],
            leaf_total=sums[root],
            node_totals=sums,
            depth=depth,
            parent=dict(zip(nodes, parents)),
            layout="hierarchical circle packing; child area proportional to the leaf amount inside its parent circle",
            packing_factors={k: v for k, v in factors.items() if v is not None},
            double_counting="internal source values must be0; descendant sums are display totals, never re-summed",
        ),
    )


def target_bullet(spec, values, numbers, add, used, details, warnings):
    """Hedef (bullet) grafiği: gerçekleşen değer ve hedef işareti."""
    raw = values[spec.x]
    categories = labels(raw)
    actual = numbers(spec.y)
    goal = numbers(spec.target)
    if any(actual[i] is None or goal[i] is None for i in range(used)):
        raise ProjectError(
            "Hedef grafiğinde her satırın gerçekleşen ve hedef değeri dolu olmalı."
        )
    if any(actual[i] < 0 or goal[i] < 0 for i in range(used)):
        raise ProjectError("Hedef grafiği negatif değer kabul etmez.")
    buckets = defaultdict(list)
    for i in range(used):
        buckets[categories[i]].append(i)
    order = ordered(spec, [categories[i] for i in range(used)])
    if len(order) > 100:
        raise ProjectError("Hedef grafiği en fazla 100 kategori.")
    rows = []
    for k, c in enumerate(order):
        members = buckets[c]
        goals = {goal[i] for i in members}
        if len(goals) != 1:
            raise ProjectError(
                "Aynı kategoride birden çok hedef değeri var; her kategorinin tek hedefi olmalı."
            )
        target_value = goals.pop()
        value = (
            total([actual[i] for i in members])
            if spec.aggregation == "sum"
            else len(members)
        )
        add(
            k,
            value,
            members,
            label=c,
            target=target_value,
            attainment=(value / target_value if target_value else None),
            percent=100 * value / target_value if target_value else None,
        )
        rows.append((c, value, target_value))
    actual_total = total([v for _, v, _ in rows])
    goal_total = total([t for _, _, t in rows])
    details.update(
        included_indices=[i for c in order for i in buckets[c]],
        denominator=goal_total,
        target=dict(
            rows=rows,
            actual_total=actual_total,
            goal_total=goal_total,
            attainment=actual_total / goal_total if goal_total else None,
            unit="category",
            semantics="actual bar length versus explicit target marker; no imputation",
        ),
    )


def pyramid(spec, values, numbers, add, used, details, warnings):
    """Nüfus piramidi: yaş bandı × iki seri, aynalı yatay sütunlar."""
    raw = values[spec.x]
    categories = labels(raw)
    series = labels(values[spec.group])
    measure = numbers(spec.y)
    eligible = [
        i
        for i in range(used)
        if measure[i] is not None
        and not (raw[i] is None and spec.missing_category == "exclude")
    ]
    if not eligible:
        raise ProjectError("Nüfus piramidi için uygun ölçüm yok.")
    if any(measure[i] < 0 for i in eligible):
        raise ProjectError("Nüfus piramidi negatif sayım kabul etmez.")
    order = ordered(spec, [categories[i] for i in eligible])
    series_order = list(dict.fromkeys(series[i] for i in eligible))
    if len(series_order) != 2:
        raise ProjectError("Nüfus piramidi tam iki seri ister (kadın/erkek).")
    if len(order) > 60:
        raise ProjectError("Nüfus piramidi en fazla 60 yaş bandı.")
    buckets = defaultdict(list)
    for i in eligible:
        buckets[categories[i], series[i]].append(i)
    rows = []
    for k, c in enumerate(order):
        for j, g in enumerate(series_order):
            members = buckets.get((c, g), [])
            value = (
                total([measure[i] for i in members])
                if spec.aggregation == "sum"
                else len(members)
            )
            add(k, value, members, label=c, group=g, side=j)
            rows.append((c, g, value))
    side_totals = {g: total([v for _, s, v in rows if s == g]) for g in series_order}
    details.update(
        included_indices=[i for i in eligible],
        denominator=total(side_totals.values()),
        pyramid=dict(
            series_order=series_order,
            side_totals=side_totals,
            bands=len(order),
            left_series=series_order[0],
            right_series=series_order[1],
            semantics="mirrored horizontal bars; each side uses its own series total, not a shared denominator",
        ),
    )


def ancestor_chain(n, indices, parents):
    chain = []
    p = parents[indices[n]]
    while p is not None:
        chain.append(p)
        p = parents[indices[p]]
    return chain


def flow(spec, values, numbers, add, used, details, control):
    sources, targets, amounts = values[spec.x], values[spec.target], numbers(spec.y)
    if any(not isinstance(v, str) or not v for v in sources + targets) or any(
        v is None or v < 0 for v in amounts
    ):
        raise ProjectError(
            "Kaynak ve hedef adları dolu, miktarlar sıfır ya da pozitif olmalı."
        )
    edges = defaultdict(list)
    for i, (s, t, v) in enumerate(zip(sources, targets, amounts)):
        if s == t:
            raise ProjectError("Akışta kaynak ile hedef aynı olamaz.")
        if v > 0:
            edges[s, t].append(i)
    nodes = list(dict.fromkeys(sources + targets))
    if len(nodes) > 50 or len(edges) > 100 or not edges:
        raise ProjectError(
            "Akış grafiği en çok 50 nokta ve 100 bağlantı gösterir; toplam akış sıfırdan büyük olmalı."
        )
    weights = {
        edge: total(amounts[i] for i in indices) for edge, indices in edges.items()
    }
    incoming = defaultdict(list)
    outgoing = defaultdict(list)
    for (s, t), v in weights.items():
        outgoing[s].append(t)
        incoming[t].append(s)
    indegree = {n: len(incoming[n]) for n in nodes}
    queue = [n for n in nodes if not indegree[n]]
    levels = {n: 0 for n in queue}
    visited = []
    while queue:
        n = queue.pop(0)
        visited.append(n)
        for t in outgoing[n]:
            levels[t] = max(levels.get(t, 0), levels[n] + 1)
            indegree[t] -= 1
            if not indegree[t]:
                queue.append(t)
    if len(visited) != len(nodes):
        raise ProjectError(
            "Akış başladığı yere geri dönüyor. Döngüyü oluşturan satırları çıkar."
        )
    ins = {n: total(weights[s, n] for s in incoming[n]) for n in nodes}
    outs = {n: total(weights[n, t] for t in outgoing[n]) for n in nodes}
    for n in nodes:
        if (
            incoming[n]
            and outgoing[n]
            and not math.isclose(ins[n], outs[n], rel_tol=1e-9, abs_tol=1e-12)
        ):
            raise ProjectError("Bu noktaya giren ve çıkan miktar eşit değil: " + n)
    if spec.kind == "alluvial" and any(levels[t] != levels[s] + 1 for s, t in edges):
        raise ProjectError(
            "Bu grafik yalnız art arda gelen aşamaları bağlar. Aşama atlayan akışlar için Sankey’i seç."
        )
    boundary = total(outs[n] for n in nodes if not incoming[n])
    sink = total(ins[n] for n in nodes if not outgoing[n])
    if not math.isclose(boundary, sink, rel_tol=1e-9, abs_tol=1e-12):
        raise ProjectError("Toplam kaynak/sink akışı uyuşmuyor.")
    boxes = {}
    for level in sorted(set(levels.values())):
        cursor = 0
        for n in nodes:
            if levels[n] != level:
                continue
            height = max(ins[n], outs[n]) / boundary
            boxes[n] = [level, cursor, height]
            cursor += height + 0.08
    in_cursor = {n: boxes[n][1] for n in nodes}
    out_cursor = dict(in_cursor)
    for (s, t), v in weights.items():
        control.check()
        width = v / boundary
        start = out_cursor[s]
        end = in_cursor[t]
        out_cursor[s] += width
        in_cursor[t] += width
        add(
            (levels[s] + levels[t]) / 2,
            (start + end + width) / 2,
            edges[s, t],
            label=s + " → " + t,
            value=v,
            source=s,
            target=t,
            flow_width=width,
            source_bottom=start,
            target_bottom=end,
            source_x=levels[s] + 0.06,
            target_x=levels[t] - 0.06,
        )
    details.update(
        denominator=boundary,
        included_indices=[i for indices in edges.values() for i in indices],
        flow=dict(
            incoming=ins,
            outgoing=outs,
            levels=levels,
            nodes=boxes,
            source_total=boundary,
            sink_total=sink,
            edge_total=total(weights.values()),
            zero_excluded=sum(v == 0 for v in amounts),
            balance_tolerance="rtol1e-9;atol1e-12",
            semantics="aggregated edge quantities; repeated transit counted once per edge, boundary total is denominator; no inferred individual paths",
        ),
    )


def preflight(spec, used, control):
    """Reject exact node/step explosions before materializing selected data."""
    if (
        spec.kind in ("treemap", "sunburst", "circle-packing")
        and not spec.auto_path()
        and used > 200
    ):
        raise ProjectError(
            "Bu grafik en çok 200 parça gösterir. Veriyi filtreyle daralt."
        )
    if spec.kind == "waterfall" and used > 100:
        raise ProjectError("Şelale grafiği en fazla 100 farklı adım çizer.")
    if (
        spec.kind == "radar"
        and used * len(spec.columns) * 160 > control.budget.ram_bytes // 2
    ):
        raise ProjectError(
            "Radar grafiği için veri çok büyük. Daha az satırla çiz: “Süzülmüş verinin ilk N satırıyla”."
        )

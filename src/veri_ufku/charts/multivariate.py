"""Bounded CPU relationships. Every glyph retains immutable source membership."""

import math
from collections import defaultdict
from datetime import date, datetime

import numpy as np
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.spatial import cKDTree

from veri_ufku.charts.contracts import MULTIVARIATE_KINDS
from veri_ufku.charts.distributions import labels
from veri_ufku.storage.project_model import ProjectError


def preflight(spec, used, control):
    if spec.kind not in MULTIVARIATE_KINDS:
        return
    panels = len(spec.columns) ** 2 if spec.kind == "pair" else 1
    edges = used * (
        panels
        if spec.kind == "pair"
        else len(spec.columns)
        if spec.kind in ("parallel", "grouped-heatmap", "clustered-heatmap")
        else 1
    )
    if edges * 160 > control.budget.ram_bytes // 2:
        raise ProjectError(
            f"Panel ön kontrolü: {panels} panel / {edges} üyelik; RAM bütçesi aşılıyor. Daha az sütun veya açık ilk-N örnek seç."
        )
    if (
        spec.kind in ("pair", "parallel", "bubble", "facets", "conditional")
        and used > spec.point_limit
    ):
        raise ProjectError(
            f"Panel ön kontrolü: {panels} panel / {used} satır; nokta limiti {spec.point_limit}. Örneklem al ya da yoğunluk grafiğini seç."
        )


def calculate(spec, values, numbers, add, used, details, warnings, control):
    group = labels(values[spec.group]) if spec.group else [""] * used
    facets = labels(values[spec.facet]) if spec.facet else [""] * used
    group_order, facet_order = list(dict.fromkeys(group)), list(dict.fromkeys(facets))
    if len(group_order) > min(spec.top_n, 100) or len(facet_order) > 4:
        raise ProjectError(
            "En çok 100 grup ve 4 panel çizilir. Veriyi filtreyle daralt."
        )
    if spec.category_order:
        if set(spec.category_order) != set(group_order):
            raise ProjectError("Kategori sırası tüm farklı grup etiketlerini içermeli.")
        group_order = list(spec.category_order)
    details.update(
        multivariate_version=1,
        facet_scale=spec.facet_scale,
        group_order=group_order,
        facets=facet_order,
        panels=[],
        preflight=dict(
            columns=len(spec.columns),
            input_rows=used,
            estimated_memberships=used
            * (
                len(spec.columns) ** 2
                if spec.kind == "pair"
                else max(1, len(spec.columns))
            ),
        ),
        selection_action="view only; explicit filtered dataset action required",
        aggregation="none",
        normalization="none",
    )
    included = set()

    def panel(title, xcol="", ycol="", **extra):
        index = len(details["panels"])
        details["panels"].append(
            dict(index=index, title=title, xcol=xcol, ycol=ycol, **extra)
        )
        return index

    if spec.kind == "pair":
        arrays = {c: numbers(c) for c in spec.columns}
        for row, yc in enumerate(spec.columns):
            for col, xc in enumerate(spec.columns):
                control.check()
                pid = panel("", xc, yc, row=row, col=col)
                eligible = [
                    i
                    for i in range(used)
                    if arrays[xc][i] is not None and arrays[yc][i] is not None
                ]
                included.update(eligible)
                if row == col:
                    data = [arrays[xc][i] for i in eligible]
                    if not data:
                        continue
                    counts, bins = np.histogram(data, bins=spec.bins)
                    for k, count in enumerate(counts):
                        members = [
                            i
                            for i in eligible
                            if bins[k] <= arrays[xc][i] <= bins[k + 1]
                            and (k == len(counts) - 1 or arrays[xc][i] < bins[k + 1])
                        ]
                        add(
                            (bins[k] + bins[k + 1]) / 2,
                            int(count),
                            members,
                            panel=pid,
                            left=float(bins[k]),
                            right=float(bins[k + 1]),
                            diagonal=True,
                        )
                else:
                    for i in eligible:
                        add(
                            arrays[xc][i], arrays[yc][i], [i], panel=pid, group=group[i]
                        )
        details["pair_policy"] = (
            "pairwise complete cases; diagonal count histogram; off-diagonal source observations"
        )
    elif spec.kind in ("grouped-heatmap", "clustered-heatmap"):
        arrays = {c: numbers(c) for c in spec.columns}
        rows = (
            sorted(group_order) if spec.heatmap_order == "alphabetical" else group_order
        )
        matrix = np.empty((len(rows), len(spec.columns)))
        members = {}
        if len(rows) * len(spec.columns) > spec.point_limit:
            raise ProjectError("Heatmap hücre genişlemesi nokta limitini aşıyor.")
        for j, label in enumerate(rows):
            for k, c in enumerate(spec.columns):
                indices = [
                    i
                    for i in range(used)
                    if group[i] == label and arrays[c][i] is not None
                ]
                if not indices:
                    raise ProjectError(
                        "Isı haritasında verisi olmayan hücreler boş bırakıldı."
                    )
                included.update(indices)
                members[j, k] = indices
                a = np.asarray([arrays[c][i] for i in indices])
                if spec.aggregation not in (
                    "mean",
                    "sum",
                    "median",
                    "min",
                    "max",
                    "count",
                ):
                    raise ProjectError("Heatmap için açık agregasyon seç.")
                matrix[j, k] = (
                    len(a)
                    if spec.aggregation == "count"
                    else getattr(np, spec.aggregation)(a)
                )
        if not np.isfinite(matrix).all():
            raise ProjectError(
                "Isı haritasının değerleri çizilemeyecek kadar büyük. Sütunu daha büyük bir birime çevir."
            )
        center, scale = np.zeros(len(spec.columns)), np.ones(len(spec.columns))
        if spec.heatmap_scale == "column-zscore":
            center, scale = matrix.mean(axis=0), matrix.std(axis=0, ddof=0)
            if not np.isfinite(center).all() or not np.isfinite(scale).all():
                raise ProjectError(
                    "Heatmap ölçek hesabı sonlu değil; daha küçük ölçüm ölçeği seç."
                )
            scale[scale == 0] = 1
            matrix = (matrix - center) / scale
        ro, co = list(range(len(rows))), list(range(len(spec.columns)))
        trees = {}
        if spec.kind == "clustered-heatmap":
            for key, a in (("rows", matrix), ("columns", matrix.T)):
                control.check()
                if len(a) > 1:
                    tree = linkage(
                        a,
                        method=spec.cluster_method,
                        metric="euclidean",
                        optimal_ordering=False,
                    )
                    trees[key] = tree.tolist()
                    order = leaves_list(tree).astype(int).tolist()
                    if key == "rows":
                        ro = order
                    else:
                        co = order
        pid = panel("Grouped values")
        for y, j in enumerate(ro):
            for x, k in enumerate(co):
                add(
                    x,
                    y,
                    members[j, k],
                    label=rows[j],
                    panel=pid,
                    z=float(matrix[j, k]),
                    column=spec.columns[k],
                )
        details.update(
            aggregation=spec.aggregation,
            heatmap=dict(
                scale=spec.heatmap_scale,
                ordering=spec.heatmap_order,
                row_labels=[rows[j] for j in ro],
                column_ids=[spec.columns[k] for k in co],
                row_order=ro,
                column_order=co,
                center=center.tolist(),
                divisor=scale.tolist(),
                method=spec.cluster_method if trees else "none",
                metric="euclidean" if trees else "none",
                linkage=trees,
                color_limits=[float(matrix.min()), float(matrix.max())],
            ),
        )
    elif spec.kind == "parallel":
        arrays, scales = {}, {}
        for c in spec.columns:
            try:
                arrays[c] = numbers(c)
            except ProjectError:
                # Never assign ordinal distances to category labels.
                raise ProjectError(
                    "Parallel coordinates sayısal ölçümler ister; kategoriler için grouped heatmap/facet seç."
                ) from None
            finite = [v for v in arrays[c] if v is not None]
            if not finite:
                raise ProjectError("Parallel coordinates boş ölçüm içeriyor.")
            scales[c] = [min(finite), max(finite)]
        pid = panel("Numeric axes: independent min/max scaling")
        for i in range(used):
            if any(arrays[c][i] is None for c in spec.columns):
                continue
            included.add(i)
            for k, c in enumerate(spec.columns):
                lo, hi = scales[c]
                add(
                    k,
                    (arrays[c][i] - lo) / (hi - lo) if hi != lo else 0.5,
                    [i],
                    panel=pid,
                    line=i,
                    group=group[i],
                    original_value=arrays[c][i],
                )
        details["parallel"] = dict(
            scales=scales,
            normalization="per-column minmax; constant=0.5",
            category_policy="reject; no continuous category interpolation",
        )
    elif spec.kind in ADVANCED_KINDS:
        included.update(
            advanced(spec, values, numbers, add, used, details, warnings, control)
        )
    else:
        xs, ys = numbers(spec.x), numbers(spec.y)
        sizes = numbers(spec.size) if spec.kind == "bubble" else None
        if sizes is not None and any(v is None or v < 0 for v in sizes):
            raise ProjectError(
                "Bubble boyutu eksik/nonfinite/negatif olamaz; sıfır açıkça dışlanır."
            )
        eligible = [
            i
            for i in range(used)
            if xs[i] is not None
            and ys[i] is not None
            and (sizes is None or sizes[i] > 0)
        ]
        if not eligible:
            raise ProjectError("Sonlu ilişki çifti yok.")
        included.update(eligible)
        if spec.kind in ("hexbin", "density-2d"):
            pid = panel("CPU aggregation", spec.x, spec.y)
            xa, ya = (
                np.array([xs[i] for i in eligible]),
                np.array([ys[i] for i in eligible]),
            )
            xmin, xmax, ymin, ymax = (
                float(xa.min()),
                float(xa.max()),
                float(ya.min()),
                float(ya.max()),
            )
            if xmin == xmax:
                xmin, xmax = xmin - 0.5, xmax + 0.5
            if ymin == ymax:
                ymin, ymax = ymin - 0.5, ymax + 0.5
            if spec.kind == "hexbin":
                # Two staggered lattices; nearest center in hex metric x²+3y².
                nx, ny = spec.grid_bins, max(1, int(spec.grid_bins / math.sqrt(3)))
                dx, dy = (xmax - xmin) / nx, (ymax - ymin) / ny
                centers = [
                    (xmin + j * dx, ymin + k * dy)
                    for j in range(nx + 1)
                    for k in range(ny + 1)
                ] + [
                    (xmin + (j + 0.5) * dx, ymin + (k + 0.5) * dy)
                    for j in range(nx)
                    for k in range(ny)
                ]
                normalized = [
                    ((x - xmin) / dx, math.sqrt(3) * (y - ymin) / dy)
                    for x, y in centers
                ]
                _, nearest = cKDTree(normalized).query(
                    np.column_stack(((xa - xmin) / dx, math.sqrt(3) * (ya - ymin) / dy))
                )
                buckets = defaultdict(list)
                for i, k in zip(eligible, nearest):
                    buckets[int(k)].append(i)
                for k, indices in buckets.items():
                    x, y = centers[k]
                    add(x, y, indices, panel=pid, z=len(indices), dx=dx, dy=dy)
                details.update(
                    aggregation="hexagonal count",
                    hexbin=dict(
                        gridsize=[nx, ny],
                        extent=[xmin, xmax, ymin, ymax],
                        metric="normalized x²+3y²; nearest staggered lattice",
                        tie_policy="cKDTree deterministic input order",
                    ),
                )
            else:
                xe, ye = (
                    np.linspace(xmin, xmax, spec.grid_bins + 1),
                    np.linspace(ymin, ymax, spec.grid_bins + 1),
                )
                buckets = defaultdict(list)
                for i in eligible:
                    k = min(
                        spec.grid_bins - 1,
                        int(np.searchsorted(xe, xs[i], side="right") - 1),
                    )
                    j = min(
                        spec.grid_bins - 1,
                        int(np.searchsorted(ye, ys[i], side="right") - 1),
                    )
                    buckets[k, j].append(i)
                area = float((xe[1] - xe[0]) * (ye[1] - ye[0]))
                for (k, j), indices in buckets.items():
                    add(
                        (xe[k] + xe[k + 1]) / 2,
                        (ye[j] + ye[j + 1]) / 2,
                        indices,
                        panel=pid,
                        z=len(indices) / (len(eligible) * area),
                        left=float(xe[k]),
                        right=float(xe[k + 1]),
                        bottom=float(ye[j]),
                        top=float(ye[j + 1]),
                    )
                details.update(
                    aggregation="rectangular histogram",
                    normalization="density: sum(cell_density * cell_area)=1",
                    density_2d=dict(
                        x_edges=xe.tolist(), y_edges=ye.tolist(), cell_area=area
                    ),
                )
        else:
            if spec.kind == "conditional":
                partitions = [("Pooled", eligible)] + [
                    (g, [i for i in eligible if group[i] == g]) for g in group_order
                ]
                if len(partitions) > 5:
                    raise ProjectError(
                        "Koşullu ilişki en fazla 4 grup + pooled panel destekler."
                    )
            elif spec.kind == "facets":
                partitions = [
                    (f, [i for i in eligible if facets[i] == f]) for f in facet_order
                ]
            else:
                partitions = [("", eligible)]
            for name, indices in partitions:
                pid = panel(name, spec.x, spec.y)
                for i in indices:
                    extras = dict(panel=pid, group=group[i])
                    if sizes is not None:
                        ratio = sizes[i] / max(sizes)
                        extras.update(
                            size_value=sizes[i],
                            marker_area=400
                            * (ratio if spec.bubble_encoding == "area" else ratio**2),
                        )
                    add(xs[i], ys[i], [i], **extras)
                if spec.kind == "conditional":
                    a, b = (
                        np.array([xs[i] for i in indices]),
                        np.array([ys[i] for i in indices]),
                    )
                    correlation = (
                        float(np.corrcoef(a, b)[0, 1])
                        if len(a) > 1 and a.std() > 0 and b.std() > 0
                        else None
                    )
                    details["panels"][-1].update(n=len(indices), pearson=correlation)
            if sizes is not None:
                details["bubble"] = dict(
                    encoding=spec.bubble_encoding,
                    maximum=max(sizes),
                    maximum_marker_area=400,
                    formula="s=400*v/max"
                    if spec.bubble_encoding == "area"
                    else "s=400*(v/max)^2",
                    zero_excluded=sum(v == 0 for v in sizes),
                    legend_values=[max(sizes) / 4, max(sizes) / 2, max(sizes)],
                )
            if spec.kind == "conditional":
                warnings.append(
                    "Pooled ve grup içi ilişki farklı olabilir (Simpson); koşullama nedensellik kanıtı değildir."
                )
    details.update(included_n=len(included), excluded_rows=used - len(included))
    if len(details["panels"]) > 1:
        warnings.append(
            f"Facet/panel eksenleri: {spec.facet_scale}; pair eksenleri seçili değişkene göre; diagonal count ayrı ölçek."
        )
    control.check()


ADVANCED_KINDS = (
    "joint",
    "candlestick",
    "ohlc",
    "kama",
    "gantt",
    "spiral",
    "stream",
    "dot-shape",
    "parallel-sets",
    "venn",
    "arc",
    "chord",
)


def ordered_axis(values, column, used):
    """Sıralı sayısal koordinat; tarihler gün cinsine çevrilir, string parse edilmez."""
    coords, labels_out = [], []
    for value in values[column][:used]:
        if isinstance(value, datetime):
            coords.append(value.timestamp() / 86400)
            labels_out.append(str(value))
        elif isinstance(value, date):
            coords.append(float(value.toordinal()))
            labels_out.append(str(value))
        elif (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        ):
            coords.append(float(value))
            labels_out.append(str(value))
        else:
            raise ProjectError("Zaman ekseni sayı veya Date/Datetime olmalı.")
    return coords, labels_out


def price_candles(spec, values, numbers, add, used, details, warnings, control):
    """Mum / OHLC / kama: açılış, yüksek, düşük, kapanış sözleşmesi."""
    open_c, high_c, low_c, close_c = spec.columns
    o = numbers(open_c)
    h = numbers(high_c)
    low = numbers(low_c)
    c = numbers(close_c)
    if any(v is None for v in o + h + low + c):
        raise ProjectError(
            "Mum/OHLC/kama dört sütunun tamamı sonlu olmalı; eksik gözlem sessizce atlanmaz."
        )
    for i in range(used):
        if h[i] < max(o[i], c[i]) or low[i] > min(o[i], c[i]) or low[i] > h[i]:
            raise ProjectError(
                "Yüksek değer açılış/kapanıştan küçük, düşük değer yüksekten büyük olamaz."
            )
    pid = new_panel(details, "Açılış–kapanış", spec.x, spec.y)
    if spec.x:
        coords, coord_labels = ordered_axis(values, spec.x, used)
    else:
        coords = [float(i) for i in range(used)]
        coord_labels = [str(i) for i in range(used)]
    for i in range(used):
        add(
            coords[i],
            c[i],
            [i],
            panel=pid,
            label=coord_labels[i],
            open=o[i],
            high=h[i],
            low=low[i],
            close=c[i],
            direction=1 if c[i] >= o[i] else -1,
        )
    details["price"] = dict(
        count=used,
        columns=dict(open=open_c, high=high_c, low=low_c, close=close_c),
        axis="close; high/low fitiller aynı eksende",
        rule="high>=max(open,close); low<=min(open,close)",
        ordering="source row order; X sütunu verilirse onun artan sırası",
    )
    return range(used)


def joint_plot(spec, values, numbers, add, used, details, warnings, control):
    """Joint plot: saçılım ve iki kenar histogramı."""
    xs = numbers(spec.x)
    ys = numbers(spec.y)
    valid = [i for i in range(used) if xs[i] is not None and ys[i] is not None]
    if not valid:
        raise ProjectError("Joint plot için ortak sonlu gözlem yok.")
    if len(valid) > spec.point_limit:
        take = spec.point_limit
        valid = [valid[i * len(valid) // take] for i in range(take)]
        warnings.append(
            f"Joint {take}/{len(valid)} sonlu kayıt; dışarıda {len(valid) - take}. "
            "Sistematik seçim temsil garantisi değildir."
        )
    marginal_x = new_panel(details, "X dağılımı", spec.x, spec.y, kind="marginal-x")
    centre = new_panel(details, "İlişki", spec.x, spec.y, kind="joint")
    marginal_y = new_panel(details, "Y dağılımı", spec.x, spec.y, kind="marginal-y")
    group = labels(values[spec.group]) if spec.group else [""] * used
    for i in valid:
        add(xs[i], ys[i], [i], panel=centre, group=group[i])
    for i in valid:
        add(xs[i], 0, [i], panel=marginal_x, group=group[i])
        add(ys[i], 0, [i], panel=marginal_y, group=group[i])
    details["joint"] = dict(
        valid_pairs=len(valid),
        excluded_rows=used - len(valid),
        marginals="same bin rule as the histogram; per-panel counts",
        semantics="scatter plus marginal counts; panel axes are independent",
    )
    return valid


def gantt_chart(spec, values, numbers, add, used, details, warnings, control):
    """Gantt: görev etiketi, başlangıç ve bitiş koordinatı."""
    task_labels = labels(values[spec.x])
    start_c, end_c = spec.columns
    starts, _ = ordered_axis(values, start_c, used)
    ends, _ = ordered_axis(values, end_c, used)
    for i in range(used):
        if ends[i] < starts[i]:
            raise ProjectError("Gantt bitiş koordinatı başlangıçtan önce olamaz.")
    order = list(dict.fromkeys(task_labels[i] for i in range(used)))
    if len(order) > 60:
        raise ProjectError("Gantt en fazla 60 görev.")
    buckets = defaultdict(list)
    for i in range(used):
        buckets[task_labels[i]].append(i)
    pid = new_panel(details, "Görevler", spec.x, "")
    for k, task in enumerate(order):
        members = buckets[task]
        left = min(starts[i] for i in members)
        right = max(ends[i] for i in members)
        add(
            k,
            right - left,
            members,
            panel=pid,
            label=task,
            left=left,
            right=right,
            start=left,
            end=right,
        )
    temporal = isinstance(values[start_c][0], (date, datetime))
    details["gantt"] = dict(
        tasks=len(order),
        columns=dict(start=start_c, end=end_c),
        unit="day" if temporal else "coordinate unit",
        semantics="task bar spans the earliest start to the latest end of its rows",
    )
    return range(used)


def spiral_chart(spec, values, numbers, add, used, details, warnings, control):
    """Sarmal çizim: sıralı gözlemler değerleriyle uyumlu spiral koordinata taşınır."""
    coords, coord_labels = ordered_axis(values, spec.x, used)
    measure = numbers(spec.y)
    rows = [(coords[i], measure[i], i) for i in range(used) if measure[i] is not None]
    if len(rows) < 2:
        raise ProjectError("Sarmal çizim en az 2 sonlu gözlem ister.")
    if len(rows) > 400:
        raise ProjectError("Sarmal çizim en fazla 400 gözlem.")
    rows.sort(key=lambda row: row[0])
    magnitudes = [row[1] for row in rows]
    low, high = min(magnitudes), max(magnitudes)
    span = (high - low) or 1.0
    turns = 2.0
    pid = new_panel(details, "Sarmal", spec.x, spec.y)
    for k, (coord, value, i) in enumerate(rows):
        theta = 2 * math.pi * turns * k / len(rows)
        radius = 0.15 + 0.85 * (value - low) / span
        add(
            0.5 + radius * math.cos(theta) * 0.45,
            0.5 + radius * math.sin(theta) * 0.45,
            [i],
            panel=pid,
            label=coord_labels[i],
            original_x=coord,
            original_value=value,
            order=k,
        )
    details["spiral"] = dict(
        points=len(rows),
        turns=turns,
        radius_rule="radius proportional to the normalized value; 0.15–1.0",
        ordering="ascending X; spiral position is a display coordinate, not a measurement",
    )
    return [row[2] for row in rows]


def stream_graph(spec, values, numbers, add, used, details, warnings, control):
    """Akım: merkezlenmiş yığılmış alan; her seri kendi katkısıyla akar."""
    coords, coord_labels = ordered_axis(values, spec.x, used)
    group = labels(values[spec.group])
    measure = numbers(spec.y)
    cells = defaultdict(list)
    for i in range(used):
        if measure[i] is None:
            continue
        cells[coords[i], group[i]].append(i)
    if not cells:
        raise ProjectError("Akım grafiği için sonlu ölçüm yok.")
    order = sorted({coord for coord, _ in cells})
    series_order = list(dict.fromkeys(series for _, series in cells))
    if len(order) < 2 or len(series_order) < 2:
        raise ProjectError("Akım grafiği en az 2 zaman noktası ve2 seri ister.")
    if len(order) > 400:
        raise ProjectError("Akım grafiği en fazla 400 zaman noktası.")
    amounts = {}
    for (coord, series), members in cells.items():
        amounts[coord, series] = math.fsum(measure[i] for i in members)
    totals = {
        coord: math.fsum(amounts.get((coord, s), 0.0) for s in series_order)
        for coord in order
    }
    index_of = {coord: k for k, coord in enumerate(order)}
    pid = new_panel(details, "Akım", spec.x, spec.y)
    for coord in order:
        cursor = 0.0
        for series in series_order:
            value = amounts.get((coord, series), 0.0)
            bottom = cursor - totals[coord] / 2
            members = cells.get((coord, series), [])
            if members:
                add(
                    coord,
                    bottom + value,
                    members,
                    panel=pid,
                    label=coord_labels[index_of[coord]],
                    group=series,
                    bottom=bottom,
                    top=bottom + value,
                    value=value,
                )
            cursor += value
    details["stream"] = dict(
        series_order=series_order,
        points=len(order),
        baseline="centered: each X stack is centered on zero; no negative values implied",
        semantics="series totals per X; the band thickness is that series' own value",
    )
    return sorted({i for members in cells.values() for i in members})


def dot_shape(spec, values, numbers, add, used, details, warnings, control):
    """Nokta ve şekil: konum, işaret şekli ve boyut ayrı kodlamalar."""
    xs = numbers(spec.x)
    ys = numbers(spec.y)
    sizes = numbers(spec.size) if spec.size else None
    if sizes is not None and any(v is None or v < 0 for v in sizes):
        raise ProjectError("Nokta ve şekil boyutu eksik/negatif olamaz.")
    group = labels(values[spec.group]) if spec.group else [""] * used
    eligible = [
        i
        for i in range(used)
        if xs[i] is not None
        and ys[i] is not None
        and (sizes is None or sizes[i] is not None)
    ]
    if not eligible:
        raise ProjectError("Nokta ve şekil için sonlu gözlem yok.")
    if len(eligible) > spec.point_limit:
        take = spec.point_limit
        eligible = [eligible[i * len(eligible) // take] for i in range(take)]
    peak = max((sizes[i] for i in eligible), default=0) or 1
    pid = new_panel(details, "Nokta ve şekil", spec.x, spec.y)
    for i in eligible:
        extras = dict(group=group[i], shape=group[i], panel=pid)
        if sizes is not None:
            extras.update(size_value=sizes[i], marker_area=120 * (sizes[i] / peak))
        add(xs[i], ys[i], [i], **extras)
    details["dot_shape"] = dict(
        shapes=list(dict.fromkeys(group[i] for i in eligible)),
        size_column=spec.size,
        maximum=peak,
        formula="s=120*v/max" if sizes is not None else "fixed marker size",
        encoding="position=x/y; marker shape=category; marker area=size measurement",
    )
    return eligible


def parallel_sets(spec, values, numbers, add, used, details, warnings, control):
    """Paralel setler: kategorik eksenler arası akış bantları."""
    axes = list(spec.columns)
    if len(axes) < 2:
        raise ProjectError("Paralel setler en az 2 kategorik sütun ister.")
    axis_labels = []
    per_axis = []
    for column in axes:
        raw = values[column]
        if any(v is None for v in raw):
            raise ProjectError("Paralel set ekseni eksik kategoriyi sessizce atmaz.")
        column_labels = labels(raw)
        categories = list(dict.fromkeys(column_labels))
        if len(categories) > 20:
            raise ProjectError("Paralel set ekseni en fazla 20 kategori.")
        per_axis.append(column_labels)
        axis_labels.append(
            dict(column=column, categories=categories, count=len(categories))
        )
    pid = new_panel(details, "Paralel setler", "", "")
    for k in range(len(axes) - 1):
        buckets = defaultdict(list)
        for i in range(used):
            buckets[per_axis[k][i], per_axis[k + 1][i]].append(i)
        for (a, b), members in sorted(buckets.items()):
            add(
                k,
                0,
                members,
                panel=pid,
                label=a + " → " + b,
                group=a,
                source=a,
                target=b,
                value=len(members),
                source_axis=k,
                target_axis=k + 1,
            )
    details["parallel_sets"] = dict(
        axes=axis_labels,
        semantics="ribbon width is the number of rows sharing the adjacent category pair",
    )
    return range(used)


def venn(spec, values, numbers, add, used, details, warnings, control):
    """Venn: 2 veya3 küme için bölge sayıları."""
    sets = list(spec.columns)
    if len(sets) not in (2, 3):
        raise ProjectError("Venn 2–3 küme üyelik sütunu ister.")
    flags = []
    for column in sets:
        column_flags = []
        for value in values[column]:
            if value is None:
                raise ProjectError("Venn üyelik sütunu eksik olamaz.")
            if isinstance(value, bool):
                column_flags.append(1 if value else 0)
            elif isinstance(value, (int, float)) and value in (0, 1):
                column_flags.append(int(value))
            else:
                raise ProjectError("Venn üyelik sütunu 0/1 veya doğru/yanlış olmalı.")
        flags.append(column_flags)
    buckets = defaultdict(list)
    for i in range(used):
        buckets[tuple(flag[i] for flag in flags)].append(i)
    pid = new_panel(details, "Venn", "", "")
    regions = []
    included = set()
    for combo, members in sorted(buckets.items()):
        if not any(combo):
            continue
        included.update(members)
        label = " ∩ ".join(
            "Küme " + str(index + 1) for index, bit in enumerate(combo) if bit
        )
        point_id = add(
            len(regions),
            len(members),
            members,
            panel=pid,
            label=label,
            value=len(members),
            membership=list(combo),
        )
        regions.append(
            dict(
                count=len(members),
                membership=list(combo),
                point_id=point_id,
                label=label,
            )
        )
    if not regions:
        raise ProjectError("Venn için hiçbir küme üyeliği bulunamadı.")
    details["venn"] = dict(
        sets=sets,
        regions=regions,
        semantics="membership flags per row; a row in no set is excluded",
        excluded_rows=sum(
            len(members) for combo, members in buckets.items() if not any(combo)
        ),
    )
    return sorted(included)


def graph_edges(spec, values, numbers, used):
    """Ortak kenar listesi: kaynak/hedef düğüm ve ağırlık."""
    sources = labels(values[spec.x])
    targets = labels(values[spec.target])
    weights = numbers(spec.y) if spec.y else None
    if weights is not None and any(v is None or v < 0 for v in weights):
        raise ProjectError("Ark/akor ağırlığı eksik veya negatif olamaz.")
    edges = defaultdict(list)
    for i in range(used):
        edges[sources[i], targets[i]].append(i)
    nodes = list(dict.fromkeys(sources + targets))
    if len(nodes) > 40:
        raise ProjectError("Ark/akor en fazla 40 düğüm ister.")
    if len(edges) > 200:
        raise ProjectError("Ark/akor en fazla 200 kenar ister.")
    if not edges:
        raise ProjectError("Ark/akor için kenar bulunamadı.")
    return nodes, edges, weights


def arc_diagram(spec, values, numbers, add, used, details, warnings, control):
    """Ark diyagramı: düğümler bir çizgi üzerinde, kenarlar yay olarak."""
    nodes, edges, weights = graph_edges(spec, values, numbers, used)
    positions = {node: index for index, node in enumerate(nodes)}
    pid = new_panel(details, "Ark", spec.x, spec.target)
    for (source, target), members in sorted(edges.items()):
        value = (
            math.fsum(weights[i] for i in members)
            if weights is not None
            else len(members)
        )
        add(
            (positions[source] + positions[target]) / 2,
            0,
            members,
            panel=pid,
            label=source + " → " + target,
            source=source,
            target=target,
            value=value,
            source_pos=positions[source],
            target_pos=positions[target],
        )
    details["arc"] = dict(
        nodes=nodes,
        node_count=len(nodes),
        edges=len(edges),
        positions=positions,
        semantics="node order follows first appearance; edge weight is the aggregated magnitude",
    )
    return range(used)


def chord_diagram(spec, values, numbers, add, used, details, warnings, control):
    """Akor diyagramı: düğümler çemberde, kenarlar şerit olarak."""
    nodes, edges, weights = graph_edges(spec, values, numbers, used)
    incident = defaultdict(float)
    edge_values = {}
    for (source, target), members in sorted(edges.items()):
        value = (
            math.fsum(weights[i] for i in members)
            if weights is not None
            else len(members)
        )
        edge_values[source, target] = value
        incident[source] += value
        incident[target] += value
    total = math.fsum(incident.values())
    if total <= 0:
        raise ProjectError("Akor diyagramı pozitif kenar toplamı ister.")
    angles, cursor = {}, 0.0
    for node in nodes:
        span = 360 * incident[node] / total
        angles[node] = (cursor, cursor + span)
        cursor += span
    pid = new_panel(details, "Akor", spec.x, spec.target)
    for (source, target), members in sorted(edges.items()):
        value = edge_values[source, target]
        add(
            (angles[source][0] + angles[target][0]) / 2,
            0,
            members,
            panel=pid,
            label=source + " → " + target,
            source=source,
            target=target,
            value=value,
            source_angles=angles[source],
            target_angles=angles[target],
        )
    details["chord"] = dict(
        nodes=nodes,
        edges=len(edges),
        angles={k: list(v) for k, v in angles.items()},
        incident=dict(incident),
        total=total,
        semantics="arc length is proportional to the incident weight; ribbons are the edges",
    )
    return range(used)


def advanced(spec, values, numbers, add, used, details, warnings, control):
    """Faz H ilişki, zaman, hiyerarşi ve ağ grafiklerini hesaplar."""
    kind = spec.kind
    if kind in ("candlestick", "ohlc", "kama"):
        included = price_candles(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "joint":
        included = joint_plot(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "gantt":
        included = gantt_chart(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "spiral":
        included = spiral_chart(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "stream":
        included = stream_graph(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "dot-shape":
        included = dot_shape(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "parallel-sets":
        included = parallel_sets(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "venn":
        included = venn(spec, values, numbers, add, used, details, warnings, control)
    elif kind == "arc":
        included = arc_diagram(
            spec, values, numbers, add, used, details, warnings, control
        )
    elif kind == "chord":
        included = chord_diagram(
            spec, values, numbers, add, used, details, warnings, control
        )
    else:
        raise ProjectError("Desteklenmeyen Faz H grafiği: " + kind)
    details["included_indices"] = sorted(included)
    return included


def new_panel(details, title, xcol, ycol, **extra):
    index = len(details["panels"])
    details["panels"].append(
        dict(index=index, title=title, xcol=xcol, ycol=ycol, **extra)
    )
    return index

"""Offline map calculation with immutable glyph membership and explicit denominators."""

import numpy as np

from veri_ufku.addons.lazy import lazy
from veri_ufku.charts.contracts import KIND_NAMES
from veri_ufku.geo import CHART_SCHEMAS as SCHEMAS
from veri_ufku.geo.core import crs, geographic_check, geometries, inspect, metric
from veri_ufku.geo.operations import metadata
from veri_ufku.storage.project_model import ProjectError

shapely = lazy("shapely")

KINDS = (
    "map-point",
    "map-choropleth",
    "map-density",
    "map-raster",
    "map-connection",
    "map-flow",
)
# Sonuçta saklanan ölçüm anlamının grafikte görünen adı.
VALUE_NAMES = {
    "count": "sayı",
    "rate": "oran",
    "count/m²": "metrekareye düşen nokta",
    "sum": "toplam",
    "mean": "ortalama",
    "median": "medyan",
    "min": "en küçük",
    "max": "en büyük",
    "raw count": "değer",
}


def world_choropleth(spec, values, numbers, add, used, details, control):
    """Ülke adı sütunundan paketli dünya sınırlarıyla koropleti kurar (sayım veya toplam)."""
    from veri_ufku.geo import world

    items, source = world.countries()
    iso3, unmatched = world.match(values[spec.x])
    measure = numbers(spec.geo_measure) if spec.geo_measure else None
    rows = {}
    skipped = 0
    for i, code in enumerate(iso3):
        control.check()
        if code is None:
            continue
        if measure is not None and measure[i] is None:
            skipped += 1
            continue
        if measure is not None and not np.isfinite(measure[i]):
            raise ProjectError("Ölçüm sütunundaki değerler sayı olmalı.")
        if measure is not None and spec.geo_aggregate == "sum" and measure[i] < 0:
            raise ProjectError(
                "Toplam negatif değerlerde anlamsızdır; ortalama/medyan/en küçük/en büyük seç."
            )
        rows.setdefault(code, []).append(i)
    if not rows:
        raise ProjectError(
            "Hiçbir ülke adı eşleşmedi; ülke sütununu veya yazımı (Temizle sayfasında “Kategorileri birleştir”) gözden geçir."
        )
    reducers = dict(
        sum=lambda a: float(sum(a)),
        mean=lambda a: float(np.mean(a)),
        median=lambda a: float(np.median(a)),
        min=lambda a: float(min(a)),
        max=lambda a: float(max(a)),
    )
    empty = 0.0 if spec.geo_aggregate == "sum" or measure is None else None
    vals = []
    for c in items:
        idx = rows.get(c["iso3"], [])
        if measure is None:
            vals.append(float(len(idx)))
        elif idx:
            vals.append(reducers[spec.geo_aggregate]([measure[i] for i in idx]))
        else:
            vals.append(empty)
    present = [v for v in vals if v is not None]
    if spec.geo_classification == "manual":
        edges = list(spec.geo_thresholds)
    elif spec.geo_classification == "quantile":
        positive = [v for v in present if v > 0] if empty == 0.0 else present
        edges = np.unique(
            np.quantile(positive, np.linspace(0, 1, spec.bins + 1)[1:-1])
        ).tolist()
    else:
        edges = (
            np.linspace(min(present), max(present), spec.bins + 1)[1:-1].tolist()
            if min(present) != max(present)
            else []
        )
    for c, v in zip(items, vals):
        g = shapely.from_wkt(c["wkt"])
        center = g.representative_point()
        add(
            center.x,
            center.y,
            rows.get(c["iso3"], []),
            z=v,
            geometry=c["wkt"],
            category=-1 if v is None else int(np.searchsorted(edges, v, side="right")),
            label=c["name"],
            iso3=c["iso3"],
        )
    matched_rows = sum(len(r) for r in rows.values())
    details["world"] = dict(
        source=source["source"],
        scale=source["scale"],
        matched_countries=len(rows),
        matched_rows=matched_rows,
        unmatched=dict(sorted(unmatched.items(), key=lambda kv: -kv[1])[:50]),
        unmatched_rows=sum(unmatched.values()),
        excluded_missing_measure=skipped,
        aggregate=spec.geo_aggregate if measure is not None else "count",
        zero_policy="Sayım/toplamda verisi olmayan ülkeler 0 sayılır; ortalama, medyan, en küçük, en büyük seçilirse gri 'veri yok' çizilir; eşleşmeyen değerler haritaya girmez, burada listelenir.",
    )
    return edges


def calculate(request, spec, values, numbers, add, used, details, control):
    meta = metadata(request)
    if spec.geo_world:
        edges = world_choropleth(spec, values, numbers, add, used, details, control)
        details["geospatial"] = dict(
            mode="choropleth",
            crs="OGC:CRS84",
            classification=spec.geo_classification,
            thresholds=edges,
            threshold_policy="left inclusive, value == threshold enters next class; quantile ties collapse classes",
            value_semantics="count" if not spec.geo_measure else spec.geo_aggregate,
            normalization="ham sayım/özet; nüfus veya alan etkisi düzeltilmedi. Çok yıllı veride yıl süzgeci ya da yıl başına özet seçin.",
            MAUP="Ülke sınırları ve sınıf eşikleri yorumu değiştirir.",
            input_schema=SCHEMAS[spec.kind],
            offline=True,
            basemap="none; paketli ülke sınırları",
            tiles="disabled; no network on calculate/reopen",
            included_n=used,
            attribution=details["world"]["source"],
        )
        return
    system = spec.geo_crs or meta.get("crs")
    if not system:
        raise ProjectError(
            "Verinin koordinat sistemi belli değil. Enlem ve boylam için “Enlem ve boylam (derece)”yi seç."
        )
    c = crs(system)
    if (
        meta.get("crs")
        and spec.geo_crs
        and not c.equals(crs(meta["crs"]), ignore_axis_order=True)
    ):
        raise ProjectError(
            "Seçtiğin koordinat sistemi verininkinden farklı. “Verinin kendi sistemi”ni seç ya da Temizle sayfasında veriyi çevir."
        )
    if spec.kind == "map-raster":
        if not meta.get("raster") or not meta.get("window"):
            raise ProjectError(
                "Bu harita yalnız GeoTIFF dosyasından aktarılan görüntüleri çizer."
            )
        if used > 65536:
            raise ProjectError(
                "Görüntü en çok 65.536 hücre çizer. Daha küçük bir bölge aktar."
            )
        columns = {column["id"]: column["name"] for column in request["columns"]}
        if (
            spec.geometry
            or columns.get(spec.x) != "x"
            or columns.get(spec.y) != "y"
            or columns.get(spec.geo_measure) != "value"
        ):
            raise ProjectError(
                "Raster (görüntü) haritasında yatay eksene “x”, dikey eksene “y”, ölçüme “value” sütununu seç."
            )
        x, y, z = numbers(spec.x), numbers(spec.y), numbers(spec.geo_measure)
        for i in range(used):
            if x[i] is None or y[i] is None:
                raise ProjectError(
                    "Bazı satırlarda koordinat eksik. Dosyayı yeniden aktar."
                )
            if z[i] is not None:
                add(x[i], y[i], [i], z=z[i], label="pixel")
        details["geospatial"] = dict(
            meta,
            mode="raster",
            nodata_count=sum(v is None for v in z),
            scope="selected captured window; no interpolation",
            input_schema=SCHEMAS[spec.kind],
            offline=True,
            attribution=request.get("format_metadata", {})
            .get("connector", {})
            .get("spec", {})
            .get("attribution"),
            cache_policy=request.get("format_metadata", {})
            .get("connector", {})
            .get("spec", {})
            .get("cache_policy"),
        )
        return
    if spec.kind in ("map-connection", "map-flow"):
        connection(
            request, spec, values, numbers, add, used, details, control, system, c
        )
        return
    if used > 10000:
        raise ProjectError("Harita en çok 10.000 satır çizer. Veriyi daralt.")
    if spec.geometry:
        gs = geometries(values[spec.geometry])
    else:
        x, y = numbers(spec.x), numbers(spec.y)
        if any(v is None for v in x + y):
            raise ProjectError(
                "Bazı satırlarda koordinat eksik. Önce boş satırları temizle."
            )
        gs = [shapely.Point(a, b) for a, b in zip(x, y)]
    geographic_check(gs, c)
    info = inspect([g.wkt for g in gs], system)
    if spec.kind == "map-density":
        if any(g.geom_type != "Point" for g in gs):
            raise ProjectError("Yoğunluk haritası yalnız noktalarla çizilir.")
        metric(gs, c)
        x = np.array([g.x for g in gs])
        y = np.array([g.y for g in gs])
        hist, xe, ye = np.histogram2d(x, y, bins=spec.grid_bins)
        xi = np.clip(np.searchsorted(xe, x, side="right") - 1, 0, len(xe) - 2)
        yi = np.clip(np.searchsorted(ye, y, side="right") - 1, 0, len(ye) - 2)
        for a, b in zip(*np.nonzero(hist)):
            members = np.flatnonzero((xi == a) & (yi == b)).tolist()
            area = (xe[a + 1] - xe[a]) * (ye[b + 1] - ye[b])
            v = float(
                hist[a, b] / area if spec.geo_measure_mode == "rate" else hist[a, b]
            )
            add(
                float((xe[a] + xe[a + 1]) / 2),
                float((ye[b] + ye[b + 1]) / 2),
                members,
                z=v,
                rect=[
                    float(xe[a]),
                    float(ye[b]),
                    float(xe[a + 1] - xe[a]),
                    float(ye[b + 1] - ye[b]),
                ],
                label="density cell",
            )
        info.update(
            mode="density",
            thresholds=[],
            x_edges=xe.tolist(),
            y_edges=ye.tolist(),
            value_semantics="count/m²" if spec.geo_measure_mode == "rate" else "count",
            unit="m",
            aggregation="histogram2d; all memberships; not KDE",
        )
    elif spec.kind == "map-choropleth":
        if any(g.geom_type not in ("Polygon", "MultiPolygon") for g in gs):
            raise ProjectError(
                "Bölge haritası alan şekilleri ister; bu sütunda nokta ya da çizgi var."
            )
        vals = numbers(spec.geo_measure)
        if any(v is None or v < 0 for v in vals):
            raise ProjectError(
                "Bölge haritasındaki ölçüm boş ya da eksi olamaz. Önce boş satırları temizle."
            )
        if spec.geo_measure_mode == "rate":
            den = numbers(spec.geo_denominator)
            if any(v is None or v <= 0 for v in den):
                raise ProjectError(
                    "Bölünecek sütundaki değerlerin hepsi pozitif olmalı."
                )
            vals = [a / b for a, b in zip(vals, den)]
            info["denominator_column"] = spec.geo_denominator
        if spec.geo_classification == "manual":
            edges = list(spec.geo_thresholds)
        elif spec.geo_classification == "quantile":
            edges = np.unique(
                np.quantile(vals, np.linspace(0, 1, spec.bins + 1)[1:-1])
            ).tolist()
        else:
            edges = (
                np.linspace(min(vals), max(vals), spec.bins + 1)[1:-1].tolist()
                if min(vals) != max(vals)
                else []
            )
        for i, (g, v) in enumerate(zip(gs, vals)):
            center = g.representative_point()
            add(
                center.x,
                center.y,
                [i],
                z=float(v),
                geometry=g.wkt,
                category=-1
                if v is None
                else int(np.searchsorted(edges, v, side="right")),
                label=str(i),
            )
        info.update(
            mode="choropleth",
            classification=spec.geo_classification,
            thresholds=edges,
            threshold_policy="left inclusive, value == threshold enters next class; quantile ties collapse classes",
            value_semantics=spec.geo_measure_mode,
            normalization="feature numerator/denominator"
            if spec.geo_measure_mode == "rate"
            else "raw count; population/area exposure not adjusted",
            MAUP="Aggregation boundaries and class thresholds change interpretation.",
        )
    else:
        if any(g.geom_type != "Point" for g in gs):
            raise ProjectError(
                "Nokta haritası nokta ister; bu sütunda alan ya da çizgi var."
            )
        for i, g in enumerate(gs):
            add(g.x, g.y, [i], geometry=g.wkt, label=str(i))
        info.update(mode="point", value_semantics="one point per source occurrence")
    info["attribution"] = (
        request.get("format_metadata", {})
        .get("connector", {})
        .get("spec", {})
        .get("attribution")
    )
    info.update(
        input_schema=SCHEMAS[spec.kind],
        offline=True,
        basemap="none; local coordinate map",
        tiles="disabled; no network on calculate/reopen",
        included_n=used,
    )
    details["geospatial"] = info


def draw(result, spec, fig, palette):
    from matplotlib import colormaps, colors
    from matplotlib.patches import PathPatch, Rectangle
    from matplotlib.path import Path

    ax = fig.add_subplot(111)
    point_axes = {}
    points = result["points"]
    geo = result["details"]["geospatial"]
    cmap = colormaps["Greys" if spec.palette == "grayscale" else "viridis"]
    z = [p["z"] for p in points if p.get("z") is not None]
    norm = (
        colors.Normalize(min(z), max(z) if max(z) != min(z) else min(z) + 1)
        if z
        else None
    )
    if geo["mode"] == "choropleth":
        n = len(geo["thresholds"]) + 1
        for p in points:
            g = shapely.from_wkt(p["geometry"])
            for part in shapely.get_parts(g):
                verts = []
                codes = []
                # Orient holes opposite exterior for the nonzero fill rule.
                part = shapely.orient_polygons(part, exterior_cw=False)
                for ring in [part.exterior, *part.interiors]:
                    coordinates = list(ring.coords)
                    verts += coordinates
                    codes += (
                        [Path.MOVETO]
                        + [Path.LINETO] * (len(coordinates) - 2)
                        + [Path.CLOSEPOLY]
                    )
                ax.add_patch(
                    PathPatch(
                        Path(verts, codes),
                        facecolor="#D9D9D9"
                        if p["category"] < 0
                        else cmap((p["category"] + 0.5) / n),
                        edgecolor="black",
                        linewidth=0.5,
                    )
                )
            point_axes[p["point_id"]] = ax
        from matplotlib.patches import Patch

        edges = geo["thresholds"]
        labels = (
            [f"< {edges[0]:g}" if edges else "all values"]
            + [f"[{edges[i]:g}, {edges[i + 1]:g})" for i in range(len(edges) - 1)]
            + ([f"≥ {edges[-1]:g}"] if edges else [])
        )
        handles = [
            Patch(facecolor=cmap((i + 0.5) / n), label=label)
            for i, label in enumerate(labels)
        ]
        if any(p["category"] < 0 for p in points):
            handles.append(Patch(facecolor="#D9D9D9", label="veri yok"))
        ax.legend(
            handles=handles,
            title=VALUE_NAMES.get(geo["value_semantics"], geo["value_semantics"]),
        )
    elif geo["mode"] == "density":
        for p in points:
            ax.add_patch(
                Rectangle(
                    p["rect"][:2],
                    p["rect"][2],
                    p["rect"][3],
                    facecolor=cmap(norm(p["z"])),
                )
            )
            point_axes[p["point_id"]] = ax
    elif geo["mode"] == "raster":
        a, b, c, d, e, f, *_ = geo["transform"]
        if abs(b) > 1e-12 or abs(d) > 1e-12:
            raise ProjectError(
                "Bu görüntü eğik duruyor; döndürülmüş görüntüler çizilmez."
            )
        col, row, width, height = geo["window"]
        grid = np.ma.masked_all((height, width), dtype=float)
        for p in points:
            ci = int(round((p["x"] - c) / a - 0.5)) - col
            ri = int(round((p["y"] - f) / e - 0.5)) - row
            if not (0 <= ci < width and 0 <= ri < height):
                raise ProjectError(
                    "Görüntünün hücreleri dosya bilgisiyle uyuşmuyor. Dosyayı yeniden aktar."
                )
            grid[ri, ci] = p["z"]
            point_axes[p["point_id"]] = ax
        left = c + a * col
        right = left + a * width
        top = f + e * row
        bottom = top + e * height
        ax.imshow(
            grid,
            extent=[left, right, bottom, top],
            origin="upper",
            cmap=cmap,
            norm=norm,
            interpolation="nearest",
        )

    elif geo["mode"] in ("connection", "flow"):
        peak = geo.get("maximum_magnitude") or 1
        for p in points:
            width = (
                0.4 + 3.6 * p.get("magnitude", 1) / peak
                if geo["mode"] == "flow"
                else 0.9
            )
            ax.plot(
                [p["x"], p["target_x"]],
                [p["y"], p["target_y"]],
                color=palette[0],
                linewidth=width,
                alpha=0.75,
                zorder=2,
            )
            ax.scatter([p["x"]], [p["y"]], s=16, color=palette[1], zorder=3)
            ax.scatter(
                [p["target_x"]], [p["target_y"]], s=16, color=palette[2], zorder=3
            )
            point_axes[p["point_id"]] = ax

    else:
        ax.scatter(
            [p["x"] for p in points], [p["y"] for p in points], s=24, color=palette[0]
        )
        point_axes = {p["point_id"]: ax for p in points}
    if norm is not None and geo["mode"] != "choropleth":
        from matplotlib.cm import ScalarMappable

        fig.colorbar(
            ScalarMappable(norm=norm, cmap=cmap),
            ax=ax,
            label=VALUE_NAMES.get(geo.get("value_semantics"), "değer"),
        )
    ax.autoscale_view()
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(spec.title or KIND_NAMES.get(spec.kind, spec.kind))
    system = crs(geo["crs"])
    unit = {"metre": "metre"}.get(system.axis_info[0].unit_name, "haritanın birimi")
    ax.set_xlabel("Boylam" if system.is_geographic else f"Doğu yönü ({unit})")
    ax.set_ylabel("Enlem" if system.is_geographic else f"Kuzey yönü ({unit})")
    return [ax], point_axes


def connection(request, spec, values, numbers, add, used, details, control, system, c):
    """Bağlantı ve akış haritası: kaynak/hedef koordinat çiftleri."""
    target_x, target_y = spec.columns[0], spec.columns[1]
    magnitude_column = spec.columns[2] if spec.kind == "map-flow" else ""
    xs = numbers(spec.x)
    ys = numbers(spec.y)
    tx = numbers(target_x)
    ty = numbers(target_y)
    magnitudes = numbers(magnitude_column) if magnitude_column else None
    if any(v is None for v in xs + ys + tx + ty):
        raise ProjectError(
            "Bazı satırlarda koordinat eksik. Önce boş satırları temizle."
        )
    if magnitudes is not None and any(v is None or v < 0 for v in magnitudes):
        raise ProjectError("Akış büyüklüğü boş ya da eksi olamaz.")
    sources = [shapely.Point(a, b) for a, b in zip(xs, ys)]
    targets = [shapely.Point(a, b) for a, b in zip(tx, ty)]
    geographic_check(sources, c)
    geographic_check(targets, c)
    info = inspect([g.wkt for g in sources + targets], system)
    peak = max(magnitudes) if magnitudes else 1
    for i in range(used):
        add(
            float(xs[i]),
            float(ys[i]),
            [i],
            target_x=float(tx[i]),
            target_y=float(ty[i]),
            value=float(magnitudes[i]) if magnitudes is not None else 1.0,
            magnitude=float(magnitudes[i]) if magnitudes is not None else 1.0,
            label=f"{xs[i]:g},{ys[i]:g} → {tx[i]:g},{ty[i]:g}",
        )
    info.update(
        mode="connection" if spec.kind == "map-connection" else "flow",
        thresholds=[],
        value_semantics="edge count" if magnitudes is None else "edge magnitude",
        normalization="none; one edge per source row",
        aggregation="none; source rows are kept one by one",
        columns=dict(
            source_x=spec.x,
            source_y=spec.y,
            target_x=target_x,
            target_y=target_y,
            magnitude=magnitude_column,
        ),
        maximum_magnitude=peak,
        input_schema=SCHEMAS[spec.kind],
        offline=True,
        basemap="none; local coordinate map",
        tiles="disabled; no network on calculate/reopen",
        included_n=used,
    )
    info["attribution"] = (
        request.get("format_metadata", {})
        .get("connector", {})
        .get("spec", {})
        .get("attribution")
    )
    details["geospatial"] = info

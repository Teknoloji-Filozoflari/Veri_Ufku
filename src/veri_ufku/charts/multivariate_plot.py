"""Static plots and exact per-panel device geometry for brushing."""

import math
from collections import defaultdict

import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Arc, Circle, PathPatch, Rectangle, Wedge
from matplotlib.path import Path

from veri_ufku.charts.contracts import AGGREGATION_NAMES, default_title

# Kendi eksen düzenini çizen türler.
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
HEATMAP_SCALES = {
    "raw": "özgün değer",
    "column-zscore": "her sütun kendi ortalamasına göre",
}


def draw(result, spec, fig, palette):
    if spec.kind == "joint":
        return draw_joint(result, spec, fig, palette)
    panels = result["details"]["panels"]
    points = result["points"]
    count = len(panels)
    columns = len(spec.columns) if spec.kind == "pair" else min(2, count)
    rows = math.ceil(count / columns)
    axes, point_axes = [], {}
    labels = result["column_labels"]
    for panel in panels:
        ax = fig.add_subplot(rows, columns, panel["index"] + 1)
        axes.append(ax)
        pp = [p for p in points if p["panel"] == panel["index"]]
        for p in pp:
            point_axes[p["point_id"]] = ax
        if spec.kind == "pair" and panel["row"] == panel["col"]:
            ax.bar(
                [p["x"] for p in pp],
                [p["y"] for p in pp],
                width=[p["right"] - p["left"] for p in pp],
                color=palette[0],
                alpha=0.7,
            )
        elif spec.kind in ("hexbin", "density-2d"):
            polygons = []
            for p in pp:
                if spec.kind == "hexbin":
                    # Voronoi hexagon of staggered lattice in x²+3y² metric.
                    vertices = [
                        (-0.5, -1 / 6),
                        (0, -1 / 3),
                        (0.5, -1 / 6),
                        (0.5, 1 / 6),
                        (0, 1 / 3),
                        (-0.5, 1 / 6),
                    ]
                    polygons.append(
                        [
                            (p["x"] + x * p["dx"], p["y"] + y * p["dy"])
                            for x, y in vertices
                        ]
                    )
                else:
                    polygons.append(
                        [
                            (p["left"], p["bottom"]),
                            (p["right"], p["bottom"]),
                            (p["right"], p["top"]),
                            (p["left"], p["top"]),
                        ]
                    )
            collection = PolyCollection(
                polygons,
                array=np.array([p["z"] for p in pp]),
                cmap="viridis",
                edgecolors="none",
            )
            ax.add_collection(collection)
            ax.autoscale_view()
            fig.colorbar(
                collection,
                ax=ax,
                label="Kayıt sayısı" if spec.kind == "hexbin" else "Yoğunluk",
            )
        elif spec.kind in ("grouped-heatmap", "clustered-heatmap"):
            h = result["details"]["heatmap"]
            matrix = np.full((len(h["row_labels"]), len(h["column_ids"])), np.nan)
            for p in pp:
                matrix[int(p["y"]), int(p["x"])] = p["z"]
            im = ax.imshow(matrix, aspect="auto", origin="lower", cmap="viridis")
            ax.set_xticks(
                range(matrix.shape[1]),
                [labels[c] for c in h["column_ids"]],
                rotation=35,
                ha="right",
            )
            ax.set_yticks(range(matrix.shape[0]), h["row_labels"])
            fig.colorbar(
                im,
                ax=ax,
                label=AGGREGATION_NAMES[spec.aggregation].capitalize()
                + " · "
                + HEATMAP_SCALES.get(h["scale"], h["scale"]),
            )
        elif spec.kind == "parallel":
            lines = defaultdict(list)
            for p in pp:
                lines[p["line"]].append(p)
            groups = result["details"]["group_order"]
            for line in lines.values():
                ax.plot(
                    [p["x"] for p in line],
                    [p["y"] for p in line],
                    alpha=0.4,
                    color=palette[groups.index(line[0]["group"]) % len(palette)],
                    marker=".",
                )
            ax.set_xticks(
                range(len(spec.columns)),
                [labels[c] for c in spec.columns],
                rotation=30,
                ha="right",
            )
            ax.set_ylim(-0.05, 1.05)
        elif spec.kind in ("candlestick", "ohlc", "kama"):
            draw_price(ax, pp, palette, spec.kind)
        elif spec.kind == "gantt":
            for p in pp:
                ax.barh(
                    p["x"],
                    p["right"] - p["left"],
                    left=p["left"],
                    height=0.6,
                    color=palette[0],
                )
            ax.set_yticks([p["x"] for p in pp], [p["label"] for p in pp])
        elif spec.kind == "spiral":
            ordered = sorted(pp, key=lambda p: p["order"])
            ax.plot(
                [p["x"] for p in ordered],
                [p["y"] for p in ordered],
                color=palette[0],
                marker="o",
                markersize=3,
                linewidth=1,
            )
            ax.set_aspect("equal")
        elif spec.kind == "stream":
            for j, g in enumerate(result["details"]["stream"]["series_order"]):
                ps = sorted(
                    [p for p in pp if p.get("group", "") == g], key=lambda p: p["x"]
                )
                if not ps:
                    continue
                ax.fill_between(
                    [p["x"] for p in ps],
                    [p["bottom"] for p in ps],
                    [p["top"] for p in ps],
                    color=palette[j % len(palette)],
                    label=g,
                    alpha=0.85,
                )
            ax.legend(fontsize=8)
        elif spec.kind == "dot-shape":
            shapes = ("o", "s", "^", "D", "v", "P", "X", "*")
            for j, g in enumerate(result["details"]["dot_shape"]["shapes"]):
                bucket = [p for p in pp if p.get("shape", "") == g]
                ax.scatter(
                    [p["x"] for p in bucket],
                    [p["y"] for p in bucket],
                    s=[p.get("marker_area", 40) for p in bucket],
                    marker=shapes[j % len(shapes)],
                    color=palette[j % len(palette)],
                    label=g,
                    alpha=0.8,
                )
            ax.legend(fontsize=7)
        elif spec.kind == "parallel-sets":
            draw_parallel_sets(ax, pp, result, palette)
        elif spec.kind == "venn":
            draw_venn(ax, pp, result, palette)
        elif spec.kind == "arc":
            draw_arc(ax, pp, result, palette)
        elif spec.kind == "chord":
            draw_chord(ax, pp, result, palette)
        else:
            for j, g in enumerate(result["details"]["group_order"]):
                bucket = [p for p in pp if p.get("group", "") == g]
                ax.scatter(
                    [p["x"] for p in bucket],
                    [p["y"] for p in bucket],
                    s=[p.get("marker_area", 12) for p in bucket],
                    alpha=0.6,
                    color=palette[j % len(palette)],
                    label=g or None,
                    marker=("o", "s", "^", "D")[j % 4],
                )
            if spec.legend and spec.group:
                ax.legend(fontsize=7)
            if spec.kind == "bubble":
                b = result["details"]["bubble"]
                handles = [
                    Line2D(
                        [],
                        [],
                        linestyle="",
                        marker="o",
                        color=palette[0],
                        markersize=math.sqrt(
                            400
                            * (
                                v / b["maximum"]
                                if b["encoding"] == "area"
                                else (v / b["maximum"]) ** 2
                            )
                        ),
                        label=f"{v:g}",
                    )
                    for v in b["legend_values"]
                ]
                ax.add_artist(
                    ax.legend(
                        handles=handles,
                        title="Balon boyutu: " + labels[spec.size],
                        loc="upper left",
                        fontsize=7,
                    )
                )
        title = panel["title"]
        if spec.kind == "conditional":
            strength = (
                "hesaplanamadı"
                if panel["pearson"] is None
                else f"{panel['pearson']:.2f}".replace(".", ",")
            )
            title += f" · {panel['n']} satır · r = {strength}"
        ax.set_title(title, fontsize=8)
    if spec.facet_scale == "shared" and spec.kind in ("facets", "conditional"):
        limits = [a.get_xlim() + a.get_ylim() for a in axes]
        xlim = (min(v[0] for v in limits), max(v[1] for v in limits))
        ylim = (min(v[2] for v in limits), max(v[3] for v in limits))
        for ax in axes:
            ax.set_xlim(xlim)
            ax.set_ylim(ylim)
    if spec.kind == "pair" and spec.facet_scale == "shared":
        for c in range(columns):
            selected = [a for i, a in enumerate(axes) if i % columns == c]
            limits = [a.get_xlim() for a in selected]
            for a in selected:
                a.set_xlim(min(v[0] for v in limits), max(v[1] for v in limits))
        for r in range(rows):
            selected = [
                a for i, a in enumerate(axes) if i // columns == r and i % columns != r
            ]
            if selected:
                limits = [a.get_ylim() for a in selected]
                for a in selected:
                    a.set_ylim(min(v[0] for v in limits), max(v[1] for v in limits))
    fig.subplots_adjust(wspace=0.5, hspace=0.7)
    return axes, point_axes


def finish(result, spec, axes, fig):
    labels = result["column_labels"]
    if spec.kind in ADVANCED_KINDS:
        _finish_advanced(result, spec, axes)
        fig.suptitle(
            spec.title or default_title(result, spec),
            fontfamily=spec.font,
            fontsize=spec.font_size + 2,
        )
        return
    for panel, ax in zip(result["details"]["panels"], axes):
        ax.set_xlabel(spec.xlabel or labels.get(panel["xcol"], "Seçili sütunlar"))
        ax.set_ylabel(
            spec.ylabel
            or (
                "Kendi aralığındaki yeri (0–1)"
                if spec.kind == "parallel"
                else "Kayıt sayısı"
                if spec.kind == "pair" and panel["row"] == panel["col"]
                else labels.get(panel["ycol"], "Grup")
            )
        )
        ax.tick_params(labelsize=7)
    fig.suptitle(
        spec.title or default_title(result, spec),
        fontfamily=spec.font,
        fontsize=spec.font_size + 2,
    )


def draw_price(ax, points, palette, kind):
    """Mum / OHLC / kama: gövde ve fitiller aynı eksende."""
    width = 0.6
    for p in points:
        x = p["x"]
        if kind == "ohlc":
            ax.vlines(x, p["low"], p["high"], color=palette[0], linewidth=1)
            ax.vlines(
                x - width / 2, p["open"], p["close"], color=palette[0], linewidth=2
            )
            ax.vlines(
                x + width / 2, p["open"], p["close"], color=palette[0], linewidth=2
            )
            continue
        ax.vlines(x, p["low"], p["high"], color=palette[0], linewidth=1)
        bottom = min(p["open"], p["close"])
        height = abs(p["close"] - p["open"])
        color = palette[2] if p["direction"] > 0 else palette[1]
        body = Rectangle(
            (x - width / 2, bottom),
            width,
            max(height, 1e-9),
            facecolor=color if kind == "candlestick" else "none",
            edgecolor=color,
            linewidth=1.2,
        )
        ax.add_patch(body)


def draw_parallel_sets(ax, points, result, palette):
    """Paralel setler: kategorik eksenler ve akış bantları."""
    info = result["details"]["parallel_sets"]
    axes_info = info["axes"]
    positions = []
    for k, axis_info in enumerate(axes_info):
        categories = axis_info["categories"]
        positions.append(
            {c: (i + 0.5) / len(categories) for i, c in enumerate(categories)}
        )
        ax.plot([k, k], [0, 1], color="#404040", linewidth=1)
        for c in categories:
            ax.text(
                k + 0.02,
                positions[k][c],
                c,
                fontsize=7,
                va="center",
                clip_on=True,
            )
    source_totals = defaultdict(float)
    for p in points:
        source_totals[p["source_axis"], p["source"]] += p["value"]
    for p in points:
        k = p["source_axis"]
        total = source_totals[k, p["source"]] or 1
        width = p["value"] / total * 0.9 / len(axes_info[k]["categories"])
        y0 = positions[k][p["source"]] - width / 2
        y1 = positions[k + 1][p["target"]] - width / 2
        vertices = [
            (k, y0),
            (k + 0.33, y0),
            (k + 0.66, y1),
            (k + 1, y1),
            (k + 1, y1 + width),
            (k + 0.66, y1 + width),
            (k + 0.33, y0 + width),
            (k, y0 + width),
            (k, y0),
        ]
        codes = [
            Path.MOVETO,
            Path.CURVE4,
            Path.CURVE4,
            Path.CURVE4,
            Path.LINETO,
            Path.CURVE4,
            Path.CURVE4,
            Path.CURVE4,
            Path.CLOSEPOLY,
        ]
        ax.add_patch(
            PathPatch(
                Path(vertices, codes),
                facecolor=palette[0],
                alpha=0.5,
                edgecolor="none",
            )
        )
    ax.set_xlim(-0.15, len(axes_info) - 0.85)
    ax.set_ylim(0, 1)
    ax.set_xticks(range(len(axes_info)))


def draw_venn(ax, points, result, palette):
    """Venn: kümeler ve bölge sayıları."""
    info = result["details"]["venn"]
    sets = info["sets"]
    names = [result["column_labels"].get(s, s) for s in sets]
    if len(sets) == 2:
        centers = [(-0.32, 0.0), (0.32, 0.0)]
        radius = 0.62
        region_positions = {
            "10": (-0.52, 0.0),
            "01": (0.52, 0.0),
            "11": (0.0, 0.0),
        }
    else:
        centers = [(0.0, 0.3), (-0.3, -0.22), (0.3, -0.22)]
        radius = 0.52
        region_positions = {
            "100": (0.0, 0.56),
            "010": (-0.54, -0.38),
            "001": (0.54, -0.38),
            "110": (-0.17, 0.1),
            "101": (0.17, 0.1),
            "011": (0.0, -0.42),
            "111": (0.0, 0.0),
        }
    for j, (cx, cy) in enumerate(centers):
        ax.add_patch(
            Circle(
                (cx, cy),
                radius,
                facecolor=palette[j % len(palette)],
                alpha=0.3,
                edgecolor=palette[j % len(palette)],
            )
        )
        ax.text(
            cx,
            cy + radius * 0.92,
            names[j],
            ha="center",
            va="bottom",
            fontsize=8,
        )
    for region in info["regions"]:
        key = "".join(str(bit) for bit in region["membership"])
        position = region_positions.get(key)
        if position:
            ax.text(
                position[0],
                position[1],
                f"{region['count']}",
                ha="center",
                va="center",
                fontsize=9,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.75),
            )
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.05, 1.15)
    ax.set_aspect("equal")
    ax.axis("off")


def draw_arc(ax, points, result, palette):
    """Ark: düğümler çizgi üzerinde, kenarlar yukarı doğru yay."""
    info = result["details"]["arc"]
    positions = info["positions"]
    peak = max((p["value"] for p in points), default=0) or 1
    for p in points:
        x0, x1 = p["source_pos"], p["target_pos"]
        height = 0.25 + 0.75 * abs(x1 - x0) / max(len(positions) - 1, 1)
        ax.add_patch(
            Arc(
                ((x0 + x1) / 2, 0),
                abs(x1 - x0),
                2 * height,
                theta1=0,
                theta2=180,
                color=palette[0],
                linewidth=0.6 + 2 * p["value"] / peak,
            )
        )
    for node, index in positions.items():
        ax.plot([index], [0], marker="o", markersize=6, color="#202020")
        ax.text(index, -0.08, node, ha="center", va="top", fontsize=8)
    ax.set_xlim(-0.6, len(positions) - 0.4)
    ax.set_ylim(-0.45, 1.25)
    ax.axis("off")


def draw_chord(ax, points, result, palette):
    """Akor: çemberde düğüm yayları ve aralarındaki şeritler."""
    info = result["details"]["chord"]
    for j, node in enumerate(info["nodes"]):
        a, b = info["angles"][node]
        ax.add_patch(
            Wedge(
                (0, 0),
                1.0,
                a,
                b,
                width=0.06,
                facecolor=palette[j % len(palette)],
                edgecolor="white",
            )
        )
        theta = math.radians((a + b) / 2)
        ax.text(
            1.12 * math.cos(theta),
            1.12 * math.sin(theta),
            node,
            ha="center",
            va="center",
            fontsize=8,
        )
    total = info["total"] or 1
    for j, p in enumerate(points):
        a0, a1 = p["source_angles"]
        b0, b1 = p["target_angles"]
        half = min(0.35, p["value"] / total * 0.9)
        mid_a = math.radians((a0 + a1) / 2)
        mid_b = math.radians((b0 + b1) / 2)
        steps = 16
        vertices = []
        for t in range(steps + 1):
            angle = mid_a - half + 2 * half * t / steps
            vertices.append((0.98 * math.cos(angle), 0.98 * math.sin(angle)))
        for t in range(steps + 1):
            angle = mid_b + half - 2 * half * t / steps
            vertices.append((0.98 * math.cos(angle), 0.98 * math.sin(angle)))
        codes = [Path.MOVETO] + [Path.LINETO] * (len(vertices) - 2) + [Path.CLOSEPOLY]
        ax.add_patch(
            PathPatch(
                Path(vertices, codes),
                facecolor=palette[j % len(palette)],
                alpha=0.55,
                edgecolor="none",
            )
        )
    ax.set_xlim(-1.35, 1.35)
    ax.set_ylim(-1.35, 1.35)
    ax.set_aspect("equal")
    ax.axis("off")


def draw_joint(result, spec, fig, palette):
    """Joint plot: saçılım + kenar histogramları, ortak eksen paylaşımı."""
    points = result["points"]
    panels = result["details"]["panels"]
    grid = fig.add_gridspec(
        2, 2, width_ratios=[3, 1], height_ratios=[1, 3], hspace=0.08, wspace=0.08
    )
    ax_top = fig.add_subplot(grid[0, 0])
    ax_main = fig.add_subplot(grid[1, 0])
    ax_right = fig.add_subplot(grid[1, 1])
    axes = [ax_top, ax_main, ax_right]
    point_axes = {}
    marginal_x = [p for p in points if p["panel"] == 0]
    centre = [p for p in points if p["panel"] == 1]
    marginal_y = [p for p in points if p["panel"] == 2]
    for p in marginal_x:
        point_axes[p["point_id"]] = ax_top
    for p in centre:
        point_axes[p["point_id"]] = ax_main
    for p in marginal_y:
        point_axes[p["point_id"]] = ax_right
    if marginal_x:
        counts, edges = np.histogram([p["x"] for p in marginal_x], bins=spec.bins)
        ax_top.bar(
            (edges[:-1] + edges[1:]) / 2,
            counts,
            width=np.diff(edges),
            color=palette[0],
            alpha=0.8,
        )
    if marginal_y:
        counts, edges = np.histogram([p["y"] for p in marginal_y], bins=spec.bins)
        ax_right.barh(
            (edges[:-1] + edges[1:]) / 2,
            counts,
            height=np.diff(edges),
            color=palette[0],
            alpha=0.8,
        )
    for j, g in enumerate(result["details"]["group_order"]):
        bucket = [p for p in centre if p.get("group", "") == g]
        if not bucket:
            continue
        ax_main.scatter(
            [p["x"] for p in bucket],
            [p["y"] for p in bucket],
            s=14,
            alpha=0.7,
            color=palette[j % len(palette)],
            label=g or None,
        )
    if spec.legend and spec.group:
        ax_main.legend(fontsize=7)
    ax_top.set_xticks([])
    ax_top.set_yticks([])
    ax_right.set_yticks([])
    for panel_info, ax in zip(panels, axes):
        # Ortadaki çizimin adı üstteki dağılımın altına sıkışır; adı zaten başlıkta.
        ax.set_title(
            "" if panel_info.get("kind") == "joint" else panel_info["title"], fontsize=8
        )
    return axes, point_axes


def _finish_advanced(result, spec, axes):
    """Faz H türlerinde eksen adları ve ortak başlık."""
    labels = result["column_labels"]
    kind = spec.kind
    if kind == "joint":
        axes[1].set_xlabel(spec.xlabel or labels.get(spec.x, "X"))
        axes[1].set_ylabel(spec.ylabel or labels.get(spec.y, "Y"))
        for ax in (axes[0], axes[2]):
            ax.set_xlabel("")
            ax.set_ylabel("")
    elif kind in ("candlestick", "ohlc", "kama"):
        axes[0].set_xlabel(spec.xlabel or labels.get(spec.x, "Sıra / zaman"))
        axes[0].set_ylabel(spec.ylabel or "Değer")
    elif kind == "gantt":
        axes[0].set_xlabel(spec.xlabel or "Başlangıç → bitiş")
        axes[0].set_ylabel(spec.ylabel or labels.get(spec.x, "Görev"))
    elif kind == "spiral":
        axes[0].set_xlabel(spec.xlabel or "Sarmal konumu")
        axes[0].set_ylabel(spec.ylabel or labels.get(spec.y, "Değer"))
    elif kind == "stream":
        axes[0].set_xlabel(spec.xlabel or labels.get(spec.x, "Zaman"))
        axes[0].set_ylabel(spec.ylabel or "Katman değeri")
    elif kind == "dot-shape":
        axes[0].set_xlabel(spec.xlabel or labels.get(spec.x, "X"))
        axes[0].set_ylabel(spec.ylabel or labels.get(spec.y, "Y"))
    else:
        for ax in axes:
            ax.set_xlabel("")
            ax.set_ylabel("")

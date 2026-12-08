"""Katalog grafiklerinin Matplotlib çizimi; konumlar hesap aşamasında belirlenmiştir."""

from datetime import date, datetime

from matplotlib.patches import Circle, Rectangle

TITLES = {
    "area": "Alan grafiği",
    "range": "Aralık grafiği · en küçük–en büyük",
    "proportional-area": "Orantılı alan · daire alanı = değer",
    "pictogram": "Piktogram",
    "tally": "Tally · çetele",
    "word-cloud": "Kelime bulutu",
    "network": "Ağ diyagramı",
    "tree-diagram": "Ağaç diyagramı",
    "timeline": "Zaman çizelgesi",
    "kagi": "Kagi grafiği",
}


BARE_KINDS = (
    "proportional-area",
    "pictogram",
    "tally",
    "word-cloud",
    "network",
    "tree-diagram",
)


def draw(result, spec, fig, palette, ax):
    points = result["points"]
    d = result["details"]
    drawer = {
        "area": _area,
        "range": _range,
        "proportional-area": _proportional_area,
        "pictogram": _pictogram,
        "tally": _tally,
        "word-cloud": _word_cloud,
        "network": _network,
        "tree-diagram": _tree,
        "timeline": _timeline,
        "kagi": _kagi,
    }[spec.kind]
    drawer(ax, points, d, palette)
    return [ax], {p["point_id"]: ax for p in points}


def _bare(ax):
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)


def _area(ax, points, d, palette):
    xs = [p["x"] for p in points]
    ys = [p["y"] for p in points]
    ax.fill_between(xs, 0, ys, color=palette[0], alpha=0.35)
    ax.plot(xs, ys, color=palette[0], linewidth=1.8)
    ax.axhline(0, color="black", linewidth=0.8)
    if d["area"]["temporal"]:
        _date_ticks(ax, xs)


def _date_ticks(ax, xs):
    lo, hi = min(xs), max(xs)
    ticks = [lo + (hi - lo) * i / 5 for i in range(6)]
    ax.set_xticks(ticks)
    ax.set_xticklabels(
        [_ordinal_label(t, hi - lo) for t in ticks], rotation=20, ha="right"
    )


def _ordinal_label(value, span):
    day = date.fromordinal(max(1, int(value)))
    if span < 2:
        fraction = value - int(value)
        stamp = datetime(
            day.year, day.month, day.day, int(fraction * 24), int(fraction * 1440) % 60
        )
        return stamp.strftime("%d.%m %H:%M")
    return day.strftime("%d.%m.%Y")


def _range(ax, points, d, palette):
    for p in points:
        ax.vlines(
            p["x"], p["low"], p["high"], color=palette[0], linewidth=6, alpha=0.55
        )
        ax.plot([p["x"]] * 2, [p["low"], p["high"]], "_", color="black", markersize=10)
        ax.plot(
            [p["x"]],
            [p["mean"]],
            marker="D",
            color="white",
            markeredgecolor="black",
            markersize=7,
        )
    ax.set_xticks(
        range(len(points)), [p["label"] for p in points], rotation=30, ha="right"
    )
    ax.plot([], [], "D", color="white", markeredgecolor="black", label="ortalama")
    ax.legend(fontsize=8)


def _proportional_area(ax, points, d, palette):
    for p in points:
        ax.add_patch(
            Circle(
                (p["glyph_x"], p["glyph_y"]),
                p["radius"],
                color=palette[int(p["x"]) % len(palette)],
                alpha=0.85,
            )
        )
        ax.text(
            p["glyph_x"],
            p["glyph_y"] - p["radius"] - 0.12,
            f"{p['label']}\n{p['y']:g}",
            ha="center",
            va="top",
            fontsize=8,
        )
    ax.set_aspect("equal")
    xs = [p["glyph_x"] for p in points]
    ys = [p["glyph_y"] for p in points]
    ax.set_xlim(min(xs) - 1.6, max(xs) + 1.6)
    ax.set_ylim(min(ys) - 2.0, max(ys) + 1.4)
    _bare(ax)


def _pictogram(ax, points, d, palette):
    for p in points:
        for i in range(p["full_icons"]):
            ax.add_patch(Circle((i + 1, p["glyph_y"]), 0.38, color=palette[0]))
        if p["fraction"] > 1e-9:
            ax.add_patch(
                Rectangle(
                    (p["full_icons"] + 1 - 0.38, p["glyph_y"] - 0.38),
                    0.76 * p["fraction"],
                    0.76,
                    color=palette[0],
                    alpha=0.6,
                )
            )
        ax.text(0.2, p["glyph_y"], p["label"], ha="right", va="center", fontsize=9)
        ax.text(
            max(p["icons"], 0.5) + 1.0,
            p["glyph_y"],
            f"{p['y']:g}",
            ha="left",
            va="center",
            fontsize=8,
            color="#444",
        )
    ax.set_xlim(-4, d["pictogram"]["max_icons"] + 3)
    ax.set_ylim(-len(points) + 0.4, 0.8)
    ax.set_aspect("equal")
    _bare(ax)


def _tally(ax, points, d, palette):
    widest = 1.0
    for p in points:
        y = p["glyph_y"]
        groups, remainder = p["groups_of_five"], p["remainder"]
        for g in range(groups):
            x0 = g * 1.5
            for s in range(4):
                ax.plot(
                    [x0 + s * 0.3] * 2, [y - 0.3, y + 0.3], color="black", linewidth=1.8
                )
            ax.plot(
                [x0 - 0.12, x0 + 1.02],
                [y + 0.25, y - 0.25],
                color="#b22",
                linewidth=1.8,
            )
        x0 = groups * 1.5
        for s in range(remainder):
            ax.plot(
                [x0 + s * 0.3] * 2, [y - 0.3, y + 0.3], color="black", linewidth=1.8
            )
        end = x0 + remainder * 0.3
        widest = max(widest, end)
        ax.text(-0.4, y, p["label"], ha="right", va="center", fontsize=9)
        ax.text(
            end + 0.4,
            y,
            f"{int(p['y'])}",
            ha="left",
            va="center",
            fontsize=8,
            color="#444",
        )
    ax.set_xlim(-6, widest + 3)
    ax.set_ylim(-len(points) + 0.4, 0.8)
    _bare(ax)


def _word_cloud(ax, points, d, palette):
    width, height = d["word_cloud"]["canvas"]
    for p in points:
        ax.text(
            p["glyph_x"],
            p["glyph_y"],
            p["label"],
            fontsize=p["size"],
            ha="center",
            va="center",
            color=palette[int(p["x"]) % len(palette)],
        )
    ax.set_xlim(0, width)
    ax.set_ylim(0, height)
    _bare(ax)


def _network(ax, points, d, palette):
    nodes = {n["id"]: n for n in d["network"]["nodes"]}
    heaviest = max(p["y"] for p in points) or 1
    for p in points:
        a, b = nodes[p["source"]], nodes[p["target"]]
        ax.plot(
            [a["x"], b["x"]],
            [a["y"], b["y"]],
            color="#777",
            linewidth=0.6 + 4.4 * p["y"] / heaviest,
            alpha=0.7,
            zorder=1,
        )
    top = max(n["weighted_degree"] for n in nodes.values()) or 1
    for n in nodes.values():
        ax.scatter(
            [n["x"]],
            [n["y"]],
            s=80 + 520 * n["weighted_degree"] / top,
            color=palette[0],
            edgecolor="white",
            zorder=2,
        )
        ax.annotate(
            n["id"],
            (n["x"], n["y"]),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            fontsize=8,
            zorder=3,
        )
    ax.set_xlim(-1.25, 1.25)
    ax.set_ylim(-1.25, 1.25)
    ax.set_aspect("equal")
    _bare(ax)


def _tree(ax, points, d, palette):
    where = {p["label"]: p for p in points}
    for p in points:
        if p["parent"]:
            parent = where[p["parent"]]
            middle = (parent["glyph_y"] + p["glyph_y"]) / 2
            ax.plot(
                [parent["glyph_x"], parent["glyph_x"], p["glyph_x"], p["glyph_x"]],
                [parent["glyph_y"], middle, middle, p["glyph_y"]],
                color="#888",
                linewidth=1.2,
                zorder=1,
            )
    for p in points:
        ax.scatter(
            [p["glyph_x"]],
            [p["glyph_y"]],
            s=140,
            color=palette[p["depth"] % len(palette)],
            edgecolor="white",
            zorder=2,
        )
        ax.annotate(
            p["label"],
            (p["glyph_x"], p["glyph_y"]),
            xytext=(0, -13),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=8,
        )
    ax.set_xlim(-0.8, max(d["tree"]["leaves"] - 1, 0) + 0.8)
    ax.set_ylim(-d["tree"]["depth"] - 0.8, 0.5)
    _bare(ax)


def _timeline(ax, points, d, palette):
    lanes = d["timeline"]["lanes"]
    for i in range(len(lanes)):
        ax.axhline(i, color="#ccc", linewidth=1.5, zorder=0)
    xs = [p["x"] for p in points]
    for k, p in enumerate(points):
        lane = int(p["y"])
        ax.scatter([p["x"]], [lane], s=70, color=palette[lane % len(palette)], zorder=2)
        direction = 1 if k % 2 == 0 else -1
        ax.annotate(
            p["label"],
            (p["x"], lane),
            xytext=(0, 14 * direction),
            textcoords="offset points",
            ha="center",
            va="bottom" if direction > 0 else "top",
            fontsize=7,
            arrowprops=dict(arrowstyle="-", color="#aaa", linewidth=0.6),
        )
    ax.set_yticks(range(len(lanes)), lanes)
    ax.set_ylim(-0.7, len(lanes) - 0.3)
    if d["timeline"]["temporal"] and len(xs) > 1 and max(xs) > min(xs):
        _date_ticks(ax, xs)


def _kagi(ax, points, d, palette):
    previous_end = None
    for p in points:
        width = 3.4 if p["thick"] else 1.4
        color = "#1a7f37" if p["thick"] else "#b22"
        if previous_end is not None:
            ax.plot(
                [p["x"] - 1, p["x"]],
                [previous_end, previous_end],
                color="#555",
                linewidth=1.2,
            )
        ax.plot([p["x"], p["x"]], [p["start"], p["end"]], color=color, linewidth=width)
        previous_end = p["end"]
    ax.plot([], [], color="#1a7f37", linewidth=3.4, label="kalın · önceki omzu aştı")
    ax.plot([], [], color="#b22", linewidth=1.4, label="ince · önceki dibi kırdı")
    ax.legend(fontsize=8)
    ax.set_xticks([p["x"] for p in points])


def finish(result, spec, axes, fig):
    ax = axes[0]
    k = spec.kind
    labels = result["column_labels"]
    if k == "area":
        ax.set_xlabel(spec.xlabel or labels.get(spec.x, "X"))
        ax.set_ylabel(spec.ylabel or labels.get(spec.y, "Sayım"))
    elif k == "range":
        ax.set_xlabel(spec.xlabel or labels.get(spec.x, "Kategori"))
        ax.set_ylabel(spec.ylabel or labels.get(spec.y, "Değer"))
    elif k == "timeline":
        ax.set_xlabel(spec.xlabel or labels.get(spec.x, "Zaman"))
    elif k == "kagi":
        ax.set_xlabel(spec.xlabel or "Dönüş sırası (zaman değil)")
        ax.set_ylabel(spec.ylabel or labels.get(spec.y, "Değer"))
    if k in BARE_KINDS:
        ax.set_xlabel("")
        ax.set_ylabel("")
    if k == "pictogram":
        ax.set_title(
            f"1 simge = {result['details']['pictogram']['unit']:g}", fontsize=9
        )
    else:
        ax.set_title("")
    fig.suptitle(
        spec.title or TITLES.get(k, k),
        fontfamily=spec.font,
        fontsize=spec.font_size + 2,
    )

"""Data-only ChartSpec/v1; column identities, display settings and scope are explicit."""

import math
from dataclasses import asdict, dataclass, field

from veri_ufku.analytics.contracts import ViewSpec
from veri_ufku.storage.project_model import ProjectError, entity_id

GEO_KINDS = (
    "map-point",
    "map-choropleth",
    "map-density",
    "map-raster",
    "map-connection",
    "map-flow",
)

ARRAY_KINDS = ("array-heatmap", "array-profile")
DISTRIBUTION_KINDS = (
    "violin",
    "kde",
    "ecdf",
    "rug",
    "strip",
    "swarm",
    "qq",
    "pp",
    "error-bar",
    "ci-band",
    "missing-pattern",
    "stem-leaf",
    "dot-matrix",
)
MULTIVARIATE_KINDS = (
    "pair",
    "hexbin",
    "density-2d",
    "bubble",
    "grouped-heatmap",
    "clustered-heatmap",
    "parallel",
    "facets",
    "conditional",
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

COMPOSITION_KINDS = (
    "stacked-bar",
    "percent-bar",
    "stacked-area",
    "percent-area",
    "dot",
    "lollipop",
    "waterfall",
    "pareto",
    "treemap",
    "sunburst",
    "sankey",
    "alluvial",
    "funnel",
    "calendar",
    "pie",
    "donut",
    "radar",
    "marimekko",
    "target",
    "circle-packing",
    "pyramid",
    "radial-column",
    "radial-bar",
    "rose",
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
)

# Data Viz Catalogue eksiklerinden eklenen türler (hesap: charts/catalogue.py).
# Her tür için sözleşme: Y gerekli mi, izinli agregasyonlar, hedef/üst düğüm/grup.
CATALOGUE_RULES = {
    "area": dict(y=True, aggregations=("sum", "mean", "count")),
    "range": dict(y=True, aggregations=("mean",)),
    "proportional-area": dict(y=True, aggregations=("sum", "count")),
    "pictogram": dict(y=True, aggregations=("sum", "count")),
    "tally": dict(y=False, aggregations=("count",)),
    "word-cloud": dict(y=False, aggregations=("count",)),
    "network": dict(y=True, aggregations=("sum", "count"), target=True),
    "tree-diagram": dict(y=False, aggregations=("count",), parent=True),
    "timeline": dict(y=False, aggregations=("count",), group=True),
    "kagi": dict(y=True, aggregations=("reject",)),
}
CATALOGUE_KINDS = tuple(CATALOGUE_RULES)

COMPOSITION_SCHEMAS = {
    "stacked-bar": "X category + group series + Y nonnegative additive value; sum/count; per-X denominator",
    "percent-bar": "X category + group series + Y nonnegative additive value; sum/count; per-X denominator",
    "stacked-area": "X numeric/date ordered coordinate + group series + Y nonnegative additive value; common complete grid",
    "percent-area": "X numeric/date ordered coordinate + group series + Y nonnegative additive value; common complete grid",
    "dot": "X category + Y numeric value; explicit sum/count/mean/median/min/max",
    "lollipop": "X category + Y numeric value; explicit sum/count/mean/median/min/max",
    "waterfall": "X unique ordered label + Y signed amount + waterfall_role start/change/end; verified endpoint",
    "pareto": "X category + Y nonnegative additive amount; sum/count; cumulative share of included total",
    "treemap": "X unique node ID string + parent nullable node ID + Y leaf amount; internal amount must be zero",
    "sunburst": "X unique node ID string + parent nullable node ID + Y leaf amount; internal amount must be zero",
    "sankey": "X source ID string + target ID string + Y nonnegative edge amount; balanced DAG",
    "alluvial": "X source ID string + target ID string + Y nonnegative adjacent-stage edge amount; balanced DAG",
    "funnel": "X stage + explicit stage order; people: entity ID and nested cohort, events: row counts",
    "calendar": "X Date or timezone-aware/naive Datetime (local calendar day) + Y numeric amount; explicit sum/count/mean",
    "pie": "X at most6 categories + Y nonnegative additive amount; included mutually exclusive parts; positive total",
    "donut": "X at most6 categories + Y nonnegative additive amount; included mutually exclusive parts; positive total",
    "radar": "advanced opt-in;3–6 numeric columns; per-column minmax normalization; optional group mean",
    "marimekko": "X category + group series + Y nonnegative additive value; column width proportional to per-X total; segment share of the column width",
    "target": "X category + Y actual nonnegative value + target column nonnegative; bullet bar length is the actual value, marker is the target",
    "circle-packing": "X unique node ID string + parent nullable node ID + Y leaf amount; internal amount must be zero; child circle area proportional to the leaf amount inside its parent circle",
    "pyramid": "X age band category + group series + Y nonnegative additive value; mirrored horizontal bars; one series per side",
    "radial-column": "X category + Y nonnegative value; equal angular width; radius proportional to the value",
    "radial-bar": "X category + group series + Y nonnegative value; one concentric ring per series; radius proportional to the value",
    "rose": "X category + Y nonnegative value; equal angular width; sector area proportional to the value (radius proportional to its square root)",
    "area": "X ordered numeric/date + Y numeric value; explicit sum/mean/count per X; fill to zero baseline; single series",
    "range": "X category + Y numeric value; observed min-max per category with mean marker; not a confidence interval",
    "proportional-area": "X category + Y nonnegative additive value (or row count); circle area proportional to the value; at most 30 categories",
    "pictogram": "X category + Y nonnegative additive value (or row count); one icon per unit (1/2/5 x 10^k), fractional icon by width; at most 20 categories",
    "tally": "X category; row counts per category up to 200; stroke per record, fifth stroke crosses four",
    "word-cloud": "X text column; word frequencies (length 3+, built-in stopwords removed); top_n words; font size by sqrt(frequency)",
    "network": "X source string + target string + optional nonnegative weight; undirected, at most 60 nodes and 200 edges",
    "tree-diagram": "X unique node ID string + parent nullable node ID; exactly one root; at most 200 nodes and 8 levels",
    "timeline": "X ordered numeric/date event time; optional group lane (at most 8) and optional event label column; at most 100 events",
    "kagi": "X ordered numeric/date unique + Y numeric value; reversal threshold 4 percent of the data range; thick/thin by shoulder and waist",
}

TREE_KINDS = ("treemap", "sunburst", "circle-packing")

WEIGHT_KINDS = ("histogram", "box", "violin", "kde", "ecdf")

KINDS = ("histogram", "box", "bar", "line", "scatter", "correlation", "missing", "step")

# Faz H'te eklenen türler; kendi test dosyasında (tests/test_charts_phase_h.py)
# kapsamlı sözleşme/render/üyelik sınamalarıyla yaşar.
PHASE_H_KINDS = (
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
    "map-connection",
    "map-flow",
    *CATALOGUE_KINDS,
)


@dataclass(frozen=True)
class ChartSpec:
    kind: str
    geometry: str = ""
    geo_world: bool = False
    geo_crs: str = ""
    geo_measure: str = ""
    geo_denominator: str = ""
    geo_measure_mode: str = "count"
    geo_aggregate: str = "sum"
    geo_classification: str = "equal"
    geo_thresholds: tuple = ()
    x: str = ""
    y: str = ""
    group: str = ""
    columns: tuple = ()
    title: str = ""
    xlabel: str = ""
    ylabel: str = ""
    xunit: str = ""
    yunit: str = ""
    legend: bool = True
    bins: int = 20
    top_n: int = 20
    aggregation: str = "count"
    correlation: str = "pearson"
    correlation_cluster: bool = False
    scatter_mode: str = "systematic"
    point_limit: int = 10000
    grid_bins: int = 40
    scope: str = "view"
    sample_rows: int = 10000
    precision: str = "reject"
    purpose: str = "distribution"
    null_policy: str = "exclude_nonfinite; category_null_separate; missing_null_only"
    view: dict = field(default_factory=dict)
    bounds: tuple = ()
    width: int = 1000
    height: int = 650
    dpi: int = 120
    schema_version: int = 1
    parent: str = ""
    target: str = ""
    entity: str = ""
    waterfall_role: str = ""
    missing_category: str = "include"
    funnel_unit: str = "people"
    advanced: bool = False
    radar_scale: str = "minmax"
    size: str = ""
    bubble_encoding: str = "area"
    facet_scale: str = "shared"
    heatmap_scale: str = "raw"
    heatmap_order: str = "input"
    cluster_method: str = "average"
    facet: str = ""
    weight: str = ""
    weight_type: str = "none"
    normalization: str = "count"
    bandwidth: str = "scott"
    bandwidth_factor: float = 1.0
    uncertainty: str = "ci"
    confidence: float = 0.95
    xscale: str = "linear"
    yscale: str = "linear"
    linthresh: float = 1.0
    category_order: tuple = ()
    palette: str = "accessible"
    font: str = "DejaVu Sans"
    font_size: int = 11
    annotation: str = ""

    @classmethod
    def from_dict(cls, data):
        try:
            value = dict(data)
            value["columns"] = tuple(value.get("columns", ()))
            value["bounds"] = tuple(value.get("bounds", ()))
            value["category_order"] = tuple(value.get("category_order", ()))
            return cls(**value)
        except (TypeError, ValueError) as error:
            raise ProjectError("Grafik tarifi alanları geçersiz.") from error

    def data(self):
        value = asdict(self)
        value["columns"] = list(self.columns)
        value["bounds"] = list(self.bounds)
        return value

    def auto_path(self):
        """Kategori sütunlarından kurulan hiyerarşi: sütun yolu var, X/üst düğüm yok."""
        return bool(self.columns) and not self.x and not self.parent

    def validate_catalogue(self):
        """Katalog türlerinin giriş sözleşmesi (tek panel, linear, ağırlıksız)."""
        rule = CATALOGUE_RULES[self.kind]
        if (
            self.facet
            or self.weight
            or self.size
            or self.xscale != "linear"
            or self.yscale != "linear"
            or self.bounds
        ):
            raise ProjectError(
                "Katalog grafiği linear ve tek panel; facet/ağırlık/zoom desteklenmez."
            )
        if self.group and not rule.get("group"):
            raise ProjectError(
                "Bu grafik gruplara ayrılamıyor. Grup seçimini kaldır ya da veriyi filtrele."
            )
        if not self.x:
            raise ProjectError(
                "Bu grafik için X sütununu seç: " + COMPOSITION_SCHEMAS[self.kind]
            )
        if rule["y"] and not self.y and self.aggregation != "count":
            raise ProjectError(
                "Bu grafik için Y sütununu seç: " + COMPOSITION_SCHEMAS[self.kind]
            )
        if not rule["y"] and self.y:
            raise ProjectError(
                "Bu grafik Y ölçümü almaz: " + COMPOSITION_SCHEMAS[self.kind]
            )
        if rule.get("target") and not self.target:
            raise ProjectError("Hedef sütununu seç.")
        if rule.get("parent") and not self.parent:
            raise ProjectError("Grafik alanı gerekli: parent")
        if self.parent and not rule.get("parent"):
            raise ProjectError("Bu grafik üst düğüm almaz.")
        if self.target and not rule.get("target") and self.kind != "timeline":
            raise ProjectError("Bu grafik hedef sütunu almaz.")
        if self.aggregation not in rule["aggregations"]:
            raise ProjectError(
                "Input şeması için agregasyon: " + " / ".join(rule["aggregations"])
            )

    def validate(self, columns):
        ids = {c["id"] for c in columns}
        if (
            self.schema_version != 1
            or self.kind
            not in KINDS
            + ARRAY_KINDS
            + DISTRIBUTION_KINDS
            + MULTIVARIATE_KINDS
            + COMPOSITION_KINDS
            + GEO_KINDS
        ):
            raise ProjectError("Grafik türü veya şema sürümü desteklenmiyor.")
        if self.kind in GEO_KINDS:
            if (
                self.weight
                or self.facet
                or self.group
                or self.size
                or self.xscale != "linear"
                or self.yscale != "linear"
            ):
                raise ProjectError(
                    "Harita linear/singlepanel; facet/weight/size desteklenmez."
                )
            if (
                not isinstance(self.geo_crs, str)
                or len(self.geo_crs) > 4096
                or self.geo_measure_mode not in ("count", "rate")
                or self.geo_aggregate not in ("sum", "mean", "median", "min", "max")
                or self.geo_classification not in ("equal", "quantile", "manual")
            ):
                raise ProjectError("Harita CRS/ölçüm/classification seçimi geçersiz.")
            if self.geo_aggregate != "sum" and not (
                self.geo_world and self.geo_measure
            ):
                raise ProjectError(
                    "Ortalama/medyan/en küçük/en büyük yalnız dünya koroplette ve ölçüm seçiliyken kullanılır."
                )
            if type(self.geo_world) is not bool:
                raise ProjectError("Dünya sınırı seçimi açık/kapalı olmalı.")
            if self.geo_world and (
                self.kind != "map-choropleth"
                or self.geometry
                or not self.x
                or self.y
                or self.geo_measure_mode != "count"
                or self.geo_denominator
            ):
                raise ProjectError(
                    "Dünya sınırlı choropleth yalnız ülke adı sütunu (X) ister; geometri, Y ve payda boş, ölçüm sayım olmalı."
                )
            if not self.geo_world and not self.geometry and (not self.x or not self.y):
                raise ProjectError("Harita geometri veya x/y koordinatları ister.")
            if self.kind in ("map-connection", "map-flow"):
                if self.geometry:
                    raise ProjectError(
                        "Bağlantı/akış haritası polygon geometri istemez; x/y kaynak koordinatı ve hedef koordinat sütunları ister."
                    )
                expected = 2 if self.kind == "map-connection" else 3
                if len(self.columns) != expected:
                    raise ProjectError(
                        "Bağlantı haritası 2 hedef koordinat sütunu (hedef x/y), akış haritası 3 sütun (+büyüklük) ister."
                    )
                if self.geo_measure:
                    raise ProjectError(
                        "Bağlantı/akış haritası ayrı ölçüm alanı istemez; büyüklük sütununu seç."
                    )
            if (
                self.kind in ("map-choropleth", "map-raster")
                and not self.geo_measure
                and not self.geo_world
            ):
                raise ProjectError("Harita ölçüm alanı seç.")
            if self.kind == "map-choropleth" and (
                not (self.geometry or self.geo_world)
                or self.geo_measure_mode == "rate"
                and not self.geo_denominator
            ):
                raise ProjectError("Choropleth polygon ve oran için payda ister.")

            if (
                not isinstance(self.geo_thresholds, (list, tuple))
                or len(self.geo_thresholds) > 9
                or any(
                    type(x) not in (int, float) or not math.isfinite(x)
                    for x in self.geo_thresholds
                )
                or list(self.geo_thresholds) != sorted(set(self.geo_thresholds))
            ):
                raise ProjectError(
                    "Eşikler artan farklı sonlu sayılar olmalı; en fazla 9."
                )
            if (
                self.kind == "map-choropleth"
                and self.geo_classification == "manual"
                and not self.geo_thresholds
            ):
                raise ProjectError("Manual sınıflar açık eşik ister.")
            if self.kind == "map-choropleth" and not 2 <= self.bins <= 10:
                raise ProjectError("Choropleth2–10sınıf ister.")
        if self.kind == "array-heatmap" and len(self.columns) != 3:
            raise ProjectError("Isı haritası iki koordinat ve ölçüm sütunu ister.")
        if self.kind == "array-profile" and (not self.x or not self.y):
            raise ProjectError("Profil için boyut koordinatı ve ölçüm seç.")
        for value in (
            self.x,
            self.y,
            self.group,
            self.facet,
            self.weight,
            self.size,
            self.parent,
            self.target,
            self.entity,
            self.waterfall_role,
            self.geometry,
            self.geo_measure,
            self.geo_denominator,
            *self.columns,
        ):
            if value and value not in ids:
                raise ProjectError(
                    "Grafikteki bir sütun bu veride yok. Sütunları yeniden seç."
                )
        if len(self.columns) > 20 or len(set(self.columns)) != len(self.columns):
            raise ProjectError("En fazla 20 farklı sütun seç.")
        if (
            self.kind in ("histogram", "box", "bar", "line", "scatter", "step")
            and not self.x
        ):
            raise ProjectError("Grafik için X sütunu seç.")
        if self.kind in ("line", "scatter", "step") and not self.y:
            raise ProjectError("Grafik için Y ölçüm sütunu seç.")
        if self.kind in ("correlation", "missing") and not self.columns:
            raise ProjectError("Grafik sütunlarını açıkça seç.")
        if self.kind == "correlation" and len(self.columns) < 2:
            raise ProjectError("Korelasyon için en az iki ölçüm seç.")
        if self.kind == "bar" and self.aggregation != "count" and not self.y:
            raise ProjectError("Toplulaştırma için Y ölçümü seç.")
        if (
            self.kind in DISTRIBUTION_KINDS
            and self.kind != "missing-pattern"
            and not self.x
        ):
            raise ProjectError("Dağılım grafiği için X seç.")
        if self.kind in ("error-bar", "ci-band") and not self.y:
            raise ProjectError("Belirsizlik grafiği Y ölçümü ister.")
        if self.kind in ("error-bar", "ci-band") and self.aggregation != "mean":
            raise ProjectError(
                "SD/SE/CI grafiği ortalama (mean) hesabı ister; başka agregasyon sessizce uygulanmaz."
            )
        if self.kind == "missing-pattern" and not self.columns:
            raise ProjectError("Eksiklik deseni sütunlarını seç.")
        if self.kind == "stem-leaf" and self.group:
            raise ProjectError(
                "Dal-yaprak grafiği gruplara ayrılamıyor. Grup seçimini kaldır ya da veriyi filtrele."
            )
        if self.kind == "dot-matrix" and not self.group:
            raise ProjectError("Nokta matrisi kategori (grup) sütunu ister.")
        if self.facet and self.kind not in DISTRIBUTION_KINDS + MULTIVARIATE_KINDS + (
            "histogram",
            "box",
        ):
            raise ProjectError("Bu grafik facet desteklemiyor.")
        if self.kind in MULTIVARIATE_KINDS:
            if self.kind in (
                "pair",
                "parallel",
                "grouped-heatmap",
                "clustered-heatmap",
            ):
                if not 2 <= len(self.columns) <= 6:
                    raise ProjectError(
                        "Panel ön kontrolü: 2–6 sütun seç; pair en fazla 36 panel."
                    )
            elif self.kind in ("candlestick", "ohlc", "kama"):
                if len(self.columns) != 4:
                    raise ProjectError(
                        "Mum/OHLC/kama dört sayısal sütun ister: açılış, yüksek, düşük, kapanış."
                    )
            elif self.kind == "gantt":
                if len(self.columns) != 2:
                    raise ProjectError(
                        "Gantt başlangıç ve bitiş sütunu ister (2 sütun)."
                    )
                if not self.x:
                    raise ProjectError("Gantt görev etiketi için X sütunu seç.")
            elif self.kind == "parallel-sets":
                if not 2 <= len(self.columns) <= 6:
                    raise ProjectError("Paralel setler 2–6 kategorik sütun ister.")
            elif self.kind == "venn":
                if not 2 <= len(self.columns) <= 3:
                    raise ProjectError("Venn 2–3 küme üyelik sütunu ister.")
            elif self.kind in ("arc", "chord"):
                if not self.x or not self.target:
                    raise ProjectError(
                        "Bu grafik için kaynak ve hedef sütunlarını seç."
                    )
            elif not self.x or not self.y:
                raise ProjectError("İlişki grafiği X ve Y ölçümü ister.")
            if self.kind == "bubble" and not self.size:
                raise ProjectError("Bubble boyut ölçümü seç.")
            if self.kind == "dot-shape" and self.size and not self.group:
                raise ProjectError(
                    "Nokta ve şekil boyut ölçümü için şekil kodlayan grup sütunu seç."
                )
            if self.kind == "stream" and not self.group:
                raise ProjectError("Akım grafiği seri/grup sütunu ister.")
            if (
                self.kind in ("grouped-heatmap", "clustered-heatmap", "conditional")
                and not self.group
            ):
                raise ProjectError("Grup/koşul sütunu seç.")
            if self.kind == "facets" and not self.facet:
                raise ProjectError("Small multiples için facet sütunu seç.")
            if self.xscale != "linear" or self.yscale != "linear":
                raise ProjectError(
                    "Çok değişkenli koordinatlar şu anda linear; dönüşüm sessiz uygulanmaz."
                )
            if self.bounds:
                raise ProjectError(
                    "Çok panel/kategorik grafik yakınlaştırması için açık veri filtresi kullan."
                )
        if self.kind in MULTIVARIATE_KINDS and self.facet and self.kind != "facets":
            raise ProjectError(
                "Bu çok değişkenli tür ayrı facet kullanmaz; facets türünü seç."
            )
        if self.kind in ("hexbin", "density-2d") and self.group:
            raise ProjectError(
                "Bu grafik gruplara ayrılamıyor. Grubu panel olarak seç ya da veriyi filtrele."
            )
        if (
            self.bubble_encoding not in ("area", "radius")
            or self.facet_scale not in ("shared", "independent")
            or self.heatmap_scale not in ("raw", "column-zscore")
            or self.heatmap_order not in ("input", "alphabetical")
            or self.cluster_method not in ("average", "complete", "ward")
        ):
            raise ProjectError("Boyut/facet/heatmap yöntemi geçersiz.")
        if self.kind in CATALOGUE_KINDS:
            self.validate_catalogue()
        if self.kind in COMPOSITION_KINDS and self.kind not in CATALOGUE_KINDS:
            if (
                self.facet
                or self.weight
                or self.size
                or self.xscale != "linear"
                or self.yscale != "linear"
                or self.bounds
            ):
                raise ProjectError(
                    "Kompozisyon grafiği linear ve tek panel; facet/ağırlık/zoom desteklenmez."
                )
            if self.group and self.kind not in (
                "stacked-bar",
                "percent-bar",
                "stacked-area",
                "percent-area",
                "radar",
                "marimekko",
                "radial-bar",
                "pyramid",
            ):
                raise ProjectError(
                    "Bu grafik gruplara ayrılamıyor. Grup seçimini kaldır ya da veriyi filtrele."
                )
            auto_path = self.kind in TREE_KINDS and self.auto_path()
            required_aggregation = (
                "mean"
                if self.kind == "radar"
                else "count"
                if self.kind == "funnel"
                else "sum"
                if self.kind
                in (
                    "treemap",
                    "sunburst",
                    "sankey",
                    "alluvial",
                    "waterfall",
                    "circle-packing",
                )
                and not auto_path
                else None
            )
            if auto_path and self.aggregation not in ("sum", "count"):
                raise ProjectError(
                    "Sütunlardan kurulan hiyerarşi yalnız toplam veya sayım ister."
                )
            if required_aggregation and self.aggregation != required_aggregation:
                raise ProjectError(
                    "Input şeması için agregasyon gerekli: " + required_aggregation
                )
            if self.kind == "radar":
                if (
                    not self.advanced
                    or not 3 <= len(self.columns) <= 6
                    or self.radar_scale != "minmax"
                ):
                    raise ProjectError(
                        "Radar advanced onayı ve3–6 sayısal sütun/minmax ister; dot/parallel alternatifini incele."
                    )
            elif auto_path:
                if (
                    not 2 <= len(self.columns) <= 4
                    or self.x
                    or self.parent
                    or (self.aggregation == "sum" and not self.y)
                    or (self.aggregation == "count" and self.y)
                ):
                    raise ProjectError(
                        "Sütunlardan hiyerarşi için 2–4 kategori sütunu seç; X/üst düğüm boş kalır; toplam için Y ölçümü, sayım için Y yok."
                    )
            elif not self.x or (self.kind != "funnel" and not self.y):
                raise ProjectError(
                    "Bu grafik için X ve Y sütunlarını seç: "
                    + COMPOSITION_SCHEMAS[self.kind]
                )
            if (
                self.kind
                in (
                    "stacked-bar",
                    "percent-bar",
                    "stacked-area",
                    "percent-area",
                    "marimekko",
                    "radial-bar",
                    "pyramid",
                )
                and not self.group
            ):
                raise ProjectError("Stacked grafik seri/grup sütunu ister.")
            for kinds, name in (
                (("treemap", "sunburst", "circle-packing"), "parent"),
                (("sankey", "alluvial"), "target"),
                (("target",), "target"),
                (("waterfall",), "waterfall_role"),
            ):
                if self.kind in kinds and not auto_path and not getattr(self, name):
                    raise ProjectError("Grafik alanı gerekli: " + name)
            if self.kind == "funnel" and (
                not self.category_order
                or self.funnel_unit == "people"
                and not self.entity
            ):
                raise ProjectError(
                    "Funnel açık aşama sırası ve people için kişi kimliği ister."
                )
            if self.kind not in (
                "radar",
                "funnel",
                "waterfall",
            ) and self.aggregation not in (
                ("sum", "count", "mean", "median", "min", "max")
                if self.kind in ("dot", "lollipop", "calendar")
                else ("sum", "count")
            ):
                raise ProjectError(
                    "Bu grafik açık additive sum/count ister; dot/calendar için ölçüm agregasyonu da seçilebilir."
                )
        if (
            self.missing_category not in ("include", "exclude")
            or self.funnel_unit not in ("people", "events")
            or type(self.advanced) is not bool
            or self.radar_scale != "minmax"
        ):
            raise ProjectError("Eksik kategori/funnel/radar politikası geçersiz.")
        if self.weight_type not in ("none", "frequency", "analytic") or bool(
            self.weight
        ) != (self.weight_type != "none"):
            raise ProjectError(
                "Ağırlık sütunu ve desteklenen türünü birlikte seç; survey/sample_weight desteklenmez."
            )
        if self.weight and self.kind not in WEIGHT_KINDS:
            raise ProjectError("Bu grafik ağırlık desteklemiyor.")
        if (
            self.normalization not in ("count", "probability", "density", "percent")
            or self.bandwidth not in ("scott", "silverman")
            or self.uncertainty not in ("sd", "se", "ci")
        ):
            raise ProjectError("Normalizasyon/bandwidth/belirsizlik seçimi geçersiz.")
        for name, low, high in (
            ("bandwidth_factor", 0.05, 10),
            ("confidence", 0.8, 0.99),
            ("linthresh", 1e-12, 1e12),
        ):
            v = getattr(self, name)
            if (
                type(v) not in (int, float)
                or not math.isfinite(v)
                or not low <= v <= high
            ):
                raise ProjectError("Grafik sayısal ayarı geçersiz: " + name)
        if self.xscale not in ("linear", "log", "symlog") or self.yscale not in (
            "linear",
            "log",
            "symlog",
        ):
            raise ProjectError("Eksen ölçeği geçersiz.")
        if self.palette not in (
            "accessible",
            "viridis",
            "grayscale",
        ) or self.font not in ("DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono"):
            raise ProjectError("Palet/font desteklenmiyor.")
        if (
            type(self.font_size) is not int
            or not 8 <= self.font_size <= 20
            or not isinstance(self.annotation, str)
            or len(self.annotation) > 200
        ):
            raise ProjectError("Font boyutu/annotation geçersiz.")
        if (
            len(self.category_order) > 100
            or any(not isinstance(v, str) or len(v) > 200 for v in self.category_order)
            or len(set(self.category_order)) != len(self.category_order)
        ):
            raise ProjectError("Kategorik sıra farklı etiketlerden oluşmalı.")
        for name in ("title", "xlabel", "ylabel", "xunit", "yunit"):
            if (
                not isinstance(getattr(self, name), str)
                or len(getattr(self, name)) > 200
            ):
                raise ProjectError("Grafik metinleri en fazla 200 karakter olmalı.")
        if type(self.legend) is not bool:
            raise ProjectError("Legend tercihi geçersiz.")
        for name, low, high in (
            ("bins", 1, 200),
            ("top_n", 1, 100),
            ("point_limit", 1, 10000),
            ("grid_bins", 2, 80),
            ("sample_rows", 1, 100000),
            ("width", 400, 2000),
            ("height", 300, 1400),
            ("dpi", 72, 600),
        ):
            v = getattr(self, name)
            if type(v) is not int or not low <= v <= high:
                raise ProjectError(f"Grafik {name} sınırı: {low}–{high}.")
        if (
            self.aggregation
            not in ("count", "sum", "mean", "median", "min", "max", "reject")
            or self.correlation not in ("pearson", "spearman")
            or type(self.correlation_cluster) is not bool
            or self.scatter_mode not in ("systematic", "grid", "full")
            or self.scope not in ("full", "view", "sample")
            or self.precision not in ("reject", "approximate")
            or self.purpose
            not in ("distribution", "compare", "relationship", "time", "quality")
        ):
            raise ProjectError("Grafik yöntem/kapsam politikası geçersiz.")
        if (
            self.null_policy
            != "exclude_nonfinite; category_null_separate; missing_null_only"
        ):
            raise ProjectError("Boş değerlere ne yapılacağını listeden seç.")
        ViewSpec.from_dict(self.view).validate(columns)
        if self.bounds and (
            len(self.bounds) != 4
            or any(
                type(v) not in (int, float) or not math.isfinite(v) for v in self.bounds
            )
            or self.bounds[0] >= self.bounds[1]
            or self.bounds[2] >= self.bounds[3]
        ):
            raise ProjectError("Yakınlaştırma sınırları geçersiz.")


def validate_saved(record, versions):
    chart = record["chart"]
    version = record["dataset_version_ids"][0]
    entity_id(version, "dv")
    if chart.get("dataset_version") != version or version not in versions:
        raise ProjectError("Grafik sonuç sürümü geçersiz.")
    spec = ChartSpec.from_dict(chart["spec"])
    spec.validate(versions[version]["import_metadata"]["columns"])
    if set(chart["artifact_uris"]) not in (
        {"data", "members", "png", "svg", "result"},
        {"data", "members", "png", "svg", "pdf", "result"},
    ):
        raise ProjectError("Kayıtlı grafiğin dosyası eksik. Grafiği yeniden çiz.")


def axis_coordinate(value, scale, threshold=1.0, inverse=False):
    """Matplotlib base10/default linscale geometry, independent of analytical values."""
    if scale == "linear":
        return value
    if scale == "log":
        return 10**value if inverse else math.log10(value)
    adjusted = 1 / (1 - 0.1)
    sign = -1 if value < 0 else 1
    magnitude = abs(value)
    if inverse:
        return (
            value / adjusted
            if magnitude <= threshold * adjusted
            else sign * threshold * 10 ** (magnitude / threshold - adjusted)
        )
    return (
        value * adjusted
        if magnitude <= threshold
        else sign * threshold * (adjusted + math.log10(magnitude / threshold))
    )

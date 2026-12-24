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

AGGREGATION_NAMES = {
    "count": "kayıt sayısı",
    "sum": "toplam",
    "mean": "ortalama",
    "median": "ortanca",
    "min": "en küçük",
    "max": "en büyük",
    "reject": "özetleme yok",
}

# Resmin başlığında ve seçim kutusunda aynı ad görünür (seçim kutusu: ChartPanel.qml).
KIND_NAMES = {
    "histogram": "Histogram",
    "box": "Kutu grafiği",
    "bar": "Sütun grafiği",
    "line": "Çizgi grafiği",
    "scatter": "Saçılım grafiği",
    "correlation": "İlişki ısı haritası",
    "missing": "Eksik oranı",
    "array-heatmap": "Izgara ısı haritası",
    "array-profile": "Izgara kesit çizgisi",
    "step": "Basamaklı çizgi",
    "violin": "Keman grafiği",
    "kde": "Yoğunluk eğrisi",
    "ecdf": "Birikimli dağılım",
    "rug": "Değer çizgileri",
    "strip": "Şerit grafiği",
    "swarm": "Arı sürüsü",
    "qq": "Normallik çizimi (QQ)",
    "pp": "Normallik çizimi (PP)",
    "error-bar": "Ortalama ve hata çubuğu",
    "ci-band": "Ortalama ve güven aralığı bandı",
    "missing-pattern": "Eksiklik desenleri",
    "stem-leaf": "Gövde-yaprak çizimi",
    "dot-matrix": "Nokta matrisi",
    "pair": "Çiftli saçılım matrisi",
    "hexbin": "Altıgen yoğunluk",
    "density-2d": "İki boyutlu yoğunluk",
    "bubble": "Balon grafiği",
    "grouped-heatmap": "Gruplu ısı haritası",
    "clustered-heatmap": "Kümelenmiş ısı haritası",
    "parallel": "Paralel koordinatlar",
    "facets": "Küçük çoklu grafikler",
    "conditional": "Koşullu ilişki",
    "joint": "Ortak çizim",
    "candlestick": "Mum grafiği",
    "ohlc": "Açılış-kapanış çubuğu",
    "kama": "Kama grafiği",
    "gantt": "Görev çizelgesi",
    "spiral": "Sarmal çizim",
    "stream": "Akış alanı",
    "dot-shape": "Nokta ve şekil",
    "parallel-sets": "Paralel kümeler",
    "venn": "Venn şeması",
    "arc": "Yay diyagramı",
    "chord": "Akor diyagramı",
    "stacked-bar": "Yığılmış sütun",
    "percent-bar": "Yüzde yığılmış sütun",
    "stacked-area": "Yığılmış alan",
    "percent-area": "Yüzde yığılmış alan",
    "dot": "Nokta grafiği",
    "lollipop": "Şekerleme çubuğu",
    "waterfall": "Şelale grafiği",
    "pareto": "Pareto grafiği",
    "treemap": "Ağaç haritası",
    "sunburst": "Güneş patlaması",
    "sankey": "Akış şeması (Sankey)",
    "alluvial": "Aşamalı akış",
    "funnel": "Huni",
    "calendar": "Takvim ısı haritası",
    "pie": "Pasta grafiği",
    "donut": "Halka grafiği",
    "radar": "Radar grafiği",
    "marimekko": "Değişken genişlikli sütun (Marimekko)",
    "target": "Hedef çubuğu",
    "circle-packing": "Daire paketleme",
    "pyramid": "Nüfus piramidi",
    "radial-column": "Dairesel sütun",
    "radial-bar": "Dairesel çubuk",
    "rose": "Gül grafiği",
    "map-point": "Nokta haritası",
    "map-choropleth": "Bölge haritası",
    "map-density": "Yoğunluk haritası",
    "map-raster": "Uydu görüntüsü kesiti",
    "map-connection": "Bağlantı haritası",
    "map-flow": "Akış haritası",
    "area": "Alan grafiği",
    "range": "Aralık grafiği",
    "proportional-area": "Orantılı alan",
    "pictogram": "Piktogram",
    "tally": "Çetele",
    "word-cloud": "Kelime bulutu",
    "network": "Ağ diyagramı",
    "tree-diagram": "Ağaç diyagramı",
    "timeline": "Zaman çizelgesi",
    "kagi": "Kagi grafiği",
}


def default_title(result, spec):
    """Kullanıcı başlık yazmadıysa: tür adı ve grafiğin kullandığı sütunlar."""
    labels = result.get("column_labels") or {}
    # Paylar satır sayısından hesaplandıysa ölçüm sütunu grafiğe girmez.
    counted = spec.aggregation == "count" and spec.kind in COMPOSITION_KINDS
    used = (spec.x, "" if counted else spec.y, spec.group)
    names = dict.fromkeys(labels[c] for c in used if c and c in labels)
    title = KIND_NAMES.get(spec.kind, spec.kind)
    return f"{title}: {', '.join(names)}" if names else title


def measure_label(result, spec):
    """Ölçüm ekseninin yazısı: “Kayıt sayısı” ya da “ucret · ortalama”."""
    if spec.aggregation == "count":
        return "Kayıt sayısı"
    label = (result.get("column_labels") or {}).get(spec.y, "Değer")
    return f"{label} · {AGGREGATION_NAMES[spec.aggregation]}"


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
                "Bu grafik tek parça çizilir; bölme, ağırlık ve logaritmik eksen kullanılamaz."
            )
        if self.group and not rule.get("group"):
            raise ProjectError(
                "Bu grafik gruplara ayrılamıyor. Grup seçimini kaldır ya da veriyi filtrele."
            )
        if not self.x:
            raise ProjectError("Bu grafik için yatay eksen sütununu seç.")
        if rule["y"] and not self.y and self.aggregation != "count":
            raise ProjectError("Bu grafik için dikey eksen sütununu seç.")
        if not rule["y"] and self.y:
            raise ProjectError(
                "Bu grafik dikey eksen sütunu kullanmaz. O alanı boş bırak."
            )
        if rule.get("target") and not self.target:
            raise ProjectError("Hedef sütununu seç.")
        if rule.get("parent") and not self.parent:
            raise ProjectError("Üst parça sütununu seç.")
        if self.parent and not rule.get("parent"):
            raise ProjectError("Bu grafik üst parça sütunu kullanmaz.")
        if self.target and not rule.get("target") and self.kind != "timeline":
            raise ProjectError("Bu grafik hedef sütunu almaz.")
        if self.aggregation not in rule["aggregations"]:
            raise ProjectError(
                "Bu grafik için özetleme şunlardan biri olmalı: "
                + ", ".join(AGGREGATION_NAMES[a] for a in rule["aggregations"])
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
                    "Harita tek parça çizilir; bölme, ağırlık ve boyut sütunu kullanılamaz."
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
                    "Ülke sınırlı harita yalnız ülke adı sütunu ister. Öbür alanları boş bırak."
                )
            if not self.geo_world and not self.geometry and (not self.x or not self.y):
                raise ProjectError(
                    "Harita için bir geometri sütunu ya da enlem ve boylam seç."
                )
            if self.kind in ("map-connection", "map-flow"):
                if self.geometry:
                    raise ProjectError(
                        "Bağlantı haritası başlangıç ve varış noktalarının enlem ve boylamını ister."
                    )
                expected = 2 if self.kind == "map-connection" else 3
                if len(self.columns) != expected:
                    raise ProjectError(
                        "Varış noktası için iki sütun seç: boylam ve enlem. Akış haritası bir de büyüklük ister."
                    )
                if self.geo_measure:
                    raise ProjectError(
                        "Bu harita ayrı bir ölçüm istemez. Büyüklük sütununu seç."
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
                raise ProjectError(
                    "Bölge haritası sınır çizimi ve oran için bölen sütun ister."
                )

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
                    "Eşikler küçükten büyüğe, birbirinden farklı en fazla 9 sayı olmalı."
                )
            if (
                self.kind == "map-choropleth"
                and self.geo_classification == "manual"
                and not self.geo_thresholds
            ):
                raise ProjectError("Renk aralıkları için en az bir sınır yaz.")
            if self.kind == "map-choropleth" and not 2 <= self.bins <= 10:
                raise ProjectError("Renk sayısı 2 ile 10 arasında olmalı.")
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
            raise ProjectError("Grafiğe girecek sütunları seç.")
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
                "Bu grafik ortalamanın hata payını gösterir. Özetleme olarak ortalama seç."
            )
        if self.kind == "missing-pattern" and not self.columns:
            raise ProjectError("Eksiklik deseni sütunlarını seç.")
        if self.kind == "stem-leaf" and self.group:
            raise ProjectError(
                "Gövde-yaprak grafiği gruplara ayrılamıyor. Grup seçimini kaldır ya da veriyi filtrele."
            )
        if self.kind == "dot-matrix" and not self.group:
            raise ProjectError("Nokta matrisi kategori (grup) sütunu ister.")
        if self.facet and self.kind not in DISTRIBUTION_KINDS + MULTIVARIATE_KINDS + (
            "histogram",
            "box",
        ):
            raise ProjectError("Bu grafik panellere ayrılamıyor.")
        if self.kind in MULTIVARIATE_KINDS:
            if self.kind in (
                "pair",
                "parallel",
                "grouped-heatmap",
                "clustered-heatmap",
            ):
                if not 2 <= len(self.columns) <= 6:
                    raise ProjectError(
                        "2–6 sütun seç; ikili grafik en çok 36 kutu çizer."
                    )
            elif self.kind in ("candlestick", "ohlc", "kama"):
                if len(self.columns) != 4:
                    raise ProjectError(
                        "Bu grafik dört sayı sütunu ister: açılış, en yüksek, en düşük, kapanış."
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
                raise ProjectError("Panellere ayıracak sütunu seç.")
            if self.xscale != "linear" or self.yscale != "linear":
                raise ProjectError(
                    "Bu grafikte logaritmik eksen kullanılamaz. Ekseni doğrusal seç."
                )
            if self.bounds:
                raise ProjectError(
                    "Bu grafik yakınlaştırılamaz. Bir aralığa bakmak için veriyi filtrele."
                )
        if self.kind in MULTIVARIATE_KINDS and self.facet and self.kind != "facets":
            raise ProjectError(
                "Bu grafik küçük grafiklere bölünemez. Bölmek için “Küçük grafikler” türünü seç."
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
            raise ProjectError("Boyut, panel ya da ısı haritası yöntemi geçersiz.")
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
                    "Bu grafik tek parça çizilir; bölme, ağırlık ve logaritmik eksen kullanılamaz."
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
                    "Kategori sütunlarından kurulan hiyerarşi yalnız toplam ya da kayıt sayısı gösterir."
                )
            if required_aggregation and self.aggregation != required_aggregation:
                raise ProjectError(
                    "Bu grafik için özetleme şu olmalı: "
                    + AGGREGATION_NAMES[required_aggregation]
                )
            if self.kind == "radar":
                if (
                    not self.advanced
                    or not 3 <= len(self.columns) <= 6
                    or self.radar_scale != "minmax"
                ):
                    raise ProjectError(
                        "Radar grafiği 3–6 sayısal sütun ve gelişmiş seçim onayı ister. Nokta grafiği daha kolay okunur."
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
                        "Hiyerarşi için 2–4 kategori sütunu seç. Toplam istiyorsan bir de ölçüm seç."
                    )
            elif not self.x or (self.kind != "funnel" and not self.y):
                raise ProjectError(
                    "Bu grafik için yatay ve dikey eksen sütunlarını seç."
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
                raise ProjectError(
                    "Bu grafik ikinci bir kategori ister. “Gruplara ayır” alanından seç."
                )
            for kinds, name in (
                (("treemap", "sunburst", "circle-packing"), "parent"),
                (("sankey", "alluvial"), "target"),
                (("target",), "target"),
                (("waterfall",), "waterfall_role"),
            ):
                if self.kind in kinds and not auto_path and not getattr(self, name):
                    raise ProjectError(
                        {
                            "parent": "Üst parça sütununu seç.",
                            "target": "Hedef sütununu seç.",
                            "waterfall_role": "Adım rolü sütununu seç.",
                        }[name]
                    )
            if self.kind == "funnel" and (
                not self.category_order
                or self.funnel_unit == "people"
                and not self.entity
            ):
                raise ProjectError(
                    "Huni için aşama sırasını yaz. Kişi sayıyorsan kişi sütununu da seç."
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
                    "Bu grafik payları gösterir. Özetleme olarak toplam ya da kayıt sayısı seç."
                )
        if (
            self.missing_category not in ("include", "exclude")
            or self.funnel_unit not in ("people", "events")
            or type(self.advanced) is not bool
            or self.radar_scale != "minmax"
        ):
            raise ProjectError("Eksik kategori, huni ya da radar seçimi geçersiz.")
        if self.weight_type not in ("none", "frequency", "analytic") or bool(
            self.weight
        ) != (self.weight_type != "none"):
            raise ProjectError(
                "Ağırlık sütununu ve türünü birlikte seç. Anket ağırlığı burada kullanılamaz."
            )
        if self.weight and self.kind not in WEIGHT_KINDS:
            raise ProjectError("Bu grafik ağırlık desteklemiyor.")
        if (
            self.normalization not in ("count", "probability", "density", "percent")
            or self.bandwidth not in ("scott", "silverman")
            or self.uncertainty not in ("sd", "se", "ci")
        ):
            raise ProjectError("Ölçek, yumuşatma ya da belirsizlik seçimi geçersiz.")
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

"""The whole project as one Python file or notebook, in the order the work was done.

Hazırlık adımları, kayıtlı grafikler, testler, sütun özetleri ve modeller tek dosyada
birleşir. Python karşılığı olmayan her adım ve sonuç, hem yerinde hem dosyanın başında
açıkça yazar; hiçbir şey sessizce atlanmaz. Uygulama bu kodu çalıştırmaz.
"""

import json
import re
import textwrap
from pathlib import Path

from veri_ufku.exports import analysis_python as analysis
from veri_ufku.exports import cleaning_python as cleaning
from veri_ufku.exports import forecast_python as forecasts
from veri_ufku.exports import image_python as images
from veri_ufku.exports import model_python as models
from veri_ufku.exports import vision_python as vision
from veri_ufku.exports.cleaning_python import NoTranslation, Table, bare, has, plain
from veri_ufku.exports.report_view import _model_name as model_name
from veri_ufku.operations.contracts import active_datasets

UNTRANSLATED = (NoTranslation, KeyError, ValueError, TypeError)
RUNNABLE = ("chart", "analysis", "baseline", "profile", "time_series")
# Sonuç taşımayan kayıtlar: günlükler, planlar ve zaten kaydedilmiş çıktı dosyaları.
BOOKKEEPING = (
    "dashboard",
    "experiment_event",
    "export",
    "mod2_plan",
    "model_choice",
    "preparation",
    "privacy_event",
    "review_event",
    "scientific_report",
    "statistics_trial",
    "test_use",
    "time_series_test_use",
)
RECORD_NAMES = {
    "explanation": "Model açıklaması",
    "learning_lab": "Öğrenme denemesi",
    "monitoring": "Model takibi",
    "neural": "Derin öğrenme çalışması",
    "plugin_result": "Eklenti sonucu",
    "quality": "Veri kalitesi taraması",
    "scenario": "Senaryo denemesi",
    "search": "Model ayarı araması",
    "text_analysis": "Metin incelemesi",
    "time_series": "Zaman serisi çalışması",
    "unsupervised": "Gruplama ya da sıra dışı satır araması",
}
SCHEMA_NAMES = {
    "AudioRun/v1": "Ses çalışması",
    "CodeRun/v1": "Kendi yazdığın kod",
    "GraphRun/v1": "Ağ (graf) çalışması",
    "PatternRun/v1": "Birlikte görülme çalışması",
    "RankingRun/v1": "Sıralama modeli",
    "RecommendationRun/v1": "Öneri modeli",
    "SignalRun/v1": "Sinyal çalışması",
    "StreamRun/v1": "Akan veri çalışması",
    "VisionRun/v1": "Görüntü çalışması",
    "WorkflowRun/v1": "Hazır iş akışı",
}
NO_CODE = "Kodu yok"
RULE = "# " + "-" * 76


class Section:
    """A heading, cells of code lines, and a sentence when there is no code."""

    def __init__(self, title, cells=(), note=""):
        self.title, self.note = title, note
        self.cells = [list(c) for c in cells]


class ProjectScript(cleaning.Script):
    """Cleaning steps of several tables; every table keeps its own variable."""

    def __init__(self, state, path_of):
        super().__init__(state, path_of)
        self.names, self.same, self.missing = {}, {}, []
        self.datasets = {}
        for v in state["datasets"]:
            self.datasets.setdefault(v["dataset_id"], len(self.datasets) + 1)

    def root(self, ident):
        """The first version that holds the same table."""
        while ident in self.same:
            ident = self.same[ident]
        return ident

    def second(self, other):
        return [], self.names[self.root(other["version_id"])]

    def second_of(self, version):
        spec = (self.made.get(version["version_id"]) or {}).get("spec") or {}
        if spec.get("kind") not in cleaning.TWO_TABLES:
            return None
        ident = (spec.get("parameters") or {}).get("secondary_version_id")
        return self.versions.get(ident)

    def ordered(self, wanted):
        """Every version the wanted ones are built from, sources first."""
        order, seen = [], set()

        def visit(version):
            if version is None or version["version_id"] in seen:
                return
            seen.add(version["version_id"])
            visit(self.second_of(version))
            visit(cleaning.parent_of(self.versions, version))
            order.append(version)

        for ident in wanted:
            visit(self.versions[ident])
        return order

    def source_name(self, version):
        source = next(
            (
                s
                for s in self.state.get("sources", [])
                if s["id"] == version.get("source_id")
            ),
            {},
        )
        return plain(Path(source.get("path") or "").name) or "içe aktarılan veri"

    def build(self, wanted, active):
        order = self.ordered(wanted)
        for v in order:
            parent = cleaning.parent_of(self.versions, v)
            if parent and self.unchanged(parent, v):
                self.same[v["version_id"]] = parent["version_id"]
        kept = {self.root(i) for i in wanted}
        children = {}
        for v in order:
            if v["version_id"] in self.same:
                continue
            if second := self.second_of(v):
                kept.add(self.root(second["version_id"]))
            if parent := cleaning.parent_of(self.versions, v):
                children.setdefault(self.root(parent["version_id"]), []).append(v)
        kept |= {i for i, made in children.items() if len(made) > 1}
        active = {self.root(i) for i in active}
        sections, count = [], 0
        for v in order:
            ident = v["version_id"]
            if ident in self.same:
                continue
            parent = cleaning.parent_of(self.versions, v)
            before = self.root(parent["version_id"]) if parent else None
            if before is None or before in kept:
                count += 1
                var = "veri" if count == 1 else f"veri_{count}"
                if before is None:
                    cell = cleaning.read_source(self.state, v, self.path_of, var)
                    if v.get("derived_analysis"):
                        cell.insert(
                            0,
                            "# Bu tablo bir model sonucundan oluştu; onu üreten hesabın kodu yok.",
                        )
                        self.missing.append(
                            f"Model sonucundan oluşan tablo ({var}): kaydedilen kopyası okunuyor"
                        )
                    title = f"Veri: {self.source_name(v)}"
                else:
                    cell = [f"{var} = {self.names[before]}"]
                    title = f"Veri: {self.names[before]} tablosundan devam"
                sections.append(Section(f"{title} → {var}", [cell]))
                section = sections[-1]
            else:
                var = self.names[before]
                section = next(s for s in sections if s.title.endswith(f"→ {var}"))
            self.names[ident] = var
            if parent:
                skipped = self.skipped
                lines = self.step(self.versions[before], v, var)
                if self.skipped > skipped:
                    self.missing.append(
                        lines[1].removeprefix("# ")
                        + ": sonucu, uygulamanın kaydettiği dosyadan okunuyor"
                    )
                section.cells.append(lines[1:])
            if ident in kept or ident in active:
                table = Table(v)
                end = [
                    f"# Uygulamadaki sonuç: {table.rows} satır, {len(table.columns)} sütun",
                    f'print("{var}:", {var}.height, "satır,", {var}.width, "sütun")',
                ]
                if ident in active:
                    end.append(f"print({var}.head())")
                section.cells.append(end)
        return sections


IMAGE_TASKS = {
    "scan": "Görüntüleri denetleme",
    "classification": "Sınıf tahmini",
    "transfer": "Kayıtlı modelden devam",
    "detection": "Nesne bulma",
    "segmentation": "Bölgelere ayırma",
}


def record_kind(record):
    skip = ("id", "dataset_version_ids", "seed", "capability_id")
    kind = next((k for k in record if k not in skip), "")
    if kind == "neural" and record["neural"].get("schema") == "VisionRun/v1":
        return "vision"
    return kind


def record_name(kind, record):
    if kind == "chart":
        return f"{analysis.chart_name(record['chart'])}"
    if kind == "analysis":
        return plain(record["analysis"].get("method_label") or "İstatistik testi")
    if kind == "baseline":
        run = record["baseline"]
        name = model_name(run.get("selected_model") or run.get("baseline"))
        return plain(name[:1].upper() + name[1:])
    if kind == "profile":
        return "Sütun özeti: " + plain(record["profile"].get("column_name") or "")
    if kind == "time_series" and forecasts.translatable(record[kind]):
        run = record[kind]
        name = run["advanced"]["spec"]["method"].upper() + " ile tahmin"
        return name + (", son sınav" if run["mode"] == "final" else "")
    if kind == "vision":
        run = record["neural"]
        name = IMAGE_TASKS.get(run["vision_spec"]["task"], "Görüntü çalışması")
        if run["vision_spec"].get("network") == "large":
            name += " (büyük CNN)"
        review = run.get("mode") == "annotation_revision"
        return f"{name}, etiket onayı" if review else name
    if record.get("capability_id") == "dataset.missing_impact":
        return "Boş satırları çıkarmanın etkisi"
    value = record.get(kind)
    schema = value.get("schema") if isinstance(value, dict) else None
    return SCHEMA_NAMES.get(schema) or RECORD_NAMES.get(kind, "Kayıtlı sonuç")


class Results:
    """Sections for saved results; asks `tables` for the variable of each version."""

    def __init__(self, state, load_run):
        self.state, self.load_run = state, load_run
        self.versions = {v["version_id"]: v for v in state["datasets"]}
        self.runs = {}

    def run_of(self, record):
        ident = record["id"]
        if ident not in self.runs:
            self.runs[ident] = self.load_run(record)
        return self.runs[ident]

    def version_of(self, kind, record):
        value = record[kind]
        return value.get("dataset_version") or record["dataset_version_ids"][0]

    def body(self, kind, record, var, number=0):
        """Code lines of one record; NoTranslation when it has no equivalent."""
        version = self.versions[self.version_of(kind, record)]
        table = Table(version)
        if kind == "chart":
            return analysis.chart_code(record["chart"], table, var, number)
        if kind == "analysis":
            return analysis.test_code(record["analysis"], table, var)
        if kind == "profile":
            return analysis.profile_code(record["profile"], table, var)
        if kind == "time_series" and forecasts.translatable(record[kind]):
            parts = forecasts.cells(record[kind], table.names, var)
            return [line for part in parts for line in [*part, ""]][:-1]
        raise NoTranslation

    def model(self, record, var):
        run = self.run_of(record)
        if run.get("uncertainty"):
            raise NoTranslation
        version = self.versions[run["dataset_version"]]
        script = models.ModelScript(
            run, version["import_metadata"]["columns"], source=var
        )
        notes, words, parts = script.parts()
        return dict(
            seed=script.seed(),
            notes=notes,
            words=words,
            parts=parts,
            mode=run["mode"],
            version=run["dataset_version"],
        )

    def runnable(self, kind, record):
        try:
            if kind == "baseline":
                self.model(record, "veri")
            else:
                self.body(kind, record, "veri")
        except UNTRANSLATED:
            return False
        return True


LAST_EXAM = "# Son sınav bir kez yapılır; model seçimi bitince alttaki satırı aç."


def with_final(development, final):
    """The last exam of the same model joins its training section."""
    results = development["parts"][4]
    cut = results.index(LAST_EXAM)
    exam = final["parts"][4]
    return [*results[:cut], *exam[next(i for i, s in enumerate(exam) if s) :]]


def unnumbered(lines):
    """ "# 3. Model: …" is a step of the single-model file; here sections have the numbers."""
    return [re.sub(r"^# [1-5]\. ", "# ", line) for line in lines]


def model_cells(model, before, label):
    """Cells of one model; what the model just above already defined is not repeated."""
    cells = []
    same = before and all(before[k] == model[k] for k in ("seed", "words", "version"))
    data, splits, training, scores, results = model["parts"]
    head = [model["seed"]]
    if same and before["parts"][:2] == model["parts"][:2]:
        cells.append([f"# Veri ve bölme, {label} ile aynı; X, y ve parçalar hazır."])
    else:
        if model["words"]:
            head += ["", "", *model["words"].split("\n"), "", ""]
        cells += [head, data, splits]
    cells.append([*model["notes"], *training])
    if not (same and before["parts"][3] == scores):
        cells.append(scores)
    cells.append(results)
    return [trim(unnumbered(c)) for c in cells]


def trim(lines):
    lines = list(lines)
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def compose(state, path_of, load_run):
    """(sections, missing items): the whole project in saved order."""
    results = Results(state, load_run)
    records, active = [], [v["version_id"] for v in active_datasets(state)]
    wanted = list(active)
    for record in state["results"]:
        kind = record_kind(record)
        if kind in BOOKKEEPING:
            continue
        if kind == "vision":
            # Etiket onayı bir hesap değildir; kişinin kararıdır.
            review = record["neural"].get("mode") == "annotation_revision"
            records.append((kind, record, not review))
            continue
        ok = kind in RUNNABLE and results.runnable(kind, record)
        records.append((kind, record, ok))
        if ok:
            wanted.append(results.version_of(kind, record))
    tables = ProjectScript(state, path_of)
    order = {v["version_id"]: i for i, v in enumerate(state["datasets"])}
    wanted = sorted(dict.fromkeys(wanted), key=order.get)
    sections = tables.build(wanted, active)
    missing, repeated = list(tables.missing), 0
    counts, seen, previous = {}, {}, None
    titles = dict(
        chart="Grafik",
        analysis="Test",
        profile="Özet",
        baseline="Model",
        vision="Görüntü",
    )
    built = {}
    for kind, record, ok in records:
        label = titles.get(kind, "Sonuç")
        if kind == "time_series" and ok:
            label = "Tahmin"
        name = record_name(kind, record)
        if kind == "vision" and ok:
            run = record["neural"]
            source = images.image_source(
                state, results.versions[run["dataset_version"]], path_of
            )
            trained = vision.translatable(run)
            labels = [r["annotation"]["label"] for r in run["images"]] * trained
            key = json.dumps([name, run["vision_spec"], source[0]["id"], labels])
            if key in seen:
                repeated += 1
                continue
            seen[key] = True
            counts[label] = number = counts.get(label, 0) + 1
            title = f"{label} {number}: {name}"
            note = ""
            if run["vision_spec"]["task"] != "scan" and not trained:
                note = "Yalnız görüntülerin hazırlığı var; eğitimin ve sonucun Python karşılığı hazır değil."
                missing.append(f"{title}: eğitimin kodu yok, görüntü hazırlığı var")
            cells = images.run_cells(source, run["vision_spec"], number)
            if trained:
                cells += vision.training_cells(run, number)
            sections.append(Section(title, cells, note))
            previous = None
            continue
        if not ok:
            counts[label] = counts.get(label, 0) + 1
            title = f"{label} {counts[label]}: {name}"
            missing.append(f"{title}: kodu yok")
            sections.append(
                Section(
                    title,
                    note=f"{NO_CODE}: bu sonucun Python karşılığı hazır değil. Kaydı uygulamada, projede durur.",
                )
            )
            previous = None
            continue
        var = tables.names[tables.root(results.version_of(kind, record))]
        if kind == "baseline":
            model = results.model(record, var)
            key = json.dumps([model["mode"], model["parts"], model["words"]])
            if key in seen:
                repeated += 1
                continue
            seen[key] = True
            same = json.dumps([model["parts"][:4], model["words"], model["seed"]])
            twin = built.get(same)
            if model["mode"] == "final" and twin and LAST_EXAM in twin[0]["parts"][4]:
                twin[1].cells[-1] = trim(unnumbered(with_final(twin[0], model)))
                continue
            counts[label] = counts.get(label, 0) + 1
            title = f"{label} {counts[label]}: {name}"
            cells = model_cells(
                model, previous and previous[0], previous and previous[1]
            )
            sections.append(Section(title, cells))
            previous = model, f"Model {counts[label]}"
            built[same] = model, sections[-1]
            continue
        lines = results.body(kind, record, var)
        key = (var, *lines)
        if key in seen:
            repeated += 1
            continue
        seen[key] = True
        counts[label] = counts.get(label, 0) + 1
        number = counts[label]
        if kind == "chart":
            name = analysis.chart_title(
                record["chart"],
                Table(results.versions[results.version_of(kind, record)]),
            )
        sections.append(
            Section(
                f"{label} {number}: {name}",
                [results.body(kind, record, var, number)],
            )
        )
        previous = None
    return sections, missing, repeated


def preamble(sections):
    """(import lines, helper texts, packages) for the whole file."""
    code = bare(joined(sections))
    texts, used = {}, []
    for source, starts in (
        (cleaning.HELPERS, ("Veri: ",)),
        (analysis.HELPERS, ("Grafik ", "Test ", "Özet ")),
        (models.HELPERS, ("Model ",)),
        (images.HELPERS, ("Görüntü ",)),
        (vision.HELPERS, ("Görüntü ",)),
        (forecasts.HELPERS, ("Tahmin ",)),
    ):
        texts.update(source)
        part = bare(joined(s for s in sections if s.title.startswith(starts)))
        used += [n for n in source if n not in used and has(part, n)]
    if "ölçümler" in used and "sonlu" not in used:
        used.append("sonlu")
    helpers = [texts[n].strip("\n") for n in texts if n in used]
    if fixed := images.constants(code + "\n".join(bare(h) for h in helpers)):
        helpers.insert(0, "\n".join(fixed))
    if fixed := forecasts.constants("\n".join(bare(h) for h in helpers)):
        helpers.insert(0, "\n".join(fixed))
    whole = "\n".join(bare(h) for h in helpers) + "\n" + code
    first, third, packages = models.model_imports(whole)
    plains = [
        i for i in cleaning.imports_for(whole) if i and i != "import polars as pl"
    ]
    if has(whole, "combinations"):
        plains.append("from itertools import combinations")
    standard, pillow = images.image_imports(whole)
    if has(whole, "copy"):
        standard.append("import copy")
    first = list(dict.fromkeys([*first, *plains, *standard]))
    first.sort(key=lambda i: (i.startswith("from"), i))
    needed = ["polars"]
    common = []
    for module, name, package in (
        ("import matplotlib.pyplot as plt", "plt", "matplotlib"),
        ("import numpy as np", "np", "numpy"),
        ("import pandas as pd", "pd", "pandas"),
        ("import polars as pl", "pl", ""),
        ("from scipy import stats", "stats", "scipy"),
    ):
        if name == "pl" or has(whole, name):
            common.append(module)
            if package:
                needed.append(package)
    if pillow:
        common = [
            *[c for c in common if c[:4] != "from"],
            *pillow,
            *[c for c in common if c[:4] == "from"],
        ]
        needed.append("pillow")
    if any("sklearn" in i for i in third):
        needed.append("scikit-learn")
    needed += [p for p in packages if p in ("catboost", "lightgbm", "xgboost")]
    if network := forecasts.torch_imports(whole):
        third += network
        needed.append("torch")
    return [*first, *([""] if first else []), *common, *third], helpers, needed


def joined(sections):
    return "\n".join(line for s in sections for c in s.cells for line in c)


def about(state, missing, repeated, charts, packages):
    """Plain sentences for the top of the file: [(text, bullet items)]."""
    lines = [
        "Veri_Ufku'daki projenin Python karşılığı: veri hazırlığı, sonra kayıtlı grafikler, testler ve modeller.",
        "Gerekli paketler: pip install " + " ".join(packages),
        "Veri bu dosyanın içinde değildir; aşağıdaki yollardan okunur. Dosyaları taşırsan yolları düzelt.",
    ]
    if charts:
        lines.append(
            "Grafikler, kodu çalıştırdığın klasöre kaydedilir: grafik_1.png gibi."
        )
    if repeated:
        lines.append(
            f"Aynı ayarlarla yeniden kaydedilmiş {repeated} sonuç bir kez yazıldı."
        )
    title = plain(state.get("name") or "Veri_Ufku projesi")
    return title, lines, missing


class Project:
    """Both files from one composition."""

    def __init__(self, state, path_of, load_run):
        self.sections, missing, repeated = compose(state, path_of, load_run)
        self.imports, self.helpers, packages = preamble(self.sections)
        self.charts = "matplotlib" in packages
        self.title, self.about, self.missing = about(
            state, missing, repeated, self.charts, packages
        )

    def python(self):
        out = [f"# {self.title}", "#"]
        for line in self.about:
            # The install command stays on one line, so it can be copied.
            out += [line] if "pip install" in line else textwrap.wrap(line, 78)
        out = [*out[:2], *[f"# {line}" for line in out[2:]], "#"]
        if self.missing:
            out += [
                "# Python karşılığı olmayanlar:",
                *[f"# - {m}" for m in self.missing],
            ]
        else:
            out.append("# Projedeki bütün adımların ve sonuçların kodu bu dosyada.")
        out += ["", *self.imports]
        for text in self.helpers:
            out += ["", "", *text.split("\n")]
        if self.helpers:
            out.append("")
        for s in self.sections:
            out += ["", RULE, f"# {s.title}", RULE]
            if s.note:
                out.append(f"# {s.note}")
            for i, cell in enumerate(s.cells):
                gap = 2 if defines(cell) or i and defines(s.cells[i - 1]) else 1
                out += ([""] * gap if i else []) + cell
            if s.title.startswith("Grafik ") and s.cells:
                out.append("plt.close(fig)")
        return "\n".join(out) + "\n"

    def notebook(self):
        cells = []

        def add(kind, text):
            cell = dict(
                cell_type=kind,
                id=f"hucre-{len(cells) + 1}",
                metadata={},
                source=text.splitlines(keepends=True),
            )
            if kind == "code":
                cell.update(execution_count=None, outputs=[])
            cells.append(cell)

        head = [f"# {self.title}", *self.about]
        if self.missing:
            items = "\n".join(f"- {m}" for m in self.missing)
            head.append("**Python karşılığı olmayanlar:**\n\n" + items)
        else:
            head.append("Projedeki bütün adımların ve sonuçların kodu bu dosyada.")
        add("markdown", "\n\n".join(head))
        add("code", "\n".join(self.imports))
        if self.helpers:
            add("code", "\n\n\n".join(self.helpers))
        for s in self.sections:
            note = f"\n\n{s.note}" if s.note else ""
            add("markdown", f"## {s.title}{note}")
            for cell in s.cells:
                add("code", "\n".join(cell))
        book = dict(
            cells=cells,
            metadata=dict(
                kernelspec=dict(
                    display_name="Python 3", language="python", name="python3"
                ),
                language_info=dict(name="python"),
            ),
            nbformat=4,
            nbformat_minor=5,
        )
        return json.dumps(book, ensure_ascii=False, indent=1) + "\n"


def defines(cell):
    return any(line.startswith(("def ", "class ")) for line in cell)

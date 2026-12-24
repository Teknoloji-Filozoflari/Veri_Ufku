"""Durable finding notebook surface for every stage.

The notebook is a permanent panel on the bottom drawer. Findings are written
into the open project's draft and persisted through the existing ProjectStore
transaction; this controller never writes a file of its own and never changes
the dataset.
"""

import shutil
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from veri_ufku.exports.plain_records import (
    NOTE_METHOD,
    plain_method,
    plain_result,
)
from veri_ufku.storage import finding_store as storage
from veri_ufku.storage.project_model import ProjectError, decode, encode, uid

NOTE_TITLE_MAX = 120
# Rapor taslağında adımların sırası: Veri Yolculuğu (Temizle, Keşfet'ten önce).
JOURNEY_ORDER = (
    "veri",
    "incele",
    "hazirla",
    "gorsellestir",
    "istatistik",
    "model",
    "raporla",
)


def notebook_sections(rows):
    """Defterim kayıtlarını yolculuk sırasına göre, eskiden yeniye gruplar."""
    sections = []
    for stage in JOURNEY_ORDER:
        entries = [row for row in rows if row["stage"] == stage]
        entries.sort(key=lambda row: row["created_at"])
        if entries:
            sections.append(
                dict(
                    stage=stage,
                    label=storage.STAGE_LABELS[stage],
                    number=JOURNEY_ORDER.index(stage) + 1,
                    entries=entries,
                )
            )
    return sections


def notebook_markdown(title, sections):
    """Defterden okunur bir Markdown rapor taslağı; yeni sayı üretmez."""
    lines = [f"# {title or 'Adsız proje'}", ""]
    if not sections:
        lines += ["_Defter boş: henüz not ya da bulgu yok._", ""]
    for section in sections:
        lines += [f"## {section['number']}. {section['label']}", ""]
        for row in section["entries"]:
            note = row["method"] == NOTE_METHOD
            stale = " _(güncel değil: veri sürümü değişti)_" if row["stale"] else ""
            if note:
                body = row["interpretation"].strip() or row["question"]
                lines.append(f"- {body.replace(chr(10), chr(10) + '  ')}{stale}")
                continue
            lines.append(f"- **{row['question']}**{stale}")
            if row.get("image_ref"):
                lines.append(f"\n  ![{row['question']}]({row['image_ref']})\n")
            lines.append(f"  - Yöntem: {row.get('method_plain') or row['method']}")
            if row["result"]:
                lines.append(f"  - Sonuç: {row.get('result_plain') or row['result']}")
            if row["interpretation"]:
                lines.append(f"  - Yorum: {row['interpretation']}")
            if row["decision"]:
                lines.append(f"  - Karar: {row['decision']}")
        lines.append("")
    lines += [
        "---",
        "_Bu taslak Defterim kayıtlarından derlendi; analizler yeniden hesaplanmadı._",
        "",
    ]
    return "\n".join(lines)


class FindingsController(QObject):
    changed = Signal()
    drawerRequested = Signal(str)

    def __init__(self, projects, data, parent=None):
        super().__init__(parent)
        self.projects = projects
        self.data = data
        self._error = ""
        self._stage = storage.STAGES[0]
        projects.changed.connect(self.changed)

    def _current_version(self):
        """The dataset version the workspace is currently showing."""
        try:
            dataset = self.data.dataset()
        except (AttributeError, KeyError, TypeError):
            dataset = None
        return (dataset or {}).get("version_id")

    def _chart_images(self):
        """result_id → kayıtlı grafik PNG yolu (deftere iğnelenen grafikler için)."""
        store = getattr(self.projects, "store", None)
        if store is None:
            return {}
        out = {}
        for record in self.projects.draft.get("results") or []:
            uri = ((record.get("chart") or {}).get("artifact_uris") or {}).get("png")
            if not uri:
                continue
            try:
                path = store.path(uri)
            except (ProjectError, ValueError, TypeError, OSError):
                continue
            if path.is_file():
                out[record["id"]] = str(path)
        return out

    # --- read surface -----------------------------------------------------
    def _rows(self):
        rows = storage.rows(self.projects.draft)
        current = self._current_version()
        images = self._chart_images()
        for row in rows:
            row["image"] = images.get(row.get("result_source") or "", "")
            row["method_plain"] = plain_method(row["method"])
            row["result_plain"] = plain_result(row["stage"], row["result"])
            if row["method"] == NOTE_METHOD:
                continue
            versions = row["dataset_version_ids"]
            if current and versions and current not in versions:
                row["stale"] = True
                row["stale_reason"] = "Çalışma alanındaki veri sürümü değişti."
        return rows

    findings = Property("QVariantList", lambda s: s._rows(), notify=changed)
    count = Property(int, lambda s: len(s._rows()), notify=changed)
    staleCount = Property(
        int, lambda s: sum(1 for row in s._rows() if row["stale"]), notify=changed
    )
    stages = Property(
        "QVariantList",
        lambda s: [
            dict(id=stage, label=storage.STAGE_LABELS[stage])
            for stage in storage.STAGES
        ],
        constant=True,
    )
    currentStage = Property(str, lambda s: s._stage, notify=changed)
    errorText = Property(str, lambda s: s._error, notify=changed)
    summaryText = Property(str, lambda s: s._summary(), notify=changed)

    def _summary(self):
        rows = self._rows()
        notes = sum(1 for row in rows if row["method"] == NOTE_METHOD)
        text = f"{notes} not · {len(rows) - notes} bulgu"
        stale = sum(1 for row in rows if row["stale"])
        if stale:
            text += f" · {stale} güncel değil"
        return text

    available = Property(bool, lambda s: s.projects.opened, notify=changed)
    notebookSections = Property(
        "QVariantList", lambda s: notebook_sections(s._rows()), notify=changed
    )
    # Yolculuk şeridindeki ✓ işaretleri: deftere not ya da bulgu düşülen adımlar.
    stagesWithEntries = Property(
        "QVariantList",
        lambda s: sorted({row["stage"] for row in s._rows()}),
        notify=changed,
    )

    def _title(self):
        try:
            return self.projects.name
        except AttributeError:
            return ""

    @Slot(result=str)
    def notebookMarkdown(self):
        return notebook_markdown(self._title(), notebook_sections(self._rows()))

    @Slot(str, result=bool)
    def exportNotebook(self, destination):
        """Rapor taslağını kullanıcının seçtiği .md dosyasına yazar."""
        try:
            url = QUrl(destination)
            path = Path(url.toLocalFile() if url.isLocalFile() else destination)
            if path.suffix.lower() != ".md":
                path = path.with_suffix(".md")
            sections = notebook_sections(self._rows())
            # İğnelenen grafikler raporun yanındaki klasöre kopyalanır.
            folder = path.with_name(path.stem + "_gorseller")
            for section in sections:
                for index, row in enumerate(section["entries"]):
                    if not row.get("image"):
                        continue
                    folder.mkdir(exist_ok=True)
                    name = f"{section['number']}-{index + 1}.png"
                    shutil.copyfile(row["image"], folder / name)
                    row["image_ref"] = f"{folder.name}/{name}"
            path.write_text(
                notebook_markdown(self._title(), sections), encoding="utf-8"
            )
            self._error = ""
            self.changed.emit()
            return True
        except OSError as error:
            self._error = f"Taslak kaydedilemedi: {error}"
            self.changed.emit()
            return False

    @Slot(str, result=str)
    def preview(self, stage):
        """Computed result preview for a stage; never invented by hand."""
        if stage not in storage.STAGES:
            return storage.NOT_RECORDED
        summary = storage._record_summary(
            self.projects.draft, stage, self._current_version()
        )
        return summary["text"]

    @Slot(str, result=str)
    def stageLabel(self, stage):
        return storage.STAGE_LABELS.get(stage, stage)

    # --- write surface ----------------------------------------------------
    def _require_project(self):
        if not self.projects.opened:
            raise ProjectError("Bulgu eklemek için önce bir proje aç.")
        if self.projects.readOnly:
            raise ProjectError("Bu proje salt okunur; bulgu eklenemez.")

    @Slot(str, str, str, str, str, result=bool)
    def add(self, stage, question, method, interpretation="", decision=""):
        """Create a finding from the stage's current recorded run."""
        try:
            self._require_project()
            draft = self.projects.draft
            finding = storage.create(
                draft,
                stage,
                question,
                method,
                interpretation=interpretation,
                decision=decision,
                version=self._current_version(),
            )
            storage.append(draft, finding)
            self._error = ""
            self.projects.changed.emit()
            self.projects.save()
            self.changed.emit()
            return True
        except (ProjectError, ValueError, TypeError, KeyError) as error:
            self._error = str(error)
            self.changed.emit()
            return False

    @Slot(str, str, result=bool)
    def addNote(self, stage, text):
        """Defterim: serbest not, bulgu kaydına "Not" yöntemiyle yazılır.

        İlk satır başlık (soru alanı), metnin tamamı yorum alanıdır. Ayrı bir
        proje şeması gerekmez; notlar bulgularla birlikte rapora girer.
        """
        body = (text or "").strip()
        if not body:
            self._error = "Not boş olamaz."
            self.changed.emit()
            return False
        first = body.splitlines()[0].strip()
        if len(first) > NOTE_TITLE_MAX:
            first = first[: NOTE_TITLE_MAX - 1].rstrip() + "…"
        stage = stage if stage in storage.STAGES else self._stage
        return self.add(stage, first, NOTE_METHOD, body, "")

    @Slot(result=bool)
    def addMissingImpact(self):
        """Turn the "if I delete the missing rows" preview into a durable finding.

        The preview is read-only: nothing is deleted here. The computed impact
        becomes a recorded result and a finding bound to the current data version.
        """
        try:
            self._require_project()
            impact = dict(self.data.missingImpact or {})
            if not impact.get("dataset_version"):
                raise ProjectError("Önce «silersem etki» önizlemesini hesaplatın.")
            dataset = self.data.dataset()
            if not dataset or impact["dataset_version"] != dataset["version_id"]:
                raise ProjectError("Etki önizlemesi eski veri sürümüne ait; yenile.")
            names = {
                column["id"]: column["name"]
                for column in dataset["import_metadata"]["columns"]
            }
            column = names.get(impact.get("column_id"), "")
            missing_n = int(impact.get("missing_n", 0))
            total_n = int(impact.get("total_n", 0))
            ratio = float(impact.get("lost_ratio", 0.0))
            remaining = int(impact.get("remaining_n", total_n - missing_n))
            self.projects.draft["results"].append(
                dict(
                    id="result:" + uid(),
                    dataset_version_ids=[dataset["version_id"]],
                    seed=None,
                    capability_id="dataset.missing_impact",
                    quality=decode(
                        encode(
                            dict(
                                columns=dataset["import_metadata"]["columns"],
                                row_count=total_n,
                                missing_impact=impact,
                            )
                        )
                    ),
                )
            )
            finding = storage.create(
                self.projects.draft,
                "incele",
                f"«{column}» sütunundaki eksik satırlar silinirse ne kaybolur?",
                "Eksik satır silme etki önizlemesi (salt okunur; veri değiştirilmedi)",
                interpretation=(
                    f"{missing_n} / {total_n} satır (%{ratio * 100:.2f}) kaybolur; "
                    f"kalan {remaining}."
                ),
                decision="Karar Hazırla aşamasında verilir.",
                version=dataset["version_id"],
            )
            storage.append(self.projects.draft, finding)
            self._error = ""
            self.projects.changed.emit()
            self.projects.save()
            self.changed.emit()
            return True
        except (ProjectError, ValueError, TypeError, KeyError) as error:
            self._error = str(error)
            self.changed.emit()
            return False

    @Slot(str, result=bool)
    def remove(self, ident):
        """Remove a finding after the user's explicit decision."""
        try:
            self._require_project()
            draft = self.projects.draft
            storage.remove(draft, ident)
            self._error = ""
            self.projects.changed.emit()
            self.projects.save()
            self.changed.emit()
            return True
        except (ProjectError, ValueError, TypeError, KeyError) as error:
            self._error = str(error)
            self.changed.emit()
            return False

    @Slot(str)
    def openFor(self, stage):
        """Open the notebook for a stage and ask the drawer to come forward."""
        if stage in storage.STAGES:
            self._stage = stage
        self.changed.emit()
        self.drawerRequested.emit(self._stage)

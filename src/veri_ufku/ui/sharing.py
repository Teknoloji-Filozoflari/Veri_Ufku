"""Explicit local review/share UI; no server, implicit merge or common project writer."""

import copy
import json
import threading
from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from veri_ufku.domain.json import parse
from veri_ufku.exports.share_privacy import LIMITATIONS
from veri_ufku.exports.share_worker import worker
from veri_ufku.importers.delimited import Control
from veri_ufku.storage import review_store as storage
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.ui.lifecycle import short_date
from veri_ufku.ui.monitoring import MonitoringController, table_choices
from veri_ufku.ui.record_names import names, numbered


def dump(v):
    return json.dumps(v, ensure_ascii=False, indent=2, default=str)


EXTENSION = ".vushare"
ENTITIES = {"dataset": "Tablo", "operation": "İşlem", "run": "Sonuç"}
CATEGORY_NAMES = {
    "schema": "Tablolar ve sütunlar",
    "operations": "İşlemler",
    "params": "Ayarlar",
    "runs_metrics": "Sonuçlar",
    "learning_notes": "Yorumlar ve notlar",
}
CHANGES = {
    "added": "yalnız ikincide",
    "removed": "yalnız ilkinde",
    "changed": "değişmiş",
}
DECISIONS = {
    "comment": "Yalnız yorum",
    "keep-local": "Benimkini koru",
    "incoming-as-separate-fork": "Geleni ayrı proje olarak aç",
    "defer": "Sonra karar ver",
    "learning-note": "Öğrenme notu",
}
# Kullanıcıya gösterilen sade paylaşım kipleri (ayrıntılı panel üç kipi de açar).
FRIENDLY_MODES = {
    "full-copy": "Tam kopya: veri, defter ve sonuçlar",
    "redacted-sample": "Defter ve gizlenmiş örnek satırlar",
    "metadata-only": "Yalnız defter ve yöntemler (veri dosyası yok)",
}
FINDING_REASONS = {
    "secret-key": "gizli anahtar veya parola alanı",
    "secret-pattern": "gizli anahtar/parola benzeri değer",
    "sensitive-key": "hassas olarak işaretli alan",
    "explicit-sensitive-term": "senin belirttiğin hassas terim",
    "unscannable-binary": "taranamayan ikili içerik",
    "external-location": "bu bilgisayara özgü dosya yolu",
    "pii-pattern": "kişisel veri benzeri değer (e-posta, telefon vb.)",
}


def local_path(url):
    """file:// adresini ya da düz yolu yerel yola çevirir."""
    text = str(url or "").strip()
    if text.startswith("file:"):
        return QUrl(text).toLocalFile()
    return text


def change_text(changes):
    counts = {k: sum(c["change"] == k for c in changes) for k in CHANGES}
    return ", ".join(f"{n} {CHANGES[k]}" for k, n in counts.items() if n) or "aynı"


def human_size(size):
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024


class SharingController(MonitoringController):
    shareChanged = Signal()
    storage = storage
    worker = staticmethod(worker)
    result_kind = "review_event"
    public_report = staticmethod(lambda v: v)

    def __init__(self, *args):
        self._preview = {}
        self._opened = {}
        self._spec = None
        self._io = False
        self._archive = ""
        super().__init__(*args)
        self.changed.connect(self.shareChanged.emit)

    currentRoute = Property("QVariantMap", lambda s: {}, notify=shareChanged)
    models = Property("QVariantList", lambda s: [], notify=shareChanged)
    saved = Property(
        "QVariantList",
        lambda s: (
            [
                dict(
                    id=r["id"],
                    event=r["review_event"],
                    binding=storage.binding_status(
                        r["review_event"], s.projects.draft, s.projects.store.manifest
                    ),
                )
                for r in s.projects.draft["results"]
                if "review_event" in r
            ]
            if s.projects.store
            else []
        ),
        notify=shareChanged,
    )
    outputText = Property(
        str, lambda s: dump(s.result) if s.result else "", notify=shareChanged
    )
    previewText = Property(
        str, lambda s: dump(s._preview) if s._preview else "", notify=shareChanged
    )
    limitations = Property(str, lambda s: "\n".join(LIMITATIONS), constant=True)
    reviewTargets = Property(
        "QVariantList",
        lambda s: s.review_targets(),
        notify=shareChanged,
    )
    commentsText = Property(
        str, lambda s: dump(s.saved) if s.saved else "", notify=shareChanged
    )
    comparison = Property("QVariantMap", lambda s: s._comparison(), notify=shareChanged)
    comments = Property("QVariantList", lambda s: s._comments(), notify=shareChanged)
    errorText = Property(
        str, lambda s: s._error.replace("Monitoring", "Paylaşım"), notify=shareChanged
    )

    previewSummary = Property(
        "QVariantMap", lambda s: s._preview_summary(), notify=shareChanged
    )
    openSummary = Property(
        "QVariantMap", lambda s: s._open_summary(), notify=shareChanged
    )
    savedPath = Property(
        str,
        lambda s: (
            (s.result.get("receipt") or {}).get("path", "")
            if s.result.get("status") == "exported"
            else ""
        ),
        notify=shareChanged,
    )
    restoredPath = Property(
        str,
        lambda s: (
            s.result.get("path", "")
            if s.result.get("status") == "restored-new-fork"
            else ""
        ),
        notify=shareChanged,
    )

    def _preview_summary(self):
        preview = self._preview
        if not preview:
            return dict(ready=False)
        mode = preview.get("mode", "")
        sizes = [v["size"] for v in (preview.get("member_hashes") or {}).values()]
        reasons = sorted(
            {FINDING_REASONS.get(f["reason"], f["reason"]) for f in preview["findings"]}
        )
        lines = [
            "Kapsam: " + FRIENDLY_MODES.get(mode, mode),
            f"{len(sizes)} parça · yaklaşık {human_size(sum(sizes))}",
        ]
        if reasons:
            lines.append(
                f"Tarama {len(preview['findings'])} bulgu buldu: " + "; ".join(reasons)
            )
        else:
            lines.append(
                "Tarama: gizli anahtar ya da kişisel veri benzeri değer bulunmadı."
            )
        if preview["blocked"]:
            lines.append(
                "Bu içerik olduğu gibi paylaşılamaz. Gizli değerleri projeden çıkar "
                "ya da yalnız defter ve yöntemleri paylaş."
            )
        return dict(
            ready=not preview["blocked"],
            blocked=bool(preview["blocked"]),
            pii=bool(preview["pii_found"]),
            mode=mode,
            lines=lines,
        )

    def _open_summary(self):
        opened = self._opened
        if not opened:
            return dict(opened=False)
        manifest = opened["manifest"]
        mode = manifest["mode"]
        lines = [
            "Kapsam: " + FRIENDLY_MODES.get(mode, mode),
            f"{len(manifest['members'])} parça · bütünlük (hash) kontrolü geçti",
        ]
        if manifest["pii_included"]:
            lines.append("Dosyada kişisel veri benzeri değerler bilerek paylaşılmış.")
        return dict(opened=True, restorable=mode == "full-copy", mode=mode, lines=lines)

    @Slot(str, result=str)
    def folderLabel(self, url):
        return Path(local_path(url)).name or local_path(url)

    @Slot(str)
    def prepareShare(self, mode):
        """Seçilen kapsam için gizli/kişisel veri taramalı önizleme hazırlar."""
        if mode not in FRIENDLY_MODES:
            mode = "full-copy"
        if not self.projects.opened:
            self.fail(ProjectError("Önce bir proje aç."))
            return
        self.inspect(self.template(mode))

    @Slot(str, bool, bool)
    def exportTo(self, url, reviewed, allow_pii):
        path = local_path(url)
        if not path:
            self.fail(ProjectError("Kaydedilecek dosya seçilmedi."))
            return
        if not path.endswith(EXTENSION):
            path += EXTENSION
        self.exportBundle(path, reviewed, allow_pii)

    @Slot(str)
    def openFrom(self, url):
        path = local_path(url)
        if not path:
            self.fail(ProjectError("Açılacak dosya seçilmedi."))
            return
        self._archive = path
        self.openBundle(path)

    @Slot(str, str)
    def restoreInto(self, folder_url, name):
        """Açılmış tam kopyayı seçilen klasörde yeni, ayrı bir proje olarak kurar."""
        folder = local_path(folder_url)
        clean = str(name or "").strip()
        if (
            not folder
            or not clean
            or clean in (".", "..")
            or "/" in clean
            or "\\" in clean
        ):
            self.fail(ProjectError("Klasör seç ve geçerli bir proje adı yaz."))
            return
        if not self._archive:
            self.fail(ProjectError("Önce paylaşım dosyasını aç."))
            return
        self.restoreCopy(self._archive, str(Path(folder) / clean), True)

    def review_targets(self):
        known = names(self.projects.draft, table_choices(self.projects.draft))
        return numbered(
            [
                dict(
                    id=k,
                    label="Projenin tamamı"
                    if v["kind"] == "project"
                    else known.get(v["id"], ENTITIES.get(v["kind"], "Kayıt")),
                )
                for k, v in self.projection().get("entities", {}).items()
            ]
        )

    def _comparison(self):
        """What differs between the two opened packages, counted by category."""
        if self.result.get("action") != "diff":
            return {}
        rows = [
            [CATEGORY_NAMES[k], change_text(v)]
            for k, v in self.result["categories"].items()
        ]
        same = not any(self.result["categories"].values())
        return dict(
            headline="İki paket aynı."
            if same
            else "İki paket arasında fark var; hiçbiri birleştirilmedi.",
            rows=[] if same else rows,
            notes=[]
            if self.result["same_origin"]
            else [
                "Paketler iki ayrı projeden; aynı adlı kayıtlar aynı şey olmayabilir."
            ],
        )

    def _comments(self):
        return [
            dict(
                who=row["event"]["author"]
                + " · "
                + short_date(row["event"]["created_at"]),
                note=row["event"]["note"],
                decision=DECISIONS.get(row["event"]["decision"], ""),
            )
            for row in self.saved
            if row["event"].get("kind") == "human-review"
        ]

    def projection(self):
        return self._opened.get("projection") or self._preview.get("projection") or {}

    @Slot(str, result=str)
    def template(self, mode):
        if mode not in ("metadata-only", "redacted-sample", "full-copy"):
            mode = "metadata-only"
        datasets = self.projects.draft["datasets"]
        return dump(
            dict(
                mode=mode,
                version=datasets[-1]["version_id"] if datasets else "",
                rows=10,
                keep_numeric=[],
                sensitive_terms=[],
            )
        )

    @Slot(str)
    def inspect(self, text):
        try:
            value = parse(text)
            self._spec = copy.deepcopy(value)
            self._opened = {}
            self.run(dump(dict(action="preview", spec=value)))
        except (ValueError, TypeError, KeyError) as e:
            self.fail(e)

    @Slot(str, bool, bool)
    def exportBundle(self, destination, reviewed, allow_pii):
        if not self._preview or self._spec is None:
            self.fail(ProjectError("Önce paketi önizle."))
            return
        self.run(
            dump(
                dict(
                    action="bundle",
                    spec=self._spec,
                    destination=destination,
                    preview_hash=self._preview["preview_hash"],
                    reviewed=reviewed,
                    allow_pii=allow_pii,
                )
            )
        )

    @Slot(str)
    def openBundle(self, path):
        self.run(dump(dict(action="open", archive=path)))

    @Slot(str, str)
    def compareBundles(self, left, right):
        self.run(dump(dict(action="diff", left=left, right=right)))

    @Slot(str, str, str, str, str)
    def saveReview(self, target, author, note, checks, decision):
        try:
            self.ready()
            if not self.projection():
                raise ProjectError("Önce bir paket aç ya da kendi paketini önizle.")
            bound = storage.subject(
                self.projection(), target, self._opened.get("fingerprint")
            )
            self.future = self.projects.executor.submit(
                storage.append_review,
                self.projects.store,
                copy.deepcopy(self.projects.draft),
                bound,
                author,
                note,
                parse(checks),
                decision,
            )
            self.projects.dataset_active = True
            self._error = ""
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot(str, str, bool)
    def restoreCopy(self, archive, destination, reviewed):
        try:
            self.ready()
            if not reviewed or not self._opened:
                raise ProjectError(
                    "Önce paketi aç ve içeriğini kontrol ettiğini işaretle."
                )
            self.cancel_event = threading.Event()
            self._io = True
            self.future = self.projects.executor.submit(
                storage.restore,
                archive,
                destination,
                self._opened["fingerprint"],
                Control(cancel=self.cancel_event, budget=self.budget),
            )
            self.projects.dataset_active = True
            self._error = ""
            self.projects.changed.emit()
            self.changed.emit()
        except (ValueError, TypeError, KeyError, OSError) as e:
            self.fail(e)

    @Slot()
    def cancel(self):
        if self._io and self.cancel_event:
            self.cancel_event.set()
        else:
            super().cancel()

    def project_changed(self):
        root = str(self.projects.store.root) if self.projects.store else None
        if root != self._root and not self.busy:
            self._preview = {}
            self._opened = {}
            self._spec = None
        super().project_changed()

    def poll(self):
        if self._io:
            if not self.future or not self.future.done():
                return
            future, self.future = self.future, None
            self._io = False
            try:
                self.result = future.result()
            except Exception as e:
                self.fail(e)
            self.projects.dataset_active = False
            self.projects.changed.emit()
            self.changed.emit()
            return
        old = self.result
        budget_error = (
            self._error
            if self.cancel_time and ("bütçe" in self._error or "bellek" in self._error)
            else ""
        )
        super().poll()
        if budget_error and not self.busy:
            self._error = budget_error
            self.changed.emit()
        if self.result is not old:
            if self.result.get("action") == "preview":
                self._preview = self.result
            if self.result.get("action") == "open":
                self._opened = self.result
            self.changed.emit()

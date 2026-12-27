"""Vision review/export extends existing neural artifacts and immutable ProjectStore."""

import copy
import hashlib
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from veri_ufku.importers.images import annotation, decode_mask
from veri_ufku.modeling.image_edits import DEFAULTS
from veri_ufku.modeling.validation import digest
from veri_ufku.modeling.vision import parse_weights
from veri_ufku.modeling.vision_contracts import KINDS
from veri_ufku.storage.experiment_store import capture
from veri_ufku.storage.neural_store import publish
from veri_ufku.storage.project_model import ProjectError, uid
from veri_ufku.storage.validation_store import prior_uses


def check_review(state, data, schema, reviewer):
    """Onay yalnız adı yazılmış bir kişiyle ve verinin en yeni kaydı üzerinde yapılır."""
    if (
        data["schema"] != schema
        or not isinstance(reviewer, str)
        or not reviewer.strip()
        or len(reviewer) > 200
    ):
        raise ProjectError("Etiketi onaylamak için onaylayan kişinin adını yaz.")
    current = next(
        (
            r["neural"]
            for r in reversed(state["results"])
            if r.get("neural", {}).get("schema") == schema
            and r["neural"]["dataset_version"] == data["dataset_version"]
        ),
        None,
    )
    if not current or current["run_id"] != data["run_id"]:
        raise ProjectError("Bu kayıt eski; onay için listeden en yeni kaydı aç.")


def revise(state, data, result, compat):
    """Etiketi değişen kopyayı yeni bir kayda çevirir; eski modelin sonuçları taşınmaz."""
    result.update(
        run_id="run:" + uid(),
        training_id="run:" + uid(),
        annotation_parent=data["run_id"],
        status="completed",
        mode="annotation_revision",
        epoch=0,
        curves=[],
        metrics={},
        predictions=[],
        model_weights=None,
        runtime=None,
        elapsed_seconds=0,
        prior_test_use_ids=prior_uses(state),
    )
    result["tensor_schema"]["fit_row_ids"] = []
    result.pop("model_kind", None)
    result.pop("model_labels", None)
    result["compat_id"] = digest(compat)
    result["created_at"] = datetime.now(UTC).isoformat()
    result["provenance"].update(
        provenance_id="provenance:" + result["compat_id"],
        parameters_hash=digest(result["annotations"]),
        created_at=result["created_at"],
        scope="Human annotation revision; frozen source/split, fit invalidated",
    )
    result["experiment_capture"] = capture(
        dict(
            annotation_parent=data["run_id"],
            annotations=result["annotations"],
            inherited_source=result["dataset_version"],
        )
    )
    return result


def publish_images(store, state, data, result):
    result["transform"]["preview"] = []
    result["transform"]["excluded_boxes"] = []
    revise(
        state,
        data,
        result,
        dict(
            source=result["snapshot_fingerprint"],
            bundle=result["image_fingerprint"],
            spec=result["vision_spec"],
            annotations=result["annotations"],
            plan=result["plan"],
        ),
    )
    result["warnings"].append(
        "Human annotation revision invalidates previous metrics/model; refit required; original model remains archived."
    )
    return publish(store, state, result), result


def review(store, state, data, row_id, value, reviewer):
    check_review(state, data, "VisionRun/v1", reviewer)
    result = copy.deepcopy(data)
    image = next((r for r in result["images"] if r["row_id"] == row_id), None)
    if image is None:
        raise ProjectError("Seçilen görüntü bu kayıtta bulunamadı.")
    a = annotation(
        dict(
            value,
            status="human",
            reviewer=reviewer,
            reviewed_at=datetime.now(UTC).isoformat(),
        ),
        image["size"],
        result["classes"],
        result["mask_labels"],
    )
    if a["mask"]:
        dataset = next(
            d for d in state["datasets"] if d["version_id"] == data["dataset_version"]
        )
        source = next(r for r in state["sources"] if r["id"] == dataset["source_id"])
        with zipfile.ZipFile(store.path(source["copy_uri"])) as bundle:
            if a["mask"] not in bundle.namelist():
                raise ProjectError(
                    "Yazdığın bölge çizimi dosyası aktarılan görüntüler arasında bulunamadı."
                )
            decode_mask(bundle.read(a["mask"]), image["size"], result["mask_labels"])
    image["annotation"] = a
    result["annotations"][row_id] = a
    return publish_images(store, state, data, result)


def approve_folder_labels(store, state, data, reviewer):
    """Klasör adından gelen bütün önerileri tek kayıtta onaylar; başka etikete dokunmaz."""
    check_review(state, data, "VisionRun/v1", reviewer)
    result = copy.deepcopy(data)
    now = datetime.now(UTC).isoformat()
    waiting = [
        r
        for r in result["images"]
        if r["annotation"]["status"] == "proposed" and r["annotation"]["label"]
    ]
    if not waiting:
        raise ProjectError("Onay bekleyen klasör etiketi yok.")
    for image in waiting:
        a = annotation(
            dict(
                image["annotation"], status="human", reviewer=reviewer, reviewed_at=now
            ),
            image["size"],
            result["classes"],
            result["mask_labels"],
        )
        image["annotation"] = a
        result["annotations"][image["row_id"]] = a
    return publish_images(store, state, data, result)


def export_annotations(data, target):
    rows = []
    for r in data["images"]:
        a = copy.deepcopy(r["annotation"])
        a["reviewer"] = (
            "sha256:" + hashlib.sha256(a["reviewer"].encode()).hexdigest()
            if a["reviewer"]
            else ""
        )
        rows.append(
            dict(
                row_id=r["row_id"],
                source_record_id=r["source_record_id"],
                image_id=r["image_id"],
                member=r["member"],
                sha256=r["sha256"],
                orientation=r["orientation"],
                size=r["size"],
                annotation=a,
                sequence=r["sequence"],
                frame_index=r["frame_index"],
                time_seconds=r["time_seconds"],
                video_source_hash=hashlib.sha256(r["video_source"].encode()).hexdigest()
                if r["video_source"]
                else None,
            )
        )
    payload = dict(
        schema="VisionAnnotations/v1",
        dataset_version=data["dataset_version"],
        source_snapshot_id=data["source_snapshot_id"],
        revision=data["run_id"],
        parent=data.get("annotation_parent"),
        classes=data["classes"],
        mask_labels=data["mask_labels"],
        coordinates="EXIF-oriented half-open XYXY pixels; masks referenced in source snapshot",
        split=data["plan"],
        images=rows,
    )
    write_new(target, payload)


def write_new(target, payload):
    path = Path(target)
    if not path.is_absolute() or path.is_symlink() or path.exists():
        raise ProjectError(
            "Kaydetmek için yeni bir dosya seç; var olan dosyanın üzerine yazılmaz."
        )
    raw = json.dumps(payload, ensure_ascii=False, allow_nan=False, indent=2).encode()
    if len(raw) > 16 * 1024**2:
        raise ProjectError("Kaydedilecek dosya 16 MB sınırını aşıyor.")
    with path.open("xb") as f:
        f.write(raw)


def preparation_note(spec):
    """How the training images were prepared; empty when they were used as they are."""
    used = {k: spec[k] for k in ("crop", *DEFAULTS) if k in spec}
    if used.get("crop") == [0, 0, 1, 1]:
        del used["crop"]
    if not used:
        return ""
    return "; images prepared in this order: " + json.dumps(used, sort_keys=False)


def export_weights(data, target, license_text, dataset_note):
    if (
        data.get("model_kind") not in KINDS
        or not data.get("model_weights")
        or not license_text
        or not dataset_note
    ):
        raise ProjectError(
            "Modeli kaydetmek için sınıf tahmini yapan bir model, lisansı ve hangi görüntülerle eğitildiği gerekir."
        )
    train = set(data["tensor_schema"]["fit_row_ids"])
    catalog = [
        {
            k: r[k]
            for k in ("decoded_sha256", "signature", "group", "subject", "video_source")
        }
        for r in data["images"]
        if r["row_id"] in train
    ]
    for item in catalog:
        for key in ("group", "subject", "video_source"):
            item[key] = (
                hashlib.sha256(item[key].encode()).hexdigest() if item[key] else ""
            )
        item["identity_policy"] = "sha256"
    payload = dict(
        schema="VisionWeights/v1",
        architecture=data["model_kind"],
        size=data["vision_spec"]["size"],
        labels=data["model_labels"],
        weights=data["model_weights"],
        training_catalog=catalog,
        license=license_text,
        training_dataset=dataset_note,
        assumptions=f"Closed local {KINDS[data['model_kind']]} CNN, RGB/255 then mean0.5/std0.5, not ImageNet pretrained; provenance author supplied; no quality guarantee"
        + preparation_note(data["vision_spec"]),
    )
    parse_weights(json.dumps(payload).encode())
    write_new(target, payload)

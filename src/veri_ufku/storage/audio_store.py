"""Ses etiketlerinin insan onayı; aynı değişmez kayıt yolunu kullanır."""

import copy
from datetime import UTC, datetime

from veri_ufku.storage.neural_store import publish
from veri_ufku.storage.project_model import ProjectError
from veri_ufku.storage.vision_store import check_review, revise


def approve_folder_labels(store, state, data, reviewer):
    """Klasör adından gelen bütün önerileri tek kayıtta onaylar; başka etikete dokunmaz."""
    check_review(state, data, "AudioRun/v1", reviewer)
    result = copy.deepcopy(data)
    now = datetime.now(UTC).isoformat()
    waiting = [
        r for r in result["segments"] if r["label_status"] == "proposed" and r["label"]
    ]
    if not waiting:
        raise ProjectError("Onay bekleyen klasör etiketi yok.")
    annotations = result.setdefault("annotations", {})
    for segment in waiting:
        segment["label_status"] = "human"
        annotations[segment["row_id"]] = dict(
            label=segment["label"],
            status="human",
            reviewer=reviewer,
            reviewed_at=now,
        )
    revise(
        state,
        data,
        result,
        dict(
            source=result["snapshot_fingerprint"],
            bundle=result["audio_fingerprint"],
            spec=result["audio_spec"],
            annotations=annotations,
            plan=result["plan"],
        ),
    )
    return publish(store, state, result), result

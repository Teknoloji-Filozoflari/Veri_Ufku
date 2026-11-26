"""Scheduled report refresh witness inside the existing ProjectStore state.

ADR085: there is no operating-system scheduler and no background service. A
schedule is a durable witness that records which report is refreshed, how
often, when it was last refreshed, which report came out of it and its
status. Nothing starts on its own; the user presses "Şimdi yenile" and the
report is regenerated on the spot. The witness lives in the project state, so
no second store is opened.
"""

import copy
from datetime import UTC, datetime, timedelta

from veri_ufku.storage.project_model import ProjectError, entity_id, uid

FREQUENCIES = ("each_open", "daily", "weekly")
FREQUENCY_LABELS = {
    "each_open": "Her açılışta",
    "daily": "Günlük",
    "weekly": "Haftalık",
}
STATUSES = ("idle", "due", "refreshed", "failed")
SCHEMA = "ReportSchedule/v1"
NOTE = (
    "Gerçek zamanlayıcı yok; hiçbir şey otomatik başlamaz. "
    "Yenileme yalnız açık kullanıcı eylemiyle yapılır."
)


def _now():
    return datetime.now(UTC)


def _stamp(value=None):
    if isinstance(value, str):
        return value
    return (value or _now()).isoformat()


def _parse(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def witnesses(state):
    """Raw schedule payloads stored in the project state."""
    out = []
    for record in state.get("results") or []:
        payload = record.get("report_schedule")
        if payload:
            out.append((record["id"], payload))
    return out


def validate_payload(payload):
    """Closed field contract of one refresh witness."""
    if not isinstance(payload, dict) or set(payload) != {
        "schema",
        "report_id",
        "frequency",
        "last_refreshed_at",
        "last_report_id",
        "status",
        "note",
    }:
        raise ProjectError("Yenileme tanığı alanları geçersiz.")
    if payload["schema"] != SCHEMA:
        raise ProjectError("Yenileme tanığı şeması geçersiz.")
    entity_id(payload["report_id"], "result")
    if payload["frequency"] not in FREQUENCIES:
        raise ProjectError("Yenileme sıklığı geçersiz.")
    if payload["status"] not in STATUSES:
        raise ProjectError("Yenileme durumu geçersiz.")
    if payload["last_report_id"] is not None:
        entity_id(payload["last_report_id"], "result")
    for key in ("last_refreshed_at",):
        value = payload[key]
        if value is not None and (not isinstance(value, str) or len(value) > 64):
            raise ProjectError("Yenileme zaman damgası geçersiz.")
    if not isinstance(payload["note"], str) or len(payload["note"]) > 500:
        raise ProjectError("Yenileme notu geçersiz.")
    return payload


def _due(payload, at=None):
    at = at or _now()
    if payload["frequency"] == "each_open":
        return True
    last = _parse(payload["last_refreshed_at"])
    if last is None:
        return True
    days = 1 if payload["frequency"] == "daily" else 7
    return at - last >= timedelta(days=days)


def rows(state, at=None):
    """User-facing rows of every recorded refresh witness."""
    out = []
    for ident, payload in witnesses(state):
        out.append(
            dict(
                id=ident,
                report_id=payload["report_id"],
                frequency=payload["frequency"],
                frequency_label=FREQUENCY_LABELS[payload["frequency"]],
                last_refreshed_at=payload["last_refreshed_at"],
                last_report_id=payload["last_report_id"],
                status=payload["status"],
                note=payload["note"],
                due=_due(payload, at),
            )
        )
    return out


def find(state, ident):
    """Payload of one witness by its record identity."""
    for record_id, payload in witnesses(state):
        if record_id == ident:
            return payload
    return None


def for_report(state, report_id):
    """Payload of the witness that points at the given report."""
    for _, payload in witnesses(state):
        if payload["report_id"] == report_id:
            return payload
    return None


def for_spec(state, spec):
    """Witnesses whose report was built from the same recipe."""
    from veri_ufku.modeling.validation import digest

    target = digest(spec)
    out = []
    records = {r["id"]: r for r in state.get("results") or []}
    for _, payload in witnesses(state):
        record = records.get(payload["report_id"])
        if not record or "scientific_report" not in record:
            continue
        if digest(record["scientific_report"]["spec"]) == target:
            out.append(payload)
    return out


def attach(state, report_id, frequency="each_open"):
    """Record a refresh witness for a report inside the project state."""
    if frequency not in FREQUENCIES:
        raise ProjectError("Yenileme sıklığı geçersiz.")
    entity_id(report_id, "result")
    if not any(
        r["id"] == report_id and "scientific_report" in r
        for r in state.get("results") or []
    ):
        raise ProjectError("Yenileme planı için kayıtlı rapor bulunamadı.")
    existing = for_report(state, report_id)
    if existing is not None:
        existing["frequency"] = frequency
        existing["status"] = "due" if _due(existing) else existing["status"]
        return existing
    payload = dict(
        schema=SCHEMA,
        report_id=report_id,
        frequency=frequency,
        last_refreshed_at=None,
        last_report_id=None,
        status="due",
        note=NOTE,
    )
    validate_payload(payload)
    state.setdefault("results", []).append(
        dict(
            id="result:" + uid(),
            dataset_version_ids=[],
            seed=None,
            capability_id="report.schedule",
            report_schedule=payload,
        )
    )
    return payload


def mark_refreshing(state, ident, at=None):
    """Stamp the start of a refresh so the new report can name the time.

    The stamp is written before the report is produced again, so the
    regenerated report's own pre-report check can say when it was refreshed.
    """
    payload = find(state, ident)
    if payload is None:
        raise ProjectError("Yenileme planı kaydı bulunamadı.")
    payload["last_refreshed_at"] = _stamp(at)
    payload["status"] = "due"
    validate_payload(payload)
    return payload


def record_refresh(state, ident, report_id, at=None):
    """Update the witness after a report was really regenerated."""
    payload = find(state, ident)
    if payload is None:
        raise ProjectError("Yenileme planı kaydı bulunamadı.")
    entity_id(report_id, "result")
    if at is not None:
        payload["last_refreshed_at"] = _stamp(at)
    elif not payload["last_refreshed_at"]:
        payload["last_refreshed_at"] = _stamp()
    payload["last_report_id"] = report_id
    payload["status"] = "refreshed"
    validate_payload(payload)
    return payload


def refresh(store, state, ident, workspace, control=None):
    """Regenerate the scheduled report and stamp the witness.

    The report is produced again from its own recorded recipe; nothing is
    recomputed from the data and no network request is made.
    """
    from veri_ufku.storage import report_builder_store

    payload = find(state, ident)
    if payload is None:
        raise ProjectError("Yenileme planı kaydı bulunamadı.")
    previous = payload["last_refreshed_at"]
    mark_refreshing(state, ident)
    try:
        result = report_builder_store.refresh_report(
            store, state, payload["report_id"], workspace, control
        )
    except BaseException:
        payload["last_refreshed_at"] = previous
        payload["status"] = "failed"
        try:
            store.state = state
            store.save()
        except (OSError, ValueError):
            pass
        raise
    new_state = result["state"]
    record = record_refresh(new_state, ident, result["record_id"])
    store.state = new_state
    store.save()
    return dict(
        state=new_state,
        record_id=result["record_id"],
        refreshed_at=record["last_refreshed_at"],
    )


def summary(state, at=None):
    """One visible line describing the recorded refresh plans."""
    rows_ = rows(state, at)
    if not rows_:
        return "Kayıtlı yenileme planı yok."
    parts = []
    for row in rows_:
        parts.append(
            "{report} · {frequency} · son yenileme {at} · durum {status}".format(
                report=row["report_id"],
                frequency=row["frequency_label"],
                at=row["last_refreshed_at"] or "hiç",
                status=row["status"],
            )
        )
    return " | ".join(parts)


def copy_of(payload):
    return copy.deepcopy(payload)

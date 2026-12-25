"""Rapor öncesi kontrol: dört şema maddesi kayıtlı veriden hesaplanır.

Kontrol yeni sayı üretmez ve yorum eklemez. Yalnızca projede kayıtlı bulgu,
sonuç kaydı, test kullanım defteri ve yenileme tanığını okuyup raporda
görünür bir uyarı listesi üretir. Eksik alan "not_recorded" olarak görünür,
yerine değer konmaz.
"""

import re

from veri_ufku.exports.plain_records import NOTE_METHOD

UNIT_GAP = "bir satırın neyi anlattığı"
CAUSAL_MARKERS = (
    "nedensel",
    "neden",
    "sebep",
    "etkisidir",
    "etkisini",
    "cause",
    "causal",
    "because",
)
UNCERTAINTY_KEYS = ("uncertainty", "interval", "confidence_interval")
UNCERTAINTY_KINDS = ("analysis", "baseline", "model_choice")
STAGE_TITLES = {
    "stale": "Güncel olmayan kayıtlar",
    "explanation": "Eksik açıklamalar",
    "test_usage": "Son sınav verisinin kullanımı",
    "causality": "Neden-sonuç iddiası ve belirsizlik",
}


STALE_TEXT = {
    "dataset_stale": "Tablonun daha yeni bir hâli var; bazı bölümler eski hâline ait.",
    "newer_same_capability_run": "Aynı işlemin daha yeni bir sonucu var.",
    "finding_missing": "Defterdeki bir bulgu artık bulunamıyor.",
}
NEGATIONS = (
    "değildir",
    "değil",
    "kanıtlamaz",
    "göstermez",
    "sayılmaz",
    "etiketlenmez",
    "demek değil",
    "not ",
    "cannot",
)


def _asserted_sentences(text):
    """Olumsuzlayan cümleler ("nedensellik değildir") iddia sayılmaz."""
    return [
        part
        for part in re.split(r"(?<=[.!?])\s+|\n+", text)
        if part and not any(neg in part.lower() for neg in NEGATIONS)
    ]


def causal_claims(spec):
    """User narrative blocks that read as a causal claim."""
    claims = []
    for block in spec["blocks"]:
        if block["kind"] not in ("section", "note", "assumption"):
            continue
        text = " ".join(_asserted_sentences(str(block.get("text") or "")))
        lowered = text.lower()
        markers = sorted({m for m in CAUSAL_MARKERS if m in lowered})
        if markers:
            claims.append(dict(title=block["title"], markers=markers))
    return claims


def analysis_unit(state, finding):
    """Recorded analysis unit of the dataset versions the finding is bound to."""
    datasets = {d["version_id"]: d for d in state.get("datasets") or []}
    for version in finding.get("dataset_version_ids") or []:
        unit = str(datasets.get(version, {}).get("analysis_unit") or "").strip()
        if unit:
            return unit
    return ""


def missing_explanation(state, finding):
    """Fields the schema expects but the notebook record does not carry."""
    missing = []
    note = finding.get("method") == NOTE_METHOD
    if not str(finding.get("method") or "").strip():
        missing.append("yöntem")
    context = finding.get("context") or {}
    counted = re.search(r"\bn=\d|satır \d", str(finding.get("result") or ""))
    if (
        not note
        and not counted
        and context.get("used_n") is None
        and context.get("population_n") is None
    ):
        missing.append("satır sayısı")
    if not analysis_unit(state, finding):
        missing.append(UNIT_GAP)
    if not note and finding.get("result_status") != "recorded":
        missing.append("kayıtlı sonuç")
    return missing


def _record_value(record):
    from veri_ufku.storage.report_builder_store import result_value

    found = result_value(record)
    return found if found else (None, {})


def has_uncertainty(kind, value):
    """Aralık kaydın üst alanlarında ya da testin/ölçünün kendi satırında durabilir."""
    if any(value.get(key) for key in UNCERTAINTY_KEYS):
        return True
    primary = value.get("primary") or {}
    if (primary.get("effect") or {}).get("confidence_interval"):
        return True
    metrics = [
        m for e in value.get("evaluations") or [] for m in e.get("metrics") or []
    ]
    return any(m.get("ci_low") is not None for m in metrics)


def uncertainty_gaps(spec, records):
    """Referenced statistics/model records without a recorded uncertainty field."""
    gaps = []
    for block in spec["blocks"]:
        if "record" not in block:
            continue
        record = records.get(block["record"])
        if not record:
            continue
        kind, value = _record_value(record)
        if kind not in UNCERTAINTY_KINDS:
            continue
        if block["kind"] != "diagnostic" and not has_uncertainty(kind, value):
            gaps.append(
                dict(
                    record_id=record["id"],
                    title=block["title"],
                    kind=kind,
                    detail="güven aralığı ya da başka bir belirsizlik ölçüsü yok.",
                )
            )
    return gaps


def build(state, spec, request, refresh=None):
    """Compute the four pre-report checks from recorded project data."""
    findings = request.get("findings") or {}
    stale = request.get("stale") or []
    records = request.get("records") or {}
    stale_findings = []
    explanation = []
    for ident, finding in findings.items():
        issue = next(
            (
                i
                for i in stale
                if i.get("kind") == "finding_stale" and i.get("id") == ident
            ),
            None,
        )
        if issue:
            stale_findings.append(
                dict(
                    id=ident,
                    question=finding.get("question", ""),
                    stage=finding.get("stage", ""),
                    reason=str(issue.get("current") or ""),
                )
            )
        gaps = missing_explanation(state, finding)
        if gaps:
            explanation.append(
                dict(
                    id=ident,
                    question=finding.get("question", ""),
                    stage=finding.get("stage", ""),
                    missing=gaps,
                )
            )
    other_stale = [
        dict(kind=i.get("kind", ""), id=i.get("id", ""), current=i.get("current"))
        for i in stale
        if i.get("kind") != "finding_stale"
    ]
    uses = list(request.get("test_uses") or [])
    claims = causal_claims(spec)
    gaps = uncertainty_gaps(spec, records)

    stale_items = [
        f"“{f['question']}”: {f['reason']}" for f in stale_findings if f["reason"]
    ]
    stale_items += [
        STALE_TEXT.get(kind, "Bir kaydın daha yeni hâli var.")
        for kind in dict.fromkeys(i["kind"] for i in other_stale)
    ]
    # Tablonun satır anlamı bütün bulgularda ortaktır; bir kez yazmak yeter.
    unit = [f for f in explanation if UNIT_GAP in f["missing"]]
    explanation_items = [
        f"“{f['question']}”: {', '.join(rest)} yazmıyor."
        for f in explanation
        if (rest := [m for m in f["missing"] if m != UNIT_GAP])
    ]
    if unit:
        explanation_items.append(
            "Bir satırın neyi anlattığı (yolcu, sipariş gibi) yazılmamış."
        )
    usage_items = [
        " · ".join(
            part
            for part in (
                str(u.get("run_id") or u.get("id") or ""),
                str(u.get("status") or ""),
                str(u.get("evaluated_at") or u.get("requested_at") or ""),
            )
            if part
        )
        for u in uses
    ]
    causality_items = [
        f"{c['title']}: neden-sonuç bildiren sözcükler var: " + ", ".join(c["markers"])
        for c in claims
    ]
    causality_items += [f"{g['title']}: {g['detail']}" for g in gaps]
    checks = [
        dict(
            code="stale",
            title=STAGE_TITLES["stale"],
            count=len(stale_items),
            items=stale_items,
            empty="Bütün kayıtlar tablonun son hâline ait.",
        ),
        dict(
            code="explanation",
            title=STAGE_TITLES["explanation"],
            count=len(explanation_items),
            items=explanation_items,
            empty="Her bulguda yöntem, satır anlamı ve satır sayısı yazıyor.",
        ),
        dict(
            code="test_usage",
            title=STAGE_TITLES["test_usage"],
            count=len(usage_items),
            items=usage_items,
            empty="Bu projede son sınav verisi henüz kullanılmadı.",
        ),
        dict(
            code="causality",
            title=STAGE_TITLES["causality"],
            count=len(causality_items),
            items=causality_items,
            empty="Neden-sonuç iddiası ya da belirsizliği yazılmamış sonuç yok.",
        ),
    ]
    return dict(
        schema="ReportPreflight/v1",
        checks=checks,
        finding_total=len(findings),
        stale_findings=stale_findings,
        missing_explanation=explanation,
        test_uses=uses,
        prior_test_use_ids=list(request.get("prior_test_use_ids") or []),
        causality_claims=claims,
        uncertainty_missing=gaps,
        refresh=refresh,
    )


def refresh_line(refresh):
    """One visible line about the recorded refresh witness."""
    if not refresh:
        return "Bu rapor henüz yenilenmedi."
    at = refresh.get("last_refreshed_at")
    if not at:
        return "Yenileme planı var; rapor henüz yenilenmedi."
    return "Bu rapor " + str(at) + " tarihinde yenilendi."


def lines(preflight):
    """Flat visible lines of the pre-report check."""
    out = []
    for check in preflight.get("checks") or []:
        out.append(check["title"] + ": " + str(check["count"]))
        out.extend(check["items"] or [check["empty"]])
    out.append(refresh_line(preflight.get("refresh")))
    return out

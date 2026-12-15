"""Rapor öncesi kontrol: dört şema maddesi kayıtlı veriden hesaplanır.

Kontrol yeni sayı üretmez ve yorum eklemez. Yalnızca projede kayıtlı bulgu,
sonuç kaydı, test kullanım defteri ve yenileme tanığını okuyup raporda
görünür bir uyarı listesi üretir. Eksik alan "not_recorded" olarak görünür,
yerine değer konmaz.
"""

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
    "stale": "Güncel olmayan kayıt uyarısı",
    "explanation": "Eksik açıklama (yöntem / birim / örneklem)",
    "test_usage": "Test verisi kullanım özeti",
    "causality": "Nedensellik iddiası ve belirsizlik uyarısı",
}


NEGATIONS = ("değildir", "değil", "kanıtlamaz", "demek değil", "not ", "cannot")


def _asserted_sentences(text):
    """Olumsuzlayan cümleler ("nedensellik değildir") iddia sayılmaz."""
    import re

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
    if not str(finding.get("method") or "").strip():
        missing.append("yöntem")
    context = finding.get("context") or {}
    if context.get("used_n") is None and context.get("population_n") is None:
        missing.append("örneklem")
    if not analysis_unit(state, finding):
        missing.append("analiz birimi")
    if finding.get("result_status") != "recorded":
        missing.append("bağlı sonuç kaydı")
    return missing


def _record_value(record):
    from veri_ufku.storage.report_builder_store import result_value

    found = result_value(record)
    return found if found else (None, {})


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
        if not any(key in value for key in UNCERTAINTY_KEYS):
            gaps.append(
                dict(
                    record_id=record["id"],
                    title=block["title"],
                    kind=kind,
                    detail="Kayıtlı belirsizlik/güven aralığı alanı yok.",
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
        f"{f['question']} — {f['reason']}" for f in stale_findings if f["reason"]
    ]
    stale_items += [f"{i['kind']} · {i['id']} → {i['current']}" for i in other_stale]
    explanation_items = [
        f"{f['question']} — eksik: " + ", ".join(f["missing"]) for f in explanation
    ]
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
        f"{c['title']} — şu ifadeler bulundu: " + ", ".join(c["markers"])
        for c in claims
    ]
    causality_items += [f"{g['title']} — {g['detail']}" for g in gaps]
    checks = [
        dict(
            code="stale",
            title=STAGE_TITLES["stale"],
            count=len(stale_items),
            items=stale_items,
            empty="Seçilen dataset/run için güncellik sorunu bulunmadı.",
        ),
        dict(
            code="explanation",
            title=STAGE_TITLES["explanation"],
            count=len(explanation_items),
            items=explanation_items,
            empty="Bulgu kayıtlarında yöntem/birim/örneklem eksikliği bulunmadı.",
        ),
        dict(
            code="test_usage",
            title=STAGE_TITLES["test_usage"],
            count=len(usage_items),
            items=usage_items,
            empty="Bu projede kayıtlı test verisi kullanımı yok.",
        ),
        dict(
            code="causality",
            title=STAGE_TITLES["causality"],
            count=len(causality_items),
            items=causality_items,
            empty="Nedensellik iddiası ve kayıtsız belirsizlik bulunmadı.",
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
        return "Bu rapor için kayıtlı yenileme tanığı yok."
    at = refresh.get("last_refreshed_at")
    if not at:
        return "Bu rapor için yenileme planı kayıtlı; henüz yenilenmedi."
    return "Bu rapor " + str(at) + " tarihinde yenilendi."


def lines(preflight):
    """Flat visible lines of the pre-report check."""
    out = []
    for check in preflight.get("checks") or []:
        out.append(check["title"] + ": " + str(check["count"]))
        out.extend(check["items"] or [check["empty"]])
    out.append(refresh_line(preflight.get("refresh")))
    return out

"""Immutable bounded basket/event mining, using the shared CPU artifact lifecycle."""

import copy
import json
import math
import time
from dataclasses import asdict
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import polars as pl

from veri_ufku.analytics.dataset import checked
from veri_ufku.domain.contracts import Provenance
from veri_ufku.importers.delimited import Control
from veri_ufku.jobs.workers import Canceled
from veri_ufku.modeling.pattern_basket import mine
from veri_ufku.modeling.pattern_contracts import PatternSpec
from veri_ufku.modeling.pattern_events import (
    advance,
    cohort,
    funnel,
    period_start,
    process,
)
from veri_ufku.modeling.recommendation_contracts import identity
from veri_ufku.modeling.validation import digest
from veri_ufku.storage.project_model import ProjectError


def moment(value, zone):
    """Seconds since 1970. A time without an offset is read in the declared zone."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            raise ProjectError(
                "Zaman sütunundaki metinler tarih olarak okunamadı. Temizle adımında sütunu tarihe çevir."
            ) from None
    elif isinstance(value, date) and not isinstance(value, datetime):
        value = datetime(value.year, value.month, value.day)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=ZoneInfo(zone))
        return value.timestamp()
    return value


def observed_range(request, column, zone, period):
    """Whole calendar periods/days that cover every event, for an unset range."""
    name = next((c["name"] for c in request["columns"] if c["id"] == column), None)
    if name is None:
        raise ProjectError("Zaman sütununu seç.")
    if request["row_count"] > 5000:
        raise ProjectError(
            "Bu analiz en çok 5.000 satırla çalışır. Veriyi filtreyle daralt."
        )
    values = [
        moment(v, zone)
        for v in pl.read_parquet(request["path"], columns=[name])[name].to_list()
        if v is not None
    ]
    numbers = [v for v in values if type(v) in (int, float) and math.isfinite(v)]
    if not numbers or len(numbers) != len(values):
        raise ProjectError("Zaman sütununda tarih ya da saniye olarak sayı olmalı.")
    try:
        last = advance(period_start(max(numbers), zone, "day"), "day")
        return period_start(min(numbers), zone, period).timestamp(), last.timestamp()
    except (ValueError, OverflowError, OSError):
        raise ProjectError(
            "Zaman sütunundaki değerler tarih aralığını aşıyor."
        ) from None


def read_rows(request, spec, control):
    checked(request, control)
    if not 1 <= request["row_count"] <= 5000:
        raise ProjectError(
            "Bu analiz en çok 5.000 satırla çalışır. Veriyi filtreyle daralt."
        )
    names = {c["id"]: c["name"] for c in request["columns"]}
    basket = spec.task in ("apriori", "fp_growth")
    roles = [spec.entity, spec.activity] + (
        []
        if basket
        else [
            spec.time,
            *([spec.order] if spec.order else []),
            *([spec.complete] if spec.complete else []),
        ]
    )
    if any(c not in names for c in roles):
        raise ProjectError("Seçilen sütun bu veride yok. Sütunları yeniden seç.")
    f = pl.read_parquet(
        request["path"],
        columns=["__vu_row_id", "__vu_source_record_id", *[names[c] for c in roles]],
        n_rows=5001,
    )
    if len(f) != request["row_count"]:
        raise ProjectError(
            "Bu örüntü sonucunun dayandığı veri değişmiş; sonuç açılmadı."
        )
    rows = []
    for raw in f.iter_rows(named=True):
        control.check()
        activity = raw[names[spec.activity]]
        row = dict(
            row_id=raw["__vu_row_id"],
            source_record_id=raw["__vu_source_record_id"],
            entity=identity(raw[names[spec.entity]]),
            activity=None if basket and activity is None else identity(activity),
        )
        if not basket:
            if not isinstance(activity, str):
                raise ProjectError("Olay sütunu metin olmalı ve boş hücre içermemeli.")
            value = moment(raw[names[spec.time]], spec.timezone)
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or not spec.observation_start <= value < spec.observation_end
            ):
                raise ProjectError(
                    "Zaman sütununda boş, okunamayan ya da seçtiğin tarih aralığının dışında kalan değerler var."
                )
            order = raw[names[spec.order]] if spec.order else None
            flag = raw[names[spec.complete]] if spec.complete else None
            if (
                order is not None
                and type(order) is not int
                or spec.order
                and order is None
            ):
                raise ProjectError("Sıra sütununda her satırda tam sayı olmalı.")
            if spec.complete and type(flag) is not bool:
                raise ProjectError(
                    "Tamamlandı sütunu yalnız doğru/yanlış değerleri içermeli."
                )
            row.update(activity_raw=activity, time=value, order=order, complete=flag)
        rows.append(row)
    if len({r["entity"] for r in rows}) > 2000 or len(
        {r["row_id"] for r in rows}
    ) != len(rows):
        raise ProjectError(
            "En çok 2.000 farklı kişi, sipariş ya da iş olabilir. Veriyi daralt."
        )
    if not basket and len({r["activity"] for r in rows}) > 32:
        raise ProjectError(
            "En çok 32 farklı olay olabilir. Az görülen olayları birleştir."
        )
    return rows


def baskets_for(rows, spec):
    groups = {}
    duplicates = 0
    for r in rows:
        groups.setdefault(r["entity"], []).append(r["activity"])
    baskets = []
    for values in groups.values():
        if None in values and (len(values) != 1):
            raise ProjectError(
                "Ürün sütununda boş hücreler var. Önce boş satırları çıkar."
            )
        extra = len(values) - len(set(values))
        if extra and spec.duplicates == "reject":
            raise ProjectError(
                "Aynı sepette aynı ürün birden çok kez geçiyor. “Aynı ürün tekrar ederse” ayarında “Bir kez say” seç."
            )
        duplicates += extra
        baskets.append(set(values) - {None})
    return baskets, duplicates


def validate(data):
    PatternSpec.from_dict(data["pattern_spec"])
    if (
        data.get("schema") != "PatternRun/v1"
        or data.get("status")
        not in ("running", "completed", "canceled", "failed", "budget_exhausted")
        or data["epoch"] != 0
        or data["curves"]
    ):
        raise ProjectError("Kayıtlı örüntü dosyası değişmiş ya da bozuk; açılmadı.")
    if data.get("details_uri"):
        if not data.get("lineage_hash") or not data.get("split_id"):
            raise ProjectError("Kayıtlı örüntü dosyası değişmiş ya da bozuk; açılmadı.")
        return
    ids = [r["row_id"] for r in data["rows"]]
    if (
        len(set(ids)) != len(ids)
        or ids != data["plan"]["membership"]["train"]
        or data["plan"]["membership"]["test"]
    ):
        raise ProjectError(
            "Bu örüntü sonucunun dayandığı veri değişmiş; sonuç açılmadı."
        )
    if len(json.dumps(data, allow_nan=False).encode()) > 16 * 1024**2:
        raise ProjectError("Örüntü sonucu 16 MB’ı aşıyor. Veriyi daralt.")


def calculate(request, parameters, work, control=None, checkpoint=lambda value: None):
    control = control or Control()
    start = time.monotonic()
    spec = PatternSpec.from_dict(parameters)
    rows = read_rows(request, spec, control)
    plan = dict(
        split_id="descriptive-pattern:"
        + digest(dict(source=request["fingerprint"], spec=spec.data())),
        membership=dict(train=[r["row_id"] for r in rows], validation=[], test=[]),
        scope="descriptive discovery only; not predictive evaluation or final test",
    )
    now = datetime.now(UTC).isoformat()
    compat = digest(dict(plan=plan, spec=spec.data()))
    data = dict(
        schema="PatternRun/v1",
        run_id=request["run_id"],
        training_id=request["run_id"],
        dataset_version=request["version_id"],
        origin_version=request["origin_version"],
        source_snapshot_id=request["source_snapshot_id"],
        snapshot_fingerprint=request["fingerprint"],
        seed=spec.seed,
        spec={},
        pattern_spec=spec.data(),
        plan=plan,
        epoch=0,
        curves=[],
        elapsed_seconds=0,
        created_at=now,
        data_access_at=now,
        prior_test_use_ids=request.get("prior_test_use_ids", []),
        rows=rows,
        analysis={},
        metrics={},
        model_weights=None,
        runtime=None,
        mode="descriptive_pattern_discovery",
        tensor_schema=dict(
            fit_row_ids=[],
            shape="no predictive fit; source event/transaction lineage preserved",
        ),
        compat_id=compat,
        experiment_capture=request.get("experiment_capture", {}),
        environment=dict(device="cpu", polars=pl.__version__),
        warnings=[
            "Exploratory multiple discovery: no controlled false discovery rate, p-value or causal claim.",
            "Rule and directly-follows graph are not causal DAGs; loops and partial traces permitted.",
            "Cohort NA denotes incomplete observation, not zero retention; first_observed is window-local, not true lifetime signup.",
            "Events are source rows; duplicate real-world events require an explicit upstream identity contract, never silently deduplicated.",
        ],
    )
    data["provenance"] = asdict(
        Provenance(
            provenance_id="provenance:" + compat,
            dataset_versions=(request["version_id"],),
            config_revision=request.get("config_revision", 0),
            capability_id="model.pattern." + spec.task.replace("_", "-"),
            parameters_hash=digest(spec.data()),
            environment=(("device", "cpu"),),
            created_at=now,
            scope=plan["scope"],
            seed=spec.seed,
            source_snapshot_ids=(request["source_snapshot_id"],),
            row_lineage_ref=plan["split_id"],
        )
    )

    def emit(status):
        data.update(status=status, elapsed_seconds=time.monotonic() - start)
        validate(data)
        checkpoint(copy.deepcopy(data))

    emit("running")
    try:
        control.check()
        if spec.task in ("apriori", "fp_growth"):
            baskets, duplicates = baskets_for(rows, spec)
            data["analysis"] = mine(baskets, spec, control)
            data["analysis"].update(
                duplicate_rows=duplicates, duplicate_policy=spec.duplicates
            )
        else:
            data["analysis"] = (
                cohort
                if spec.task == "cohort"
                else funnel
                if spec.task == "funnel"
                else process
            )(rows, spec, control)
        control.check()
        emit("completed")
    except ProjectError as error:
        data["analysis"] = {}
        data["warnings"].append(str(error))
        emit("failed")
    except Canceled:
        data["analysis"] = {}
        emit("canceled")
    return data

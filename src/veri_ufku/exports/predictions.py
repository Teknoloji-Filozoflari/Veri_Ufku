"""Predictions as an Excel or CSV table a person can read, with Turkish headers.

Parquet keeps the physical names and types; this table is for people.
"""

import csv
import math
from decimal import Decimal
from pathlib import Path

import polars as pl

from veri_ufku.exports.data import dangerous, read_rows, write_xlsx
from veri_ufku.importers.delimited import Control
from veri_ufku.storage.project_model import ProjectError

READABLE = (".xlsx", ".csv")
MAX_ROWS, MAX_COLUMNS = 100_000, 256
TITLES = {
    "prediction": "Tahmin",
    "prediction_set": "Olası kategoriler",
    "predictive_lower": "Tahminin alt sınırı",
    "predictive_upper": "Tahminin üst sınırı",
    "anomaly_score": "Sıra dışılık puanı",
    "anomaly_candidate": "Sıra dışı mı?",
    "prediction_status": "Tahmin durumu",
}
STATUS = {"predicted": "tahmin edildi", "invalid_dropped": "tahmin edilemedi"}


def is_result(name):
    """False for the app's own hidden columns, such as __vu_row_id."""
    key = name.lstrip("_").removeprefix("vu_")
    return key in TITLES or key.startswith("probability_")


def title(name, card):
    """Turkish header for a result column; `name` may carry clash underscores."""
    key = name.lstrip("_").removeprefix("vu_")
    if key.startswith("probability_"):
        label = card["label_order"][int(key.removeprefix("probability_"))]
        return f"Olasılık: {label}", key
    if key == "prediction" and card["method"] == "kmeans":
        return "Grup", "group"
    return TITLES[key], key


def temporal(series):
    """2026-01-02, or 2026-01-02 09:30:00 when the column has clock times."""
    text = series.cast(pl.String).str.replace(r"\.0+([^0-9]|$)", "${1}")
    if isinstance(series.dtype, pl.Datetime) and series.dtype.time_zone is None:
        filled = text.drop_nulls()
        if len(filled) and filled.str.ends_with(" 00:00:00").all():
            text = text.str.strip_suffix(" 00:00:00")
    return text


def readable(result, source_columns, card):
    """(headers, frame): source columns first, then the predictions."""
    extras = [n for n in result.columns if n not in source_columns and is_result(n)]
    headers, series = list(source_columns), []
    for name in source_columns:
        value = result[name]
        if value.dtype.is_nested() or value.dtype in (pl.Binary, pl.Duration, pl.Time):
            raise ProjectError(
                f"“{name}” sütunundaki değerler Excel ya da CSV dosyasına yazılamıyor. Dosya türü olarak Parquet seç."
            )
        series.append(temporal(value) if value.dtype.is_temporal() else value)
    used = {h.casefold() for h in headers}
    for name in extras:
        header, key = title(name, card)
        value = result[name]
        if key == "prediction_status":
            value = value.replace_strict(STATUS, return_dtype=pl.String)
        elif key == "anomaly_candidate":
            value = value.replace_strict(
                {True: "evet", False: "hayır"}, return_dtype=pl.String
            )
        elif key == "prediction_set":
            value = value.list.join(", ")
        elif key == "group":
            # The screen counts groups from 1 too.
            value = pl.Series(
                [None if v is None else f"{v + 1}. grup" for v in value],
                dtype=pl.String,
            )
        unique, number = header, 2
        while unique.casefold() in used:
            unique, number = f"{header} ({number})", number + 1
        used.add(unique.casefold())
        headers.append(unique)
        series.append(value)
    return headers, pl.DataFrame([s.alias(str(i)) for i, s in enumerate(series)])


def cell(value, excel):
    if value is None:
        return None
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, bool):
        return value if excel else str(value)
    if isinstance(value, (int, float)):
        # Excel keeps 15 digits; a longer number such as an ID stays as text.
        if excel and isinstance(value, int) and len(str(abs(value))) > 15:
            return str(value)
        return value if excel else str(value)
    value = str(value)
    if excel:  # A cell holds only \n as a line break; XML readers drop \r.
        return value.replace("\r\n", "\n").replace("\r", "\n")
    return "'" + value if dangerous(value) else value


def write_predictions(result, source_columns, card, path, control=None):
    """Write .xlsx or .csv, then read it back and compare every cell."""
    control = control or Control()
    path = Path(path)
    excel = path.suffix == ".xlsx"
    headers, frame = readable(result, source_columns, card)
    if excel and (len(frame) > MAX_ROWS or len(headers) > MAX_COLUMNS):
        raise ProjectError(
            "Excel dosyasına en çok 100.000 satır ve 256 sütun yazılabilir. Dosya türü olarak CSV seç."
        )
    if not excel:
        headers = ["'" + h if dangerous(h) else h for h in headers]

    def rows():
        for row in frame.iter_rows():
            control.check()
            yield [cell(v, excel) for v in row]

    if excel:
        try:
            widths = [min(max(len(h) + 3, 12), 40) for h in headers]
            write_xlsx(rows(), headers, path, control, len(frame), widths)
        except ProjectError as error:
            reason = (
                "Bir hücrede çok uzun ya da Excel'in kabul etmediği bir metin var."
                if "hücresi" in str(error)
                else "Bu tablo Excel dosyası için çok büyük."
            )
            raise ProjectError(reason + " Dosya türü olarak CSV seç.") from None
    else:
        with path.open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(headers)
            writer.writerows(rows())
    written = read_rows(path, path.suffix[1:], headers, "")
    count = 0
    for expected, actual in zip(rows(), written, strict=False):
        if [None if v == "" else v for v in expected] != [
            None if v == "" else v for v in actual
        ]:
            raise ProjectError("Dosya doğru yazılamadı; kaydedilmedi. Yeniden dene.")
        count += 1
    if count != len(frame):
        raise ProjectError("Dosya eksik yazıldı; kaydedilmedi. Yeniden dene.")
    return headers

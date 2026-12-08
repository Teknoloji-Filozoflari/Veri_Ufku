"""Paketli dünya sınırları: ülke adı eşleme, sayım/toplam koropleti, eşleşmeyenlerin raporu."""

from contextlib import closing
from pathlib import Path

import polars as pl
import pytest
import shapely
from test_dataset import column, prepare

from veri_ufku.charts.contracts import ChartSpec
from veri_ufku.charts.engine import calculate
from veri_ufku.charts.plot import render
from veri_ufku.geo import world
from veri_ufku.storage.project_model import ProjectError


def test_bundled_boundaries_are_valid_and_names_are_unambiguous():
    items, payload = world.countries()
    assert len(items) > 150 and payload["crs"] == "OGC:CRS84"
    assert len({c["iso3"] for c in items}) == len(items)
    for c in items:
        g = shapely.from_wkt(c["wkt"])
        assert g.geom_type in ("Polygon", "MultiPolygon") and not g.is_empty
    codes, unmatched = world.match(
        [
            "France",
            "USA",
            "Russian Federation",
            "Türkiye",
            "Almanya",
            "Iran",
            "Gran Canaria",
            None,
        ]
    )
    assert codes == ["FRA", "USA", "RUS", "TUR", "DEU", "IRN", None, None]
    assert unmatched == {"Gran Canaria": 1, "(eksik)": 1}


def test_world_choropleth_counts_sums_and_reports_unmatched(tmp_path):
    store, r, work = prepare(
        tmp_path,
        pl.DataFrame(
            dict(
                ulke=["USA", "USA", "France", "Atlantis", None, "Russia"],
                maliyet=[10.0, 5.0, 7.0, 3.0, 1.0, None],
            )
        ),
    )
    with closing(store):
        spec = ChartSpec.from_dict(
            dict(kind="map-choropleth", geo_world=True, x=column(r, "ulke"), bins=4)
        )
        result = calculate(r, spec, work)
        by = {p["iso3"]: p for p in result["points"]}
        assert by["USA"]["z"] == 2 and by["FRA"]["z"] == 1 and by["RUS"]["z"] == 1
        assert by["DEU"]["z"] == 0
        w = result["details"]["world"]
        assert w["matched_rows"] == 4 and w["unmatched_rows"] == 2
        assert set(w["unmatched"]) == {"Atlantis", "(eksik)"}
        rendered = render(result, work)
        assert Path(rendered["paths"]["png"]).stat().st_size > 1000
        total = ChartSpec.from_dict(
            dict(
                kind="map-choropleth",
                geo_world=True,
                x=column(r, "ulke"),
                geo_measure=column(r, "maliyet"),
                bins=4,
            )
        )
        result = calculate(r, total, work)
        by = {p["iso3"]: p["z"] for p in result["points"]}
        assert by["USA"] == 15 and by["FRA"] == 7 and by["RUS"] == 0
        assert result["details"]["world"]["excluded_missing_measure"] == 1
        for bad in (
            dict(geometry=column(r, "ulke")),
            dict(y=column(r, "maliyet")),
            dict(x=""),
            dict(geo_measure_mode="rate", geo_denominator=column(r, "maliyet")),
        ):
            spec = (
                dict(kind="map-choropleth", geo_world=True, x=column(r, "ulke"), bins=4)
                | bad
            )
            with pytest.raises(ProjectError):
                ChartSpec.from_dict(spec).validate(r["columns"])


def test_world_choropleth_without_any_match_fails_clearly(tmp_path):
    store, r, work = prepare(tmp_path, pl.DataFrame(dict(ulke=["Atlantis", "Mu"])))
    with closing(store), pytest.raises(ProjectError, match="eşleşmedi"):
        calculate(
            r,
            ChartSpec.from_dict(
                dict(kind="map-choropleth", geo_world=True, x=column(r, "ulke"), bins=4)
            ),
            work,
        )


def test_world_choropleth_mean_median_and_negative_values(tmp_path):
    store, r, work = prepare(
        tmp_path,
        pl.DataFrame(
            dict(
                ulke=["USA", "USA", "USA", "France", "Atlantis"],
                deger=[-0.2, 0.4, 0.1, -0.3, 9.0],
            )
        ),
    )

    def run(**extra):
        spec = ChartSpec.from_dict(
            dict(
                kind="map-choropleth",
                geo_world=True,
                x=column(r, "ulke"),
                geo_measure=column(r, "deger"),
                bins=3,
            )
            | extra
        )
        return calculate(r, spec, work)

    with closing(store):
        result = run(geo_aggregate="mean")
        by = {p["iso3"]: p for p in result["points"]}
        assert by["USA"]["z"] == pytest.approx(0.1)
        assert by["FRA"]["z"] == pytest.approx(-0.3)
        assert by["DEU"]["z"] is None and by["DEU"]["category"] == -1
        assert result["details"]["world"]["aggregate"] == "mean"
        assert Path(render(result, work)["paths"]["png"]).stat().st_size > 1000
        by = {p["iso3"]: p["z"] for p in run(geo_aggregate="median")["points"]}
        assert by["USA"] == pytest.approx(0.1)
        by = {p["iso3"]: p["z"] for p in run(geo_aggregate="max")["points"]}
        assert by["USA"] == pytest.approx(0.4)
        with pytest.raises(ProjectError, match="negatif"):
            run(geo_aggregate="sum")
        with pytest.raises(ProjectError):
            ChartSpec.from_dict(
                dict(
                    kind="map-choropleth",
                    geo_world=True,
                    x=column(r, "ulke"),
                    geo_aggregate="mean",
                    bins=3,
                )
            ).validate(r["columns"])
        with pytest.raises(ProjectError):
            run(geo_aggregate="mode")

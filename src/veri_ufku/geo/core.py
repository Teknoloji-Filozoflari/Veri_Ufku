"""Validated geometry/CRS boundary. PROJ network is always disabled."""

import math
from decimal import Decimal

import numpy as np

from veri_ufku.addons.lazy import lazy
from veri_ufku.storage.project_model import ProjectError

pyproj = lazy("pyproj", lambda module: module.network.set_network_enabled(False))
shapely = lazy("shapely")


def numeric_values(values):
    """Require explicit source conversion when exact values cannot fit Float64."""
    result = []
    for value in values:
        if not isinstance(value, (int, float, Decimal)) or isinstance(value, bool):
            raise ProjectError(
                "Koordinat ve ölçüm sütunlarında boş ya da sayı olmayan değer olamaz."
            )
        try:
            converted = float(value)
        except (OverflowError, ValueError) as error:
            raise ProjectError(
                "Bu sütunda bilgisayarın sayı sınırını (Float64) aşan bir değer var."
            ) from error
        if not math.isfinite(converted):
            raise ProjectError(
                "Koordinat ve ölçüm sütunlarındaki değerler sayı (Float64) olmalı."
            )
        if isinstance(value, (int, Decimal)) and Decimal.from_float(
            converted
        ) != Decimal(value):
            raise ProjectError(
                "Bu sütundaki sayılar kesin ondalık olarak duruyor; hesapta hassasiyet kaybı olur. Temizle sayfasında sütunun türünü “Ondalık sayı” yap, sonra yeniden dene."
            )
        result.append(converted)
    return result


def coordinate_values(values):
    """Text files keep 39.93 as an exact decimal; it is accepted when Float64 gives the same digits back."""
    return numeric_values(
        [
            float(v)
            if isinstance(v, Decimal) and v.is_finite() and Decimal(repr(float(v))) == v
            else v
            for v in values
        ]
    )


def crs(value):
    try:
        result = pyproj.CRS.from_user_input(value)
    except Exception as error:
        raise ProjectError(
            "Koordinat sistemi tanınmadı. EPSG kodunu “EPSG:32635” gibi yaz."
        ) from error
    if not (result.is_geographic or result.is_projected) or len(result.axis_info) != 2:
        raise ProjectError(
            "Bu koordinat sistemi desteklenmiyor. İki boyutlu bir sistem seç."
        )
    return result


def geometries(values, valid=True):
    try:
        result = [shapely.from_wkt(v) if v is not None else None for v in values]
    except Exception as error:
        raise ProjectError(
            "Sütundaki şekiller okunamadı. Şekiller “POINT (30 40)” gibi yazılmalı."
        ) from error
    if any(g is None or g.is_empty or g.has_z or g.has_m for g in result):
        raise ProjectError(
            "Bazı satırlarda şekil boş ya da yükseklik (Z, M) gibi ek değer taşıyor. Yalnız iki boyutlu, dolu şekiller işlenir."
        )
    if not np.isfinite(shapely.get_coordinates(result)).all():
        raise ProjectError("Şekillerin koordinatları sayı olmalı.")
    if valid and not all(g.is_valid for g in result):
        raise ProjectError(
            "Geçersiz şekil var. Temizle sayfasında önce “Bozuk şekilleri onar” işlemini uygula."
        )
    return result


def inspect(values, coordinate_system):
    parsed = []
    invalid = []
    empty = []
    types = {}
    for i, v in enumerate(values):
        try:
            g = shapely.from_wkt(v) if v else None
        except Exception:
            g = None
            invalid.append(dict(index=i, reason="WKT parse"))
        parsed.append(g)
        if g is None or g.is_empty:
            empty.append(i)
            continue
        types[g.geom_type] = types.get(g.geom_type, 0) + 1
        if not g.is_valid:
            invalid.append(dict(index=i, reason=shapely.is_valid_reason(g)))
    usable = [g for g in parsed if g is not None and not g.is_empty]
    bounds = shapely.total_bounds(usable).tolist() if usable else None
    c = crs(coordinate_system) if coordinate_system else None
    return dict(
        crs=c.to_wkt() if c else None,
        authority=c.to_string() if c else None,
        axis_order="x,y; longitude,latitude / easting,northing",
        geometry_types=types,
        extent=bounds,
        invalid=invalid[:200],
        invalid_count=len(invalid),
        empty_count=len(empty),
        antimeridian="Crossing geometries rejected for planar operations; split explicitly in suitable CRS.",
        nodata=None,
        geometry_encoding="WKT; source bytes retained",
    )


def geographic_check(gs, c):
    if not c.is_geographic:
        return
    # always_xy uses longitude first even when the CRS declares latitude first.
    factors = np.array(
        [
            next(
                a.unit_conversion_factor
                for a in c.axis_info
                if a.direction in directions
            )
            for directions in (("east", "west"), ("north", "south"))
        ]
    ) * (180 / np.pi)
    xy = shapely.get_coordinates(gs) * factors
    if ((abs(xy[:, 0]) > 180) | (abs(xy[:, 1]) > 90)).any():
        raise ProjectError(
            "Koordinatlar enlem ve boylam sınırlarının dışında. Yatay eksen boylam, dikey eksen enlem olmalı."
        )
    pending = list(gs)
    while pending:
        part = pending.pop()
        if part.geom_type.startswith("Multi") or part.geom_type == "GeometryCollection":
            pending.extend(part.geoms)
            continue
        rings = (
            list(part.interiors) + [part.exterior]
            if part.geom_type == "Polygon"
            else [part]
        )
        for r in rings:
            longitude = shapely.get_coordinates(r)[:, 0] * factors[0]
            if len(longitude) > 1 and (np.abs(np.diff(longitude)) > 180).any():
                raise ProjectError(
                    "Bazı şekiller 180. boylamı (Antimeridian) geçiyor. Bu şekilleri ikiye böl ya da çıkar."
                )


def metric(gs, c):
    if (
        not c.is_projected
        or c.to_epsg() == 3857
        or any(abs(a.unit_conversion_factor - 1) > 1e-12 for a in c.axis_info)
    ):
        raise ProjectError(
            "Bu işlem metreyle ölçer. Veriyi önce bulunduğu UTM dilimine çevir (EPSG kodunda “projected” yazan sistemler)."
        )
    geographic_check(gs, c)
    area = c.area_of_use
    if area:
        t = pyproj.Transformer.from_crs(c, 4326, always_xy=True, allow_ballpark=False)
        xy = shapely.get_coordinates(gs)
        x, y = t.transform(xy[:, 0], xy[:, 1], errcheck=True)
        if any(
            lon < area.west or lon > area.east or lat < area.south or lat > area.north
            for lon, lat in zip(x, y)
        ):
            raise ProjectError(
                "Veri, seçilen sistemin kullanım alanı dışında. Verinin bulunduğu yere uygun UTM dilimini seç."
            )


def reproject(gs, source, target):
    s, t = crs(source), crs(target)
    if any(g.has_z or g.has_m for g in gs):
        raise ProjectError(
            "Yalnız iki boyutlu şekiller çevrilir; bu şekiller yükseklik (Z, M) gibi ek değer taşıyor."
        )
    geographic_check(gs, s)
    transformer = pyproj.Transformer.from_crs(
        s, t, always_xy=True, allow_ballpark=False, only_best=True
    )
    try:
        result = [
            shapely.transform(
                g,
                lambda x, y: transformer.transform(x, y, errcheck=True),
                interleaved=False,
            )
            for g in gs
        ]
    except Exception as error:
        raise ProjectError(
            "Koordinatlar bu sisteme çevrilemedi. Başka bir sistem seç."
        ) from error
    geographic_check(result, t)
    return result, dict(
        source=s.to_wkt(),
        target=t.to_wkt(),
        always_xy=True,
        operation=transformer.description,
        accuracy=transformer.accuracy,
        network=False,
    )

"""Polars script for one table: read the source, repeat every recorded step, save.

Uygulama bu kodu çalıştırmaz; kullanıcı kopyalar ya da kaydeder. Sütun adları ve ayarlar
gerçek olduğu için metin yalnız yerel ekranda gösterilir, paylaşım paketine girmez.
Kısa karşılığı olmayan adımda sahte kod yazılmaz: o adımın sonucu uygulamanın
kaydettiği dosyadan okunur ve bu, yorumda söylenir.
"""

import json
import re
from datetime import date, datetime, time
from pathlib import Path

import polars as pl

from veri_ufku.importers.native import restore
from veri_ufku.operations.labels import operation_label
from veri_ufku.operations.types import dtype_of

MAX_TABLES = 8
UNCHANGED = {
    "roles",
    "schema_contract",
    "contract_check",
    "category_candidates",
    "entity_candidates",
}


class NoTranslation(Exception):
    """This step has no short Polars equivalent."""


HELPERS = {
    "hücre": '''
def hücre(işlev, hatada_boş=False):
    """Her dolu hücreye işlevi uygular; istenirse çevrilemeyen hücreyi boş bırakır."""

    def uygula(değer):
        try:
            return işlev(değer)
        except (ValueError, ArithmeticError):
            if hatada_boş:
                return None
            raise

    return uygula
''',
    "tam_sayı": '''
def tam_sayı(değer):
    """Küsuratı olan sayıyı sessizce kesmez, hata verir."""
    sayı = Decimal(değer)
    if sayı != sayı.to_integral_value():
        raise ValueError(f"Tam sayı değil: {değer}")
    return int(sayı)
''',
    "ondalık": '''
def ondalık(değer):
    """Metni ondalık sayıya yalnız değeri hiç değişmeyecekse çevirir."""
    sonuç = float(değer)
    if not math.isfinite(sonuç):
        raise ValueError(f"Sayı değil: {değer}")
    if not isinstance(değer, float) and Decimal(sonuç) != Decimal(değer):
        raise ValueError(f"Ondalık sayıya kayıpsız çevrilemiyor: {değer}")
    return sonuç
''',
    "kesin_ondalık": '''
def kesin_ondalık(basamak):
    """Verilen basamak sayısına sığmayan değeri yuvarlamaz, hata verir."""

    def çevir(değer):
        sayı = Decimal(değer)
        sonuç = sayı.quantize(Decimal(1).scaleb(-basamak), context=Context(prec=80))
        if sonuç != sayı:
            raise ValueError(f"{basamak} basamağa sığmıyor: {değer}")
        return sonuç

    return çevir
''',
    "doğru_yanlış": """
def doğru_yanlış(değer):
    metin = str(değer).lower()
    if metin not in ("true", "false", "evet", "hayır"):
        raise ValueError(f"Doğru/yanlış değeri değil: {değer}")
    return metin in ("true", "evet")
""",
    "kesin_özet": '''
def kesin_özet(işlem, basamak):
    """Kesin ondalık sütunun ortalamasını ya da ortancasını verilen basamağa yuvarlar."""

    def hesapla(sütun):
        hesap = Context(prec=80)
        sayılar = sorted(sütun.drop_nulls())
        if işlem == "ortanca":
            orta = len(sayılar) // 2
            sayılar = sayılar[orta - 1 + len(sayılar) % 2 : orta + 1]
        toplam = Decimal(0)
        for sayı in sayılar:
            toplam = hesap.add(toplam, sayı)
        sonuç = hesap.divide(toplam, len(sayılar))
        sonuç = sonuç.quantize(Decimal(1).scaleb(-basamak), context=hesap)
        return pl.Series([sonuç], dtype=sütun.dtype)

    return hesapla
''',
    "tarih": """
def tarih(biçim=""):
    def çevir(değer):
        if biçim:
            an = datetime.strptime(değer, biçim)
            if an.time() != datetime.min.time():
                raise ValueError(f"Saat bilgisi kaybolur: {değer}")
            return an.date()
        return date.fromisoformat(değer)

    return çevir
""",
    "tarih_saat": """
def tarih_saat(biçim="", saat_dilimi=None, tekrarlanan_saat="reject"):
    def çevir(değer):
        an = (
            datetime.strptime(değer, biçim) if biçim else datetime.fromisoformat(değer)
        )
        if saat_dilimi is None:
            if an.tzinfo:
                raise ValueError(f"Saat dilimi kaybolur: {değer}")
            return an
        bölge = ZoneInfo(saat_dilimi)
        if an.tzinfo:
            return an.astimezone(bölge)
        # Yaz saati geçişinde bir saat hiç yaşanmaz, bir saat iki kez yaşanır.
        adaylar = {an.replace(tzinfo=bölge, fold=f).astimezone(UTC) for f in (0, 1)}
        adaylar = [
            a
            for a in sorted(adaylar)
            if a.astimezone(bölge).replace(tzinfo=None) == an
        ]
        if not adaylar or (len(adaylar) > 1 and tekrarlanan_saat == "reject"):
            raise ValueError(f"Bu saat dilimindeki karşılığı belirsiz: {değer}")
        seçilen = adaylar[-1] if tekrarlanan_saat == "latest" else adaylar[0]
        return seçilen.astimezone(bölge)

    return çevir
""",
    "sondan_böl": """
def sondan_böl(ayraç, parça_sayısı):
    def böl(metin):
        parçalar = metin.rsplit(ayraç, parça_sayısı - 1)
        return [None] * (parça_sayısı - len(parçalar)) + parçalar

    return böl
""",
    "satırları_oku": '''
def satırları_oku(yol, ayraç, kodlama, başlık_satırı):
    """Sütun sayısı tutmayan ya da okunamayan satırları atlar."""
    kayıtlar = []
    with open(yol, encoding=kodlama, newline="") as dosya:
        okuyucu = csv.reader(dosya, delimiter=ayraç, strict=True)
        while True:
            try:
                kayıtlar.append(next(okuyucu))
            except StopIteration:
                break
            except csv.Error:
                kayıtlar.append(None)
    kayıtlar = kayıtlar[max(0, başlık_satırı - 1) :]
    genişlik = len(kayıtlar[0])
    kayıtlar = kayıtlar[1:] if başlık_satırı else kayıtlar
    return [k for k in kayıtlar if k is not None and len(k) == genişlik]
''',
}


def quote(value):
    return json.dumps(str(value), ensure_ascii=False)


def plain(value):
    """A name inside a comment must stay on its own line."""
    return " ".join(str(value).split())


def listing(items):
    text = "[" + ", ".join(items) + "]"
    if len(text) <= 70:
        return text
    return "[\n" + "".join(f"    {i},\n" for i in items) + "]"


def names_list(names):
    return listing([quote(n) for n in names])


def mapping_text(pairs):
    text = "{" + ", ".join(f"{a}: {b}" for a, b in pairs) + "}"
    if len(text) <= 70:
        return text
    return "{\n" + "".join(f"    {a}: {b},\n" for a, b in pairs) + "}"


def call(prefix, items, suffix=")"):
    """prefix(\n    item,\n) so that long steps stay readable."""
    one = prefix + ", ".join(items) + suffix
    if len(one) <= 84 and "\n" not in one:
        return one
    body = "".join(
        "    " + item.replace("\n", "\n    ") + ",\n" for item in items if item
    )
    return prefix + "\n" + body + suffix


def dtype_code(dtype):
    if isinstance(dtype, pl.Decimal):
        return f"pl.Decimal({dtype.precision}, {dtype.scale})"
    if isinstance(dtype, pl.Datetime):
        zone = f", {quote(dtype.time_zone)}" if dtype.time_zone else ""
        return f'pl.Datetime("{dtype.time_unit}"{zone})'
    if dtype.is_nested():
        raise NoTranslation
    return "pl." + str(dtype)


def moment(value):
    """datetime/date/time constructor text without importing private names."""
    if isinstance(value, datetime):
        parts = [value.year, value.month, value.day, value.hour, value.minute]
        if value.second or value.microsecond:
            parts += [value.second, value.microsecond]
        zone = ""
        if value.tzinfo:
            zone = f", tzinfo=ZoneInfo({quote(getattr(value.tzinfo, 'key', 'UTC'))})"
            if value.fold:
                zone += ", fold=1"
        return "datetime(" + ", ".join(map(str, parts)) + zone + ")"
    if isinstance(value, date):
        return f"date({value.year}, {value.month}, {value.day})"
    if isinstance(value, time):
        return f'time.fromisoformat("{value.isoformat()}")'
    raise NoTranslation


def literal(value, dtype):
    """Typed constant for one column."""
    if value is None:
        return "None"
    if dtype == pl.String:
        return quote(value)
    if dtype == pl.Boolean:
        return str(str(value).lower() in ("true", "evet"))
    if dtype.is_integer():
        return str(int(str(value)))
    if dtype.is_float():
        return repr(float(value))
    if isinstance(dtype, pl.Decimal):
        return f'pl.lit(Decimal("{value}"), dtype={dtype_code(dtype)})'
    if dtype == pl.Date:
        return moment(date.fromisoformat(str(value)))
    if dtype == pl.Time:
        return moment(time.fromisoformat(str(value)))
    if isinstance(dtype, pl.Datetime) and dtype.time_unit != "ns":
        parsed = pl.Series([str(value)]).str.to_datetime(
            time_unit=dtype.time_unit, time_zone=dtype.time_zone, strict=True
        )[0]
        return f"pl.lit({moment(parsed)}, dtype={dtype_code(dtype)})"
    raise NoTranslation


class Table:
    """Column names and types of one version."""

    def __init__(self, version):
        self.version = version
        self.columns = version["import_metadata"]["columns"]
        self.rows = version["import_metadata"].get("row_count")
        zone = (version["import_metadata"].get("settings") or {}).get("timezone")
        self.names = {c["id"]: c["name"] for c in self.columns}
        self.types = {}
        for c in self.columns:
            dtype = dtype_of(c["type"])
            if c["type"] == "datetime" and zone:
                dtype = pl.Datetime("us", zone)
            self.types[c["id"]] = dtype

    def name(self, ident):
        return self.names[ident]

    def col(self, ident):
        return f"pl.col({quote(self.names[ident])})"

    def order(self):
        return [c["name"] for c in self.columns]


# --- one function per step kind; each returns the lines of that step ---------


def missing_expr(table, ident, policy):
    col, dtype = table.col(ident), table.types[ident]
    text = f"{col}.is_null()"
    if policy != "null" and dtype.is_float():
        return f"({text} | {col}.is_nan())"
    if policy == "null_nan_blank" and dtype == pl.String:
        return f'({text} | ({col}.str.strip_chars() == ""))'
    return text


def step_rename(t, var, spec, p, _):
    old = t.name(spec["column_ids"][0])
    return [f"{var} = {var}.rename({{{quote(old)}: {quote(p['name'])}}})"]


def step_drop(t, var, spec, p, _):
    return [f"{var} = {var}.drop({names_list(t.name(i) for i in spec['column_ids'])})"]


def step_filter(t, var, spec, p, _):
    if "row_ids" in p:
        raise NoTranslation
    parts = []
    signs = {"eq": "==", "ne": "!=", "gt": ">", "ge": ">=", "lt": "<", "le": "<="}
    for item in p["filters"]:
        col, dtype = t.col(item["column_id"]), t.types[item["column_id"]]
        op = item["operator"]
        simple = {
            "is_null": "is_null()",
            "not_null": "is_not_null()",
            "is_nan": "is_nan()",
            "is_inf": "is_infinite()",
        }
        if op in simple:
            parts.append(f"{col}.{simple[op]}")
            continue
        text = item["literal"]["text"]
        if op == "contains":
            parts.append(f"{col}.str.contains({quote(text)}, literal=True)")
            continue
        test = f"{col} {signs[op]} {literal(text, dtype)}"
        parts.append(test)
        if dtype.is_float():
            parts.append(f"{col}.is_finite()")
    return [call(f"{var} = {var}.filter(", parts)]


def step_missing_rows(t, var, spec, p, _):
    tests = [missing_expr(t, i, p["missing"]) for i in spec["column_ids"]]
    if len(tests) == 1:
        return [f"{var} = {var}.filter(~{tests[0]})"]
    word = "any" if p["rule"] == "any" else "all"
    return [call(f"boş = pl.{word}_horizontal(", tests), f"{var} = {var}.filter(~boş)"]


def step_missing_columns(t, var, spec, p, _):
    drops = [t.name(i) for i in p.get("resolved_drop_ids", [])]
    if not drops:
        return ["# Boş sütun bulunmadı, tablo değişmedi."]
    return [f"{var} = {var}.drop({names_list(drops)})"]


def numbers(t, ident):
    """Filled, finite values of a numeric column, as text."""
    col, dtype = t.col(ident), t.types[ident]
    if isinstance(dtype, pl.Decimal):
        return f"{col}.cast(pl.Float64)"
    return f"{col}.filter({col}.is_finite())" if dtype.is_float() else col


def back_to(expression, dtype):
    if dtype.is_float():
        return expression
    if isinstance(dtype, pl.Decimal):
        return f"{expression}.round({dtype.scale}).cast({dtype_code(dtype)})"
    return f"{expression}.round().cast({dtype_code(dtype)})"


def step_fill(t, var, spec, p, diagnostics):
    items = []
    learned = diagnostics.get("learned_values") or {}
    lines = []
    for i in spec["column_ids"]:
        col, dtype, name = t.col(i), t.types[i], t.name(i)
        method = p["method"]
        used = (learned.get(name) or {}).get("value")
        if method == "constant":
            value = literal(used if used is not None else p["value"], dtype)
            if dtype == pl.String:
                value = f"pl.lit({value})"
        elif method in ("mean", "median"):
            if isinstance(dtype, pl.Decimal):
                title = "ortalama" if method == "mean" else "ortanca"
                value = (
                    f"{col}.map_batches(\n"
                    f'    kesin_özet("{title}", {dtype.scale}),\n'
                    f"    return_dtype={dtype_code(dtype)},\n"
                    "    returns_scalar=True,\n)"
                )
            else:
                value = back_to(f"{numbers(t, i)}.{method}()", dtype)
            if used is not None:
                lines.append(f"# {plain(name)}: uygulama {plain(used)} yazdı.")
        else:
            if used is None:
                raise NoTranslation
            value = literal(used, dtype)
            if dtype == pl.String:
                value = f"pl.lit({value})"
            lines.append(f"# {plain(name)}: en sık görülen değer yazılıyor.")
        items.append(
            f"pl.when({missing_expr(t, i, p['missing'])})\n"
            f".then({value})\n.otherwise({col})\n.alias({quote(name)})"
            if p["missing"] != "null" and (dtype.is_float() or dtype == pl.String)
            else f"{col}.fill_null({value})"
        )
    return [*lines, call(f"{var} = {var}.with_columns(", items)]


def step_trim(t, var, spec, p, _):
    method = {
        "both": "strip_chars",
        "left": "strip_chars_start",
        "right": "strip_chars_end",
    }[p["side"]]
    return [
        call(
            f"{var} = {var}.with_columns(",
            [f"{t.col(i)}.str.{method}()" for i in spec["column_ids"]],
        )
    ]


def step_map(t, var, spec, p, _):
    if isinstance(p["mapping"], dict):
        pairs = list(p["mapping"].items())
    else:
        pairs = [(i["from"], i["to"]) for i in p["mapping"]]
    table = mapping_text([(quote(a), quote(b)) for a, b in pairs])
    return [
        f"yeni_adlar = {table}",
        call(
            f"{var} = {var}.with_columns(",
            [f"{t.col(i)}.replace(yeni_adlar)" for i in spec["column_ids"]],
        ),
    ]


def step_convert(t, var, spec, p, _):
    target = restore(p["target"])
    code = dtype_code(target)
    empty = ", hatada_boş=True" if p["on_error"] == "null" else ""
    items = []
    for i in spec["column_ids"]:
        col, dtype = t.col(i), t.types[i]
        text = f"{col}.cast(pl.String)" if dtype != pl.String else col
        if isinstance(dtype, pl.Datetime):
            shape = "%Y-%m-%dT%H:%M:%S%.9f" + ("%:z" if dtype.time_zone else "")
            text = f"{col}.dt.strftime({quote(shape)})"
        if dtype == target:
            continue
        if target == pl.String:
            items.append(text)
            continue
        if target.is_integer() and dtype.is_integer():
            items.append(f"{col}.cast({code}{', strict=False' if empty else ''})")
            continue
        source = col
        if target.is_integer():
            work = "tam_sayı"
        elif target.is_float():
            work = "ondalık"
        elif isinstance(target, pl.Decimal):
            work = f"kesin_ondalık({target.scale})"
        elif target == pl.Boolean:
            work = "doğru_yanlış"
        elif target == pl.Date:
            source, work = text, f"tarih({quote(p['date_format'])})"
        elif isinstance(target, pl.Datetime):
            zone = quote(target.time_zone) if target.time_zone else "None"
            source, work = (
                text,
                f"tarih_saat({quote(p['date_format'])}, {zone}, {quote(p['dst_policy'])})",
            )
        else:
            raise NoTranslation
        if dtype == pl.Boolean and target.is_numeric():
            raise NoTranslation
        items.append(
            call(
                f"{source}.map_elements(",
                [f"hücre({work}{empty})", f"return_dtype={code}"],
            )
        )
    if not items:
        return ["# Sütun zaten bu türde, tablo değişmedi."]
    return [call(f"{var} = {var}.with_columns(", items)]


def step_encode(t, var, spec, p, _):
    lines, items = [], []
    for item in p.get("resolved") or []:
        ident = item["column_id"]
        cell = t.col(ident)
        if t.types[ident] != pl.String:
            cell += ".cast(pl.String)"
        if p["method"] == "indicators":
            items.append(
                f"({cell} == {quote(item['values'][0])}).cast(pl.Int64)"
                f".alias({quote(item['name'])})"
            )
        else:
            pairs = [(quote(v), str(n)) for n, v in enumerate(item["values"])]
            items.append(
                call(
                    f"{cell}.replace_strict(",
                    [mapping_text(pairs), "default=None", "return_dtype=pl.Int64"],
                )
                + f".alias({quote(item['name'])})"
            )
    if not items:
        raise NoTranslation
    lines.append(call(f"{var} = {var}.with_columns(", items))
    if p["source"] == "drop":
        lines.append(
            f"{var} = {var}.drop({names_list(t.name(i) for i in spec['column_ids'])})"
        )
    return lines


def step_ordered_fill(t, var, spec, p, _):
    groups = [t.name(i) for i in p.get("group_columns", [])]
    order = [t.name(i) for i in p["order_columns"]]
    flags = [False] * len(groups) + [bool(p["descending"])] * len(order) + [False]
    fill = "backward_fill" if p["direction"] == "backward" else "forward_fill"
    over = f".over({names_list(groups)})" if groups else ""
    items = []
    for i in spec["column_ids"]:
        col, dtype = t.col(i), t.types[i]
        if p["missing"] == "null" or not (dtype.is_float() or dtype == pl.String):
            items.append(f"{col}.{fill}(){over}")
        else:
            items.append(
                "pl.coalesce(\n"
                f"    pl.when(~{missing_expr(t, i, p['missing'])}).then({col}).{fill}(){over},\n"
                f"    {col},\n)"
            )
    return [
        call(
            f'{var} = {var}.with_row_index("ilk_sıra").sort(',
            [
                names_list(groups + order + ["ilk_sıra"]),
                f"descending={flags}",
            ],
        ),
        call(f"{var} = {var}.with_columns(", items),
        f'{var} = {var}.sort("ilk_sıra").drop("ilk_sıra")',
    ]


def step_dedup(t, var, spec, p, _):
    subset = names_list(t.name(i) for i in spec["column_ids"])
    order = [t.name(i) for i in p["order_columns"]]
    keep = quote(p["keep"])
    lines = [f'{var} = {var}.with_row_index("ilk_sıra")']
    if order:
        flags = [bool(p["descending"])] * len(order) + [False]
        lines.append(
            call(
                f"{var} = {var}.sort(",
                [names_list([*order, "ilk_sıra"]), f"descending={flags}"],
            )
        )
    return [
        *lines,
        call(
            f"{var} = {var}.unique(",
            [f"subset={subset}", f"keep={keep}", "maintain_order=True"],
        ),
        f'{var} = {var}.sort("ilk_sıra").drop("ilk_sıra")',
    ]


def step_outlier(t, var, spec, p, _):
    ident = spec["column_ids"][0]
    col, dtype = t.col(ident), t.types[ident]
    value = f"{col}.cast(pl.Float64)" if isinstance(dtype, pl.Decimal) else col
    source = numbers(t, ident)
    test = "((ölçü < alt) | (ölçü > üst))"
    if dtype.is_float():
        test = "(ölçü.is_finite() & ((ölçü < alt) | (ölçü > üst)))"
    lines = [
        f"ölçü = {value}",
        f"değerler = {var}.select({source}.drop_nulls()).to_series()",
        'q1 = değerler.quantile(0.25, "linear")',
        'q3 = değerler.quantile(0.75, "linear")',
        f"alt = q1 - {float(p['multiplier'])!r} * (q3 - q1)",
        f"üst = q3 + {float(p['multiplier'])!r} * (q3 - q1)",
        f"aykırı = {test}.fill_null(False)",
    ]
    if p["action"] == "mark":
        lines.append(
            f"{var} = {var}.with_columns(aykırı.alias({quote(p['flag_name'])}))"
        )
    else:
        lines.append(f"{var} = {var}.filter(~aykırı)")
    return lines


def formula(tree, t, zero):
    """Expression text and whether it is numeric ("n"), text ("s") or bool ("b")."""
    op = tree["op"]
    if op == "column":
        dtype = t.types[tree["id"]]
        text = t.col(tree["id"])
        if isinstance(dtype, pl.Decimal):
            return f"{text}.cast(pl.Float64)", "n"
        if dtype.is_integer() and dtype != pl.Int64:
            return f"{text}.cast(pl.Int64)", "n"
        return text, "s" if dtype == pl.String else "b" if dtype == pl.Boolean else "n"
    if op == "number":
        value = tree["value"]
        whole = float(value) == int(float(value)) and abs(float(value)) < 2**53
        return f"pl.lit({int(float(value)) if whole else float(value)!r})", "n"
    if op == "literal":
        value = tree["value"]
        if value is None:
            return "pl.lit(None)", "?"
        if type(value) is bool:
            return f"pl.lit({value})", "b"
        return f"pl.lit({quote(value)})", "s"
    args = [formula(a, t, zero) for a in tree.get("args", [])]
    text = [a[0] for a in args]
    if op == "/":
        if zero == "null":
            return (
                f"pl.when({text[1]} != 0).then({text[0]} / {text[1]})",
                "n",
            )
        return f"({text[0]} / {text[1]})", "n"
    if op in ("+", "-", "*"):
        return f"({text[0]} {op} {text[1]})", "n"
    if op in ("==", "!=", "<", "<=", ">", ">="):
        return f"({text[0]} {op} {text[1]})", "b"
    if op in ("and", "or"):
        return "(" + (" & " if op == "and" else " | ").join(text) + ")", "b"
    if op == "not":
        return f"(~{text[0]})", "b"
    if op in ("neg", "pos"):
        return (f"(-{text[0]})" if op == "neg" else text[0]), "n"
    name = tree["name"]
    if name == "coalesce":
        kind = next((k for _, k in args if k != "?"), "?")
        return "pl.coalesce(" + ", ".join(text) + ")", kind
    if name == "ifelse":
        kind = next((k for _, k in args[1:] if k != "?"), "?")
        # Koşulu boş olan satırın sonucu da boş kalır.
        return (
            f"pl.when({text[0]}).then({text[1]})"
            f".when(~{text[0]}).then({text[2]}).otherwise(None)",
            kind,
        )
    if name == "abs":
        return f"{text[0]}.abs()", "n"
    if name == "lower":
        return f"{text[0]}.str.to_lowercase()", "s"
    if name == "upper":
        return f"{text[0]}.str.to_uppercase()", "s"
    if name == "length":
        return f"{text[0]}.str.len_chars().cast(pl.Int64)", "n"
    if name == "round":
        digits = tree["args"][1]
        if digits["op"] != "number":
            raise NoTranslation
        return (
            f"{text[0]}.cast(pl.Float64)"
            f'.round({int(float(digits["value"]))}, mode="half_to_even")',
            "n",
        )
    raise NoTranslation


def grouped_when(text):
    """A bare when/then chain needs brackets before another method."""
    return f"({text})" if text.startswith("pl.when(") else text


def uses_round(tree):
    return tree.get("name") == "round" or any(
        uses_round(a) for a in tree.get("args", [])
    )


def step_computed(t, var, spec, p, _):
    target = restore(p["target"])
    text, kind = formula(p["tree"], t, p["zero_policy"])
    text = grouped_when(text)
    if kind == "n" and target.is_integer():
        text += ".round().cast(" + dtype_code(target) + ")"
    elif kind == "n" and isinstance(target, pl.Decimal):
        text = back_to(f"{text}.cast(pl.Float64)", target)
    elif kind == "n" and target == pl.String:
        raise NoTranslation
    else:
        text += f".cast({dtype_code(target)})"
    lines = []
    if uses_round(p["tree"]):
        lines.append(
            "# Tam ortada kalan değerlerde (örneğin 2,675) son basamak uygulamadakinden farklı çıkabilir."
        )
    return [
        *lines,
        call(
            f"{var} = {var}.with_columns(",
            [f"{text}.alias({quote(p['output']['name'])})"],
        ),
    ]


def step_date_parts(t, var, spec, p, _):
    col = t.col(spec["column_ids"][0])
    if p["timezone"] != "preserve":
        col += f".dt.convert_time_zone({quote(p['timezone'])})"
    return [
        call(
            f"{var} = {var}.with_columns(",
            [
                f"{col}.dt.{i['part']}().cast(pl.Int64).alias({quote(i['output']['name'])})"
                for i in p["parts"]
            ],
        )
    ]


def step_text_split(t, var, spec, p, _):
    col, count = t.col(spec["column_ids"][0]), len(p["outputs"])
    outputs = [quote(o["name"]) for o in p["outputs"]]
    if p.get("from_end"):
        lines = [
            call(
                f"parçalar = {col}.map_elements(",
                [
                    f"sondan_böl({quote(p['delimiter'])}, {count})",
                    "return_dtype=pl.List(pl.String)",
                ],
            )
        ]
        items = [f"parçalar.list.get({n}).alias({o})" for n, o in enumerate(outputs)]
    else:
        lines = [f"parçalar = {col}.str.splitn({quote(p['delimiter'])}, {count})"]
        items = [
            f'parçalar.struct.field("field_{n}").alias({o})'
            for n, o in enumerate(outputs)
        ]
    return [*lines, call(f"{var} = {var}.with_columns(", items)]


def step_text_combine(t, var, spec, p, _):
    items = [
        names_list(t.name(i) for i in spec["column_ids"]),
        f"separator={quote(p['separator'])}",
    ]
    if p["null_policy"] == "skip":
        items.append("ignore_nulls=True")
    joined = call("pl.concat_str(", items) + f".alias({quote(p['output']['name'])})"
    return [call(f"{var} = {var}.with_columns(", [joined])]


def step_window(t, var, spec, p, _):
    ids = spec["column_ids"]
    col, size, name = t.col(ids[0]), p["periods"], quote(p["output"]["name"])
    whole = "pl.Float64" if p["output"]["type"] == "Float64" else "pl.Int64"
    text = {
        "lag": f"{col}.shift({size})",
        "diff": f"{col}.cast({whole}).diff({size})",
        "rolling_mean": f"{col}.cast(pl.Float64).rolling_mean({size})",
        "rolling_median": f"{col}.cast(pl.Float64).rolling_median({size})",
    }[p["function"]]
    add = call(f"{var} = {var}.with_columns(", [f"{text}.alias({name})"])
    if p["order"] != "column":
        return [add]
    return [
        call(
            f'{var} = {var}.with_row_index("ilk_sıra").sort(',
            [quote(t.name(ids[1])), "nulls_last=True", "maintain_order=True"],
        ),
        add,
        f'{var} = {var}.sort("ilk_sıra").drop("ilk_sıra")',
    ]


def metric(source, method, target, original):
    """One aggregate; a group without any filled value stays empty."""
    if method == "count_valid":
        return f"{source}.count().cast(pl.Int64)"
    if method in ("min", "max"):
        return f"{source}.{method}()"
    if method == "reject":
        return f"{source}.first()"
    value = f"{source}.{method}()"
    if method == "sum":
        value = f"pl.when({source}.count() > 0).then({value})"
    if isinstance(target, pl.Decimal) and method == "mean":
        return back_to(f"{value}.cast(pl.Float64)", target)
    if target.is_integer() and method == "mean":
        return back_to(value, target)
    unchanged = target == pl.Float64 if method == "mean" else target == original
    if unchanged and target in (pl.Float64, pl.Int64):
        return grouped_when(value)
    return f"{grouped_when(value)}.cast({dtype_code(target)})"


def step_aggregate(t, var, spec, p, _):
    items = []
    for m in p["metrics"]:
        name, target = quote(m["output"]["name"]), restore(m["target"])
        if m["method"] == "count":
            text = "pl.len().cast(pl.Int64)"
        else:
            i = m["column_id"]
            text = metric(t.col(i), m["method"], target, t.types[i])
        items.append(f"{text}.alias({name})")
    groups = [t.name(i) for i in p["group_columns"]]
    if not groups:
        return [call(f"{var} = {var}.select(", items)]
    return [
        call(
            f"{var} = {var}.group_by({names_list(groups)}, maintain_order=True).agg(",
            items,
        )
    ]


def step_pivot(t, var, spec, p, _):
    header, value = p["header_column"], p["value_column"]
    text = t.types[header] == pl.String
    pairs = [
        (quote(h["value"]) if text else h["value"], quote(h["output"]["name"]))
        for h in p["resolved_headers"]
    ]
    picked = f"{t.col(value)}.filter({t.col(header)} == başlık)"
    if p["aggregation"] == "count":
        body = f"{picked}.len().cast(pl.Int64)"
    else:
        body = metric(picked, p["aggregation"], restore(p["target"]), t.types[value])
    groups = names_list(t.name(i) for i in p["group_columns"])
    return [
        f"başlıklar = {mapping_text(pairs)}",
        f"{var} = {var}.group_by({groups}, maintain_order=True).agg(",
        f"    {body}.alias(ad)",
        "    for başlık, ad in başlıklar.items()",
        ")",
    ]


def step_unpivot(t, var, spec, p, _):
    return [
        call(
            f'{var} = {var}.with_row_index("ilk_sıra").unpivot(',
            [
                "on=" + names_list(t.name(i) for i in p["value_columns"]),
                "index="
                + names_list(["ilk_sıra", *(t.name(i) for i in p["index_columns"])]),
                f"variable_name={quote(p['variable_output']['name'])}",
                f"value_name={quote(p['value_output']['name'])}",
            ],
        ),
        f'{var} = {var}.sort("ilk_sıra", maintain_order=True).drop("ilk_sıra")',
    ]


def step_join(t, var, spec, p, _, other=None, other_var=""):
    renamed = {i["column_id"]: i["output"]["name"] for i in p["right_outputs"]}
    pairs = [
        (quote(other.name(i)), quote(n))
        for i, n in renamed.items()
        if other.name(i) != n
    ]
    right = other_var + (f".rename({mapping_text(pairs)})" if pairs else "")
    options = [
        "ikinci",
        "left_on=" + names_list(t.name(i) for i in p["left_keys"]),
        "right_on=" + names_list(renamed[i] for i in p["right_keys"]),
        f"how={quote(p['how'])}",
        "coalesce=False",
    ]
    if p["nulls_equal"]:
        options.append("nulls_equal=True")
    first, second = '"sol_sıra"', '"sağ_sıra"'
    if p["how"] == "right":
        first, second = second, first
    return [
        f'ikinci = {right}.with_row_index("sağ_sıra")',
        call(f'{var} = {var}.with_row_index("sol_sıra").join(', options),
        call(f"{var} = {var}.sort(", [f"[{first}, {second}]", "nulls_last=True"]),
        f"{var} = {var}.select({names_list(c['name'] for c in spec['output_schema'])})",
    ]


def step_append(t, var, spec, p, _, other=None, other_var=""):
    def side(table, key):
        items = []
        for m in p["mapping"]:
            name = quote(m["output"]["name"])
            if m[key] is None:
                kind = dtype_code(dtype_of(m["output"]["type"]))
                items.append(f"pl.lit(None, dtype={kind}).alias({name})")
            elif table.name(m[key]) == m["output"]["name"]:
                items.append(name)
            else:
                items.append(f"{table.col(m[key])}.alias({name})")
        return items

    return [
        call(f"üst = {var}.select(", side(t, "left_column")),
        call(f"alt = {other_var}.select(", side(other, "right_column")),
        f"{var} = pl.concat([üst, alt])",
    ]


STEPS = {
    "rename": step_rename,
    "drop": step_drop,
    "filter": step_filter,
    "missing_rows": step_missing_rows,
    "missing_columns": step_missing_columns,
    "fill": step_fill,
    "trim": step_trim,
    "map_categories": step_map,
    "category_map": step_map,
    "convert": step_convert,
    "encode_categories": step_encode,
    "ordered_fill": step_ordered_fill,
    "dedup": step_dedup,
    "outlier": step_outlier,
    "computed": step_computed,
    "date_parts": step_date_parts,
    "text_split": step_text_split,
    "text_combine": step_text_combine,
    "window": step_window,
    "aggregate": step_aggregate,
    "pivot": step_pivot,
    "unpivot": step_unpivot,
}
TWO_TABLES = {"join": step_join, "append": step_append}


# --- reading the source ------------------------------------------------------


def convert_import(name, kind, settings, strict):
    """Text column of the CSV to the type chosen at import."""
    col = f"pl.col({quote(name)})"
    loose = "" if strict else ", strict=False"
    if kind in ("int64", "float64", "decimal"):
        text = f"{col}.str.strip_chars()"
        if settings.get("thousands"):
            text += (
                f'.str.replace_all({quote(settings["thousands"])}, "", literal=True)'
            )
        if settings.get("decimal", ".") != ".":
            text += f'.str.replace({quote(settings["decimal"])}, ".", literal=True)'
        if kind == "float64":
            return f"{text}.cast(pl.Float64{loose})"
        exact = f"{text}.cast(pl.Decimal(38, 6){loose})"
        return exact if kind == "decimal" else f"{exact}.cast(pl.Int64{loose})"
    shape = settings.get("date_format") or "%Y-%m-%d"
    # Polars kesirli saniyeyi "%.f" ile okur; Python'da aynı şey ".%f" yazılır.
    shape = quote(shape.replace(".%f", "%.f"))
    if kind == "date":
        return f"{col}.str.to_date({shape}{loose})"
    if kind == "datetime":
        text = f'{col}.str.to_datetime({shape}, time_unit="us"{loose})'
        if settings.get("timezone"):
            text += f".dt.replace_time_zone({quote(settings['timezone'])}"
            if not strict:
                text += ', ambiguous="null", non_existent="null"'
            text += ")"
        return text
    if kind == "boolean":
        text = f"{col}.str.to_lowercase()"
        values = '{"true": True, "evet": True, "1": True, "false": False, "hayır": False, "0": False}'
        extra = "" if strict else ", default=None"
        return f"{text}.replace_strict({values}{extra}, return_dtype=pl.Boolean)"
    raise NoTranslation


def read_snapshot(version, path_of, var, names):
    path = str(path_of(version["snapshot_uri"]))
    return [
        f"{var} = pl.read_parquet({quote(path)})",
        f"{var} = {var}.select({names_list(names)})",
    ]


def read_csv(version, path, var):
    meta = version["import_metadata"]
    settings, columns = meta["settings"], meta["columns"]
    header, bad = settings.get("header_row", 1), bool(meta.get("bad_count"))
    names = [c["name"] for c in columns]
    lines = []
    if bad:
        lines += [
            call(
                "satırlar = satırları_oku(",
                [
                    quote(path),
                    quote(settings["delimiter"]),
                    quote(settings["encoding"]),
                    str(header),
                ],
            ),
            f"sütunlar = {names_list(names)}",
            f"{var} = pl.DataFrame(",
            '    satırlar, schema=dict.fromkeys(sütunlar, pl.String), orient="row"',
            ")",
        ]
    else:
        options = [
            quote(path),
            f"separator={quote(settings['delimiter'])}",
            f"encoding={quote('utf8' if settings['encoding'].startswith('utf-8') else settings['encoding'])}",
        ]
        if not header:
            options.append("has_header=False")
        elif header > 1:
            options.append(f"skip_lines={header - 1}")
        options += [
            "infer_schema=False",
            "empty_string_is_null=False",
            f"new_columns={names_list(names)}",
        ]
        lines.append(call(f"{var} = pl.read_csv(", options))
    markers = list(settings.get("null_markers") or ())
    types = dict(zip(names, settings["types"], strict=True))
    if markers:
        lines.append(
            f"{var} = {var}.with_columns(pl.all().replace({names_list(markers)}, None))"
        )
    typed = [n for n in names if types[n] != "text"]
    if typed and settings.get("infer_types") and "" not in markers:
        lines.append(
            f'{var} = {var}.with_columns(pl.col({names_list(typed)}).replace("", None))'
        )
    if typed:
        if bad:
            lines.append(f"metin = {var}")
        lines.append(
            call(
                f"{var} = {var}.with_columns(",
                [convert_import(n, types[n], settings, not bad) for n in typed],
            )
        )
    if bad and typed:
        lines += [
            "# Türe çevrilemeyen satırlar içe aktarılırken ayrılmıştı; burada da çıkıyor.",
            f"{var} = {var}.filter(",
            "    ~pl.any_horizontal(",
            f"        {var}[ad].is_null() & metin[ad].is_not_null()",
            f"        for ad in {names_list(typed)}".replace("\n", "\n        "),
            "    )",
            ")",
        ]
    return lines


def read_source(state, version, path_of, var):
    meta = version["import_metadata"]
    names = [c["name"] for c in meta["columns"]]
    settings = meta.get("settings") or {}
    source = next(
        (s for s in state.get("sources", []) if s["id"] == version.get("source_id")),
        {},
    )
    path = Path(source.get("path") or "")
    if (
        "delimiter" in settings
        and len(settings.get("types") or ()) == len(names)
        and path.suffix.lower() in (".csv", ".tsv", ".txt")
        and path.is_file()
    ):
        return [
            f"# Kaynak dosya: {plain(path.name)}",
            *read_csv(version, str(path), var),
        ]
    lines = [f"# Kaynak: {plain(path.name or 'içe aktarılan veri')}"]
    if path.suffix.lower() == ".parquet" and path.is_file():
        schema = pl.read_parquet_schema(path)
        if list(schema) == names and [str(v) for v in schema.values()] == [
            c["type"] for c in meta["columns"]
        ]:
            return [*lines, f"{var} = pl.read_parquet({quote(path)})"]
    return [
        *lines,
        "# Uygulamanın içe aktarırken kaydettiği kopya okunuyor. Projeyi taşırsan yolu düzelt.",
        *read_snapshot(version, path_of, var, names),
    ]


# --- whole script ------------------------------------------------------------


def parent_of(versions, version):
    """The version this one was made from; a copied table continues the original's steps."""
    for ident in (
        next(iter(version.get("parent_version_ids") or []), None),
        version.get("forked_from_version_id"),
    ):
        if ident in versions:
            return versions[ident]
    return None


def chain_of(state, version):
    versions = {v["version_id"]: v for v in state["datasets"]}
    chain = [version]
    while parent := parent_of(versions, chain[0]):
        chain.insert(0, parent)
    return chain


class Script:
    def __init__(self, state, path_of):
        self.state, self.path_of = state, path_of
        self.made = {o.get("output_version_id"): o for o in state["operations"]}
        self.versions = {v["version_id"]: v for v in state["datasets"]}
        self.tables = 0
        self.skipped = 0
        self.number = 0

    def table(self, version, var):
        self.tables += 1
        if self.tables > MAX_TABLES:
            raise NoTranslation
        chain = chain_of(self.state, version)
        lines = read_source(self.state, chain[0], self.path_of, var)
        for parent, child in zip(chain, chain[1:]):
            lines += self.step(parent, child, var)
        return lines

    def unchanged(self, parent, child):
        """No table work between the two versions (a copy, a setting or a role change)."""
        spec = (self.made.get(child["version_id"]) or {}).get("spec") or {}
        if spec.get("kind") and spec["kind"] not in UNCHANGED:
            return False
        before, after = Table(parent), Table(child)
        return before.order() == after.order() and before.rows == after.rows

    def second(self, other):
        """The other table of a two-table step: (lines that prepare it, its variable)."""
        var, number = f"tablo_{self.tables + 1}", self.number
        lines = self.table(other, var)
        return [
            "# Önce ikinci tablo hazırlanıyor.",
            *lines,
            "",
            f"# {number}. adımın devamı: iki tablo bir araya geliyor.",
        ], var

    def step(self, parent, child, var):
        if self.unchanged(parent, child):
            return []
        record = self.made.get(child["version_id"]) or {}
        spec = record.get("spec") or {}
        before, after = Table(parent), Table(child)
        kind = spec.get("kind")
        self.number += 1
        number = self.number
        title = plain(operation_label(spec) if kind else "Veri ayarı değişikliği")
        head = ["", f"# {number}. adım: {title}"]
        try:
            body = self.translate(before, spec, var, record.get("diagnostics") or {})
        except (NoTranslation, KeyError, ValueError, TypeError):
            self.skipped += 1
            body = [
                "# Bu adımın kısa bir Python karşılığı yok. Sonucu, uygulamanın bu",
                "# projede kaydettiği dosyadan okunuyor.",
                *read_snapshot(child, self.path_of, var, after.order()),
            ]
        return head + body

    def translate(self, before, spec, var, diagnostics):
        kind, p = spec["kind"], spec.get("parameters") or {}
        if kind in TWO_TABLES:
            other = self.versions[p["secondary_version_id"]]
            lines, other_var = self.second(other)
            return [
                *lines,
                *TWO_TABLES[kind](
                    before,
                    var,
                    spec,
                    p,
                    diagnostics,
                    other=Table(other),
                    other_var=other_var,
                ),
            ]
        if kind not in STEPS:
            raise NoTranslation
        return STEPS[kind](before, var, spec, p, diagnostics)


def bare(code):
    """Code without quoted text and comments, so that a column name cannot look like code."""
    code = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', code)
    return re.sub(r"#.*", "", code)


def has(code, name):
    return re.search(rf"(?<![\w.]){name}(?!\w)", code) is not None


def imports_for(code):
    lines = [f"import {m}" for m in ("csv", "math") if has(code, m)]
    for module, wanted in (
        ("datetime", ("UTC", "date", "datetime", "time")),
        ("decimal", ("Context", "Decimal")),
        ("zoneinfo", ("ZoneInfo",)),
    ):
        found = [n for n in wanted if has(code, n)]
        if found:
            lines.append(f"from {module} import " + ", ".join(found))
    return [*lines, "", "import polars as pl"] if lines else ["import polars as pl"]


def cleaning_python(state, version, path_of):
    """Whole script for `version`; `path_of` resolves a snapshot URI to a local path."""
    script = Script(state, path_of)
    body = "\n".join(script.table(version, "tablo"))
    final = Table(version)
    code = bare(body)
    used = [text.strip("\n") for name, text in HELPERS.items() if has(code, name)]
    helpers = "\n\n\n".join(used)
    nested = any(d.is_nested() or d == pl.Binary for d in final.types.values())
    save = (
        'tablo.write_parquet("veri.parquet")'
        if nested
        else 'tablo.write_csv("veri.csv")'
    )
    head = [
        "# Veri_Ufku'daki hazırlık adımlarının Python karşılığı.",
        "# Gerekli paket: pip install polars",
        *imports_for(bare(helpers) + code),
        "",
    ]
    if helpers:
        head += ["", helpers, "", ""]
    if not script.number:
        body += "\n\n# Bu tabloda henüz hazırlık adımı yok."
    size = f"{final.rows} satır, {len(final.columns)} sütun"
    tail = [
        "",
        f"# Uygulamadaki sonuç: {size}.",
        "print(tablo.shape)",
        "print(tablo.head())",
        save,
        "",
    ]
    return "\n".join(head) + "\n" + body + "\n" + "\n".join(tail)

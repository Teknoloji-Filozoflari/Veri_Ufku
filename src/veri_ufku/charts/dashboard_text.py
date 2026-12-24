"""Plain words for dashboard cards; shared by the screen and the saved page."""

AGGREGATIONS = {
    "count": "Dolu değer sayısı",
    "sum": "Toplam",
    "mean": "Ortalama",
    "min": "En küçük",
    "max": "En büyük",
}
DENOMINATORS = {
    "rows": "satır sayısına bölündü",
    "non-null": "dolu değer sayısına bölündü",
    "column-sum": "başka bir sütunun toplamına bölündü",
}
OPERATORS = {
    "eq": "eşit",
    "gte": "en az",
    "lte": "en çok",
    "contains": "içeriyor",
    "is-null": "boş olanlar",
}


def number(value):
    if value is None:
        return "Tanımsız"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return str(value)
    if value == int(value) and abs(value) < 1e15:
        return f"{int(value):,}".replace(",", ".")
    return f"{value:.6g}".replace(".", ",")


def kpi_lines(k):
    """First line is the number itself; the rest says what it is."""
    what = AGGREGATIONS.get(k.get("aggregation"), "Sayı")
    if k.get("column_name"):
        what = f"{what}: {k['column_name']}"
    if k.get("denominator_mode") in DENOMINATORS:
        what += f", {DENOMINATORS[k['denominator_mode']]}"
    lines = [number(k.get("value")), what]
    previous = k.get("previous")
    if previous:
        text = f"{k.get('period_name') or 'Önceki dönem'}: {number(previous['value'])}"
        if k.get("difference") is not None:
            text += f", fark {number(k['difference'])}"
        lines.append(text)
    if k.get("excluded_n"):
        lines.append(f"{k['excluded_n']} satır boş ya da geçersiz olduğu için atlandı")
    if k.get("warning"):
        lines.append(k["warning"])
    return lines


def filter_text(item, columns, cards):
    name = columns.get(item["column_id"], "sütun")
    operator = OPERATORS.get(item["operator"], item["operator"])
    value = "" if item["operator"] == "is-null" else f" {item['value']}"
    return f"{name} {operator}{value} ({cards})"

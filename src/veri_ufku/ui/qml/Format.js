.pragma library

// Sayıları Türkçe yaz (docs/DESIGN.md §7): %19,9 · 1.234,56 · "891 satır".
var tr = Qt.locale("tr_TR")

function valid(value) {
    return value !== null && value !== undefined && value !== "" && !isNaN(Number(value))
}

// Ondalıklı sayı: number("29.7", 1) → "29,7".
function number(value, digits) {
    if (!valid(value))
        return "—"
    return Number(value).toLocaleString(tr, "f", digits === undefined ? 1 : digits)
}

function integer(value) {
    return valid(value) ? Number(value).toLocaleString(tr, "f", 0) : "—"
}

// Oran (0–1) → "%19,9".
function percent(ratio, digits) {
    if (!valid(ratio))
        return "—"
    return "%" + Number(ratio * 100).toLocaleString(tr, "f", digits === undefined ? 1 : digits)
}

// Küçük sayılar için anlamlı basamak: 0.42 → "0,42", 80 → "80,0", 1234.5 → "1.234,5".
function compact(value) {
    if (!valid(value))
        return "—"
    var n = Math.abs(Number(value))
    var digits = n >= 100 ? 1 : n >= 1 ? 1 : n === 0 ? 0 : 2
    return Number(value).toLocaleString(tr, "f", digits)
}

// Türkçe büyük harf (İ ve ı için): upper("ilk bakış") → "İLK BAKIŞ".
function upper(text) {
    return String(text).toLocaleUpperCase(tr)
}

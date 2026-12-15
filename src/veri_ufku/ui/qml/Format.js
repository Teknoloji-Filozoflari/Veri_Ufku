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

// Hesaplanmış açıklama cümlelerini sade Türkçeye çevirir: soru önekleri ve "n=", "y=",
// "null=" gibi kısaltmalar atılır, ondalık nokta virgül olur. Sayılar değişmez.
function plainSentence(text) {
    var s = String(text === undefined || text === null ? "" : text)
    s = s.replace(/^(Ne görüyorum|Nasıl yorumlamalıyım|Neye dikkat etmeliyim)\?\s*/, "")
    s = s.replace(/^Sonraki adım:\s*/, "")
    s = s.replace(/(^|[^A-Za-zÇĞİÖŞÜçğıöşü])n≥(\d+)/g, "$1en az $2 gözlem")
    s = s.replace(/(^|[^A-Za-zÇĞİÖŞÜçğıöşü])n=(\d+(?:(?:, | ve )\d+)*)/g, "$1$2 gözlem")
    s = s.replace(/(^|[^A-Za-zÇĞİÖŞÜçğıöşü])null=(\d+)/g, "$1eksik $2")
    s = s.replace(/(^|[^A-Za-zÇĞİÖŞÜçğıöşü])y=/g, "$1değer ")
    s = s.replace(/(oran|katsayı)=/g, "$1 ")
    s = s.replace(/Shapiro–Wilk p=([0-9]+(?:\.[0-9]+)?(?:e-?\d+)?)/g, function(m, v) { return "normallik sınaması " + pLabel(Number(v)) })
    s = s.replace(/G1=(-?\d+(?:\.\d+)?)\.\s*Eşik (\d+(?:\.\d+)?);/g, "çarpıklık $1; eşik $2;")
    s = s.replace(/robust özet/g, "uç değerlere dayanıklı özet")
    s = s.replace(/(\d)\.(\d)/g, "$1,$2")
    return s.length ? s.charAt(0).toLocaleUpperCase(tr) + s.slice(1) : s
}

// "Kullanılan kayıt 891." cümlesini atar; sayfa bu bilgiyi zaten bir rozetle gösterir.
function withoutUsedRows(text) {
    var s = String(text === undefined || text === null ? "" : text)
    s = s.replace(/\s*Kullanılan kayıt \d+\.?/g, "")
    return s.trim()
}

// p değerini "p = 0,031" ya da "p < 0,0001" biçiminde yazar.
function pLabel(value) {
    if (typeof value !== "number" || !isFinite(value))
        return "p sunulmuyor"
    if (value === 0)
        return "p ≈ 0"
    if (value < 0.0001)
        return "p < 0,0001"
    return "p = " + String(Number(value.toPrecision(3))).replace(".", ",")
}

// Değerlendirme kapsamı kodlarını sade Türkçeye çevirir.
function scopeName(scope) {
    return ({ validation: "doğrulama", final_test: "son test", cv: "çapraz doğrulama", development: "geliştirme", train: "eğitim", test: "test" })[scope] || String(scope === undefined || scope === null ? "" : scope)
}
// Rapor güncelliği: Python tarafındaki "STALE · …" ya da uzun açıklama yerine sade cümle.
function plainFreshness(text) {
    var t = String(text === undefined || text === null ? "" : text)
    if (t.indexOf("STALE") === 0)
        return "Güncel değil: rapordaki kaynaklardan biri sonradan değişti ya da silindi. Raporu yeniden oluştur."
    if (t.indexOf("Dataset/run") === 0)
        return "Rapordaki kaynaklar güncel. Dış kaynakların güncelliği denetlenmez."
    return t
}
// Rapor öncesi kontrol satırlarındaki teknik sözcükleri sadeleştirir (yalnız gösterimde).
function plainReportText(text) {
    var s = String(text === undefined || text === null ? "" : text)
    s = s.replace(/dataset\/run/gi, "veri ve çalışma")
    s = s.replace(/not_recorded/g, "kayıtlı değil")
    s = s.replace(/immutable/g, "değişmez")
    return s
}

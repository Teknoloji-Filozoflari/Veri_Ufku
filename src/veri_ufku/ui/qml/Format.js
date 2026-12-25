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

// "%1 … %2" yerlerini tek seferde doldurur. Art arda .arg(), değerin içindeki "%1,5" gibi
// yüzdeleri de yer tutucu sanır; birden çok değer yazarken bu kullanılır.
function fill(text, values) {
    return String(text).replace(/%([1-9])(?![0-9])/g, function(all, place) {
        var value = values[Number(place) - 1]
        return value === undefined ? all : String(value)
    })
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
    var fold = /^cv:(\d+)$/.exec(String(scope))
    if (fold)
        return "çapraz doğrulama, " + Number(fold[1]) + ". parça"
    return ({ validation: "doğrulama", validation_threshold: "doğrulama satırları", final_test: "son test", cv: "çapraz doğrulama", development: "geliştirme", train: "eğitim", test: "test" })[scope] || String(scope === undefined || scope === null ? "" : scope)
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
// Dosya penceresinin adresini bilgisayardaki yola çevirir: boşluk ve Türkçe harf bozulmaz.
function localPath(url) {
    // Windows: /C:/Users → C:/Users
    return decodeURIComponent(String(url)).replace(/^file:\/\//, "").replace(/^\/([A-Za-z]:)/, "$1")
}
// Başarı ölçüsü kodlarını «sade ad (yaygın terim)» biçiminde yazar.
function metricName(metric) {
    return ({
        mae: "Ortalama hata (MAE)", rmse: "Büyük hatalara duyarlı hata (RMSE)", mse: "Kare hata (MSE)", r2: "Açıklanan pay (R²)",
        accuracy: "Doğruluk", balanced_accuracy: "Dengeli doğruluk", precision: "Kesinlik", recall: "Duyarlılık",
        f1: "F1 (denge puanı)", f1_macro: "F1 (denge puanı)", roc_auc: "Sınıfları ayırma gücü (ROC-AUC)",
        pr_auc: "Kesinlik–duyarlılık alanı (PR-AUC)", average_precision: "Ortalama kesinlik (AP)",
        brier: "Olasılık hatası (Brier)", log_loss: "Olasılık hatası (log kaybı)"
    })[metric] || String(metric === undefined || metric === null ? "" : metric)
}
// Doğruluk türü ölçüler yüzde, ötekiler üç basamaklı sayı olarak yazılır.
function metricValue(metric, value) {
    if (typeof value !== "number" || !isFinite(value))
        return "tanımsız"
    return ["accuracy", "balanced_accuracy", "precision", "recall"].indexOf(metric) >= 0 ? percent(value) : number(value, 3)
}
// "2026-12-23T10:05:00+00:00" → "23.12.2026 13:05" (bilgisayarın saatiyle).
function dateTime(text) {
    var d = new Date(text)
    return isNaN(d.getTime()) ? "" : Qt.formatDateTime(d, "dd.MM.yyyy HH:mm")
}

// "1; 2,5; 3", "0,1,2", "0.5,0.5" ya da "[0.5, 0.5]" yazımını sayı listesine çevirir.
// Virgül hem ondalık hem ayraç olabildiği için önce noktalı virgül ve satır sonuna bakar.
function toNumber(text) {
    const clean = String(text === undefined || text === null ? "" : text).trim().replace(",", ".")
    return clean.length ? Number(clean) : NaN
}
function toNumbers(text) {
    const clean = String(text || "").replace(/[\[\]]/g, " ").trim()
    if (!clean.length)
        return []
    let parts
    if (/[;\n]/.test(clean)) {
        parts = clean.split(/[;\n]+/)
    } else {
        parts = clean.split(/,\s+|\s+/)
        if (parts.length === 1 && ((clean.match(/,/g) || []).length > 1 || (clean.includes(",") && clean.includes("."))))
            parts = clean.split(",")
    }
    return parts.map(function(p) { return p.trim() }).filter(function(p) { return p.length > 0 }).map(toNumber)
}
// Yazı kutusuna geri konan sayı: ondalık virgül, binlik ayraç yok.
function plain(value) {
    return value === undefined || value === null ? "" : String(value).replace(".", ",")
}

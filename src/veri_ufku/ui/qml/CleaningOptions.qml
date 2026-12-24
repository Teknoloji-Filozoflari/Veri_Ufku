import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    objectName: "cleaningOptions"
    signal helpRequested(var origin, string context)
    property var kinds: ["fill", "missing_rows", "missing_columns", "dedup", "trim", "map_categories", "convert", "ordered_fill", "outlier"]
    property string kind: kinds[method.currentIndex]
    readonly property int fillMethodIndex: fillMethod.currentIndex
    property var selected: []
    property var groups: []
    property var mapping: []
    property var advice: ({
        fill: "Boş hücreleri doldurur. Çok hücre doldurursan verinin dağılımı değişir. Model eğiteceksen doldurmayı Model adımına bırakabilirsin.",
        missing_rows: "Boş hücresi olan satırları çıkarır. Satır sayısı azalır.",
        missing_columns: "Boş hücresi olan sütunları çıkarır; o sütundaki bilgi yeni sürümde olmaz.",
        dedup: "Aynı olan satırlardan birini bırakır. Aynı görünen iki satır iki ayrı olay da olabilir; önce kontrol et.",
        trim: "Metnin başındaki ve sonundaki boşlukları siler. Aradaki boşluklar ve harfler değişmez.",
        map_categories: "Yazdığın eski adları yeni adlarla değiştirir. İki adı aynı yeni ada bağlarsan aralarındaki fark kaybolur.",
        convert: "Sütunun türünü değiştirir. Çevrilemeyen değer çıkarsa işlem durur ya da o hücre boş kalır; sen seçersin.",
        ordered_fill: "Boş hücreye aynı gruptaki önceki ya da sonraki değeri yazar. Sonraki değer gelecekten bilgi taşır; model eğiteceksen öncekini seç.",
        outlier: "Çoğunluktan uzak değerleri bulur (IQR kuralı). Uzak değer hatalı demek değildir; önce işaretleyip bak."
    })
    property string helpContext: kind === "fill" ? ["clean.fill.constant", "clean.fill.mean", "clean.fill.median", "clean.fill.mode"][fillMethod.currentIndex] : kind === "ordered_fill" ? ["clean.ordered-fill.forward", "clean.ordered-fill.backward"][direction.currentIndex] : ({fill: "clean.fill", missing_rows: "clean.missing-rows", missing_columns: "clean.missing-columns", dedup: "clean.dedup", trim: "clean.trim", map_categories: "clean.map-categories", convert: "clean.convert", ordered_fill: "clean.ordered-fill", outlier: "clean.outlier"})[kind]
    spacing: Theme.md
    function invalidate() { operations.discardPreview() }
    function setMethodKind(name) {
        let idx = kinds.indexOf(name)
        if (idx < 0)
            return
        method.currentIndex = idx
        root.selected = []
        root.groups = []
        allColumns.checked = false
        multi.checked = false
        root.invalidate()
    }
    function setFillConstant() {
        setMethodKind("fill")
        fillMethod.currentIndex = 0
        root.invalidate()
    }
    function columnIndexFor(id) {
        let cols = dataView.datasetColumns || []
        for (let i = 0; i < cols.length; i++)
            if (cols[i].id === id)
                return i
        return -1
    }
    function applyInspectDraft(draft) {
        if (!draft || !draft.kind)
            return
        let params = draft.parameters || ({})
        let idx = kinds.indexOf(draft.kind)
        if (idx < 0)
            idx = 0
        method.currentIndex = idx
        let ids = draft.column_ids || []
        multi.checked = false
        allColumns.checked = !!(params.all_columns)
        if (ids.length && !allColumns.checked) {
            let ci = root.columnIndexFor(ids[0])
            if (ci >= 0)
                column.currentIndex = ci
            if (ids.length > 1) {
                multi.checked = true
                root.selected = ids.slice()
            }
        }
        if (draft.kind === "fill") {
            let methods = ["constant", "mean", "median", "mode"]
            let fillName = draft.method || params.method || "median"
            let mi = methods.indexOf(fillName)
            fillMethod.currentIndex = mi >= 0 ? mi : 2
            if (params.value !== undefined && params.value !== null)
                fillValue.text = String(params.value)
            if (params.missing === "null_nan_blank")
                missingMode.currentIndex = 2
            else if (params.missing === "null_nan")
                missingMode.currentIndex = 1
            else if (params.missing === "null")
                missingMode.currentIndex = 0
            if (params.tie_policy === "choose")
                modeTie.currentIndex = 1
            else if (params.tie_policy === "reject")
                modeTie.currentIndex = 0
        } else if (draft.kind === "missing_rows" || draft.kind === "missing_columns") {
            if (params.missing === "null_nan_blank")
                missingMode.currentIndex = 2
            else if (params.missing === "null_nan")
                missingMode.currentIndex = 1
            else if (params.missing === "null")
                missingMode.currentIndex = 0
            if (params.rule === "any")
                missingRule.currentIndex = 1
            else if (params.rule === "all")
                missingRule.currentIndex = 0
        } else if (draft.kind === "trim") {
            let sides = ["both", "left", "right"]
            let si = sides.indexOf(params.side || "both")
            trimSide.currentIndex = si >= 0 ? si : 0
        } else if (draft.kind === "dedup" || draft.kind === "ordered_fill") {
            let orderIds = params.order_columns || []
            if (orderIds.length) {
                let oi = root.columnIndexFor(orderIds[0])
                if (oi >= 0)
                    orderColumn.currentIndex = oi
            }
            descending.checked = !!params.descending
            if (draft.kind === "dedup") {
                if (params.keep === "last")
                    keep.currentIndex = 1
                else
                    keep.currentIndex = 0
            } else {
                if (params.direction === "backward")
                    direction.currentIndex = 1
                else
                    direction.currentIndex = 0
                if (params.missing === "null_nan_blank")
                    missingMode.currentIndex = 2
                else if (params.missing === "null_nan")
                    missingMode.currentIndex = 1
                else if (params.missing === "null")
                    missingMode.currentIndex = 0
                root.groups = (params.group_columns || []).slice()
            }
        } else if (draft.kind === "outlier") {
            if (params.action === "filter")
                outlierAction.currentIndex = 1
            else
                outlierAction.currentIndex = 0
            if (params.multiplier !== undefined && params.multiplier !== null)
                multiplier.text = String(params.multiplier)
            if (params.flag_name)
                flagName.text = String(params.flag_name)
        } else if (draft.kind === "map_categories") {
            if (params.mapping && params.mapping.length)
                root.mapping = params.mapping.slice()
            if (params.unmapped === "reject")
                unmapped.currentIndex = 1
            else if (params.unmapped === "keep")
                unmapped.currentIndex = 0
        } else if (draft.kind === "convert") {
            let targets = ["String", "Int64", "UInt64", "Float64", "Boolean", "Decimal", "Date", "Datetime"]
            let target = (params.target && params.target.kind) || params.target_kind || ""
            let ti = targets.indexOf(target)
            if (ti >= 0)
                targetType.currentIndex = ti
            if (params.on_error === "null")
                onError.currentIndex = 1
            else if (params.on_error === "reject")
                onError.currentIndex = 0
            if (params.date_format)
                dateFormat.text = String(params.date_format)
        }
        root.invalidate()
    }
    function preview() {
        let ids = (root.kind === "dedup" && allColumns.checked) ? dataView.datasetColumns.map(c => c.id) : (root.kind !== "outlier" && multi.checked) ? selected : [column.currentValue || ""]
        let missing = ["null", "null_nan", "null_nan_blank"][missingMode.currentIndex] || "null"
        let p = {}
        if (kind === "fill") p = {method: ["constant", "mean", "median", "mode"][fillMethod.currentIndex], missing: missing, value: fillValue.text, tie_policy: modeTie.currentIndex === 0 ? "reject" : "choose"}
        else if (kind === "missing_rows" || kind === "missing_columns") p = {missing: missing, rule: missingRule.currentIndex === 0 ? "all" : "any"}
        else if (kind === "trim") p = {side: ["both", "left", "right"][trimSide.currentIndex]}
        else if (kind === "map_categories") p = {mapping: mapping, unmapped: unmapped.currentIndex === 0 ? "keep" : "reject"}
        else if (kind === "convert") {
            let target = {kind: ["String", "Int64", "UInt64", "Float64", "Boolean", "Decimal", "Date", "Datetime"][targetType.currentIndex]}
            if (target.kind === "Decimal") { target.precision = precision.value; target.scale = scale.value }
            if (target.kind === "Datetime") { target.unit = "us"; target.zone = timezone.text.length ? timezone.text : null }
            p = {target: target, on_error: onError.currentIndex === 0 ? "reject" : "null", date_format: dateFormat.text, dst_policy: ["reject", "earliest", "latest"][dst.currentIndex]}
        } else if (kind === "dedup" || kind === "ordered_fill") {
            p = {order_columns: orderColumn.currentValue ? [orderColumn.currentValue] : [], descending: descending.checked, tie_policy: "input_order_then_rowid", null_order: "reject"}
            if (kind === "dedup") { p.keep = keep.currentIndex === 0 ? "first" : "last"; p.equality = "v1:null_equal;nan_equal;zero_equal;decimal_numeric;timezone_instant;text_exact" }
            else { p.direction = direction.currentIndex === 0 ? "forward" : "backward"; p.missing = missing; p.group_columns = groups }
        } else if (kind === "outlier") {
            p = {action: outlierAction.currentIndex === 0 ? "mark" : "filter", multiplier: multiplier.text, flag_name: flagName.text, flag_column_id: operations.newColumnId()}
        }
        if (operations.hasInspectDraft && operations.inspectDraft.origin)
            p.inspect_origin = operations.inspectDraft.origin
        operations.previewCleaning(kind, JSON.stringify(ids), JSON.stringify(p), destination.currentIndex === 0 ? "chain" : "copy")
    }
    UiCombo { accessibleLabel: "Temizlik yöntemi"; id: method; objectName: "cleaningMethod"; Layout.fillWidth: true; model: ["Eksik değer doldur", "Eksik satır kaldır", "Eksik sütun kaldır", "Tekrar kaldır", "Metin kırp", "Kategori eşle", "Tür / tarih dönüştür", "Grup içinde ileri / geri doldur", "Uzak değerleri işaretle ya da çıkar"]; enabled: !operations.busy; onActivated: { root.selected = []; root.groups = []; allColumns.checked = false; multi.checked = false; root.invalidate() } }
    UiLabel { text: root.advice[root.kind]; Layout.fillWidth: true; wrapMode: Text.WordWrap; color: Theme.secondary }
    UiLabel { text: "Sonuç nereye yazılsın?" }
    UiCombo { accessibleLabel: "Sonuç nereye yazılsın?"; id: destination; objectName: "cleaningDestination"; Layout.fillWidth: true; model: ["Bu verinin yeni sürümü", "Ayrı bir kopya"]; onActivated: root.invalidate() }
    UiLabel { text: destination.currentIndex === 0 ? "Eski sürüm korunur; çalışma verisi yeni sürüme geçer." : "Mevcut veri değişmez; sonuç ayrı bir kopyaya yazılır. Kopyada geri alma, kopyanın başlangıcına döner."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    UiCheckBox { id: allColumns; objectName: "cleaningAllColumns"; text: "Bütün sütunları karşılaştır"; visible: root.kind === "dedup"; onToggled: root.invalidate() }
    UiCheckBox { id: multi; text: "Birden çok sütun seç"; visible: root.kind !== "outlier" && !allColumns.checked; onToggled: root.invalidate() }
    UiCombo { accessibleLabel: "Temizlik sütunu"; id: column; objectName: "cleaningColumn"; model: dataView.datasetColumns; textRole: "name"; valueRole: "id"; Layout.fillWidth: true; visible: !multi.checked && !(allColumns.checked && root.kind === "dedup"); onActivated: root.invalidate() }
    Repeater {
        model: multi.checked && root.kind !== "outlier" && !allColumns.checked ? dataView.datasetColumns : []
        delegate: UiCheckBox {
            required property var modelData
            text: modelData.name; checked: root.selected.indexOf(modelData.id) >= 0
            onToggled: { let ids = root.selected.filter(id => id !== modelData.id); if (checked) ids.push(modelData.id); root.selected = ids; root.invalidate() }
        }
    }
    UiCombo { accessibleLabel: "Neler boş sayılsın?"; id: missingMode; objectName: "cleaningMissing"; model: ["Yalnız boş hücreler", "Boş hücreler ve geçersiz sayılar (NaN)", "Boş hücreler, geçersiz sayılar ve boş metin"]; Layout.fillWidth: true; visible: ["fill", "missing_rows", "missing_columns", "ordered_fill"].indexOf(root.kind) >= 0; onActivated: root.invalidate() }
    UiCombo { accessibleLabel: "Ne zaman çıkarılsın?"; id: missingRule; model: ["Hepsi boşsa", "Biri bile boşsa"]; Layout.fillWidth: true; visible: root.kind === "missing_rows" || root.kind === "missing_columns"; onActivated: root.invalidate() }
    ColumnLayout {
        visible: root.kind === "fill"; Layout.fillWidth: true
        UiCombo { accessibleLabel: "Doldurma yöntemi"; id: fillMethod; objectName: "cleaningFillMethod"; model: ["Sabit değer", "Ortalama", "Medyan", "En sık değer (mod)"]; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Yazılacak değer"; visible: fillMethod.currentIndex === 0 || fillMethod.currentIndex === 3 }
        UiTextField { id: fillValue; objectName: "cleaningValue"; Accessible.name: "Doldurma değeri"; maximumLength: 4096; Layout.fillWidth: true; visible: fillMethod.currentIndex === 0 || fillMethod.currentIndex === 3; onTextEdited: root.invalidate() }
        UiCombo { accessibleLabel: "En sık iki değer eşitse"; id: modeTie; objectName: "cleaningModeTie"; model: ["Dur ve bana sor", "Yazdığım değeri kullan"]; visible: fillMethod.currentIndex === 3; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Sütunun hepsi boşsa sabit bir değer yaz. Tam sayı sütununda ortalama kesirli çıkabilir; o zaman önce türü ondalık sayıya çevir."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    }
    UiCombo { accessibleLabel: "Hangi uçtaki boşluklar?"; id: trimSide; model: ["Baş ve son", "Yalnız baş", "Yalnız son"]; visible: root.kind === "trim"; Layout.fillWidth: true; onActivated: root.invalidate() }
    ColumnLayout {
        visible: root.kind === "map_categories"; Layout.fillWidth: true
        UiTextField { id: fromValue; objectName: "cleaningFrom"; placeholderText: "Eski ad (birebir)"; Accessible.name: "Eski ad"; Layout.fillWidth: true }
        UiTextField { id: toValue; objectName: "cleaningTo"; placeholderText: "Yeni ad"; Accessible.name: "Yeni ad"; Layout.fillWidth: true }
        UiButton { objectName: "cleaningAddMapping"; text: "Eşleştirmeyi ekle"; onClicked: { root.mapping = root.mapping.concat([{from: fromValue.text, to: toValue.text}]); root.invalidate() } }
        Repeater { model: root.mapping; delegate: UiLabel { required property var modelData; text: modelData.from + " → " + modelData.to; Layout.fillWidth: true; wrapMode: Text.WordWrap } }
        UiButton { text: "Listeyi temizle"; onClicked: { root.mapping = []; root.invalidate() } }
        UiCombo { accessibleLabel: "Listede olmayan kategoriler"; id: unmapped; model: ["Olduğu gibi kalsın", "Varsa işlemi durdur"]; Layout.fillWidth: true; onActivated: root.invalidate() }
    }
    ColumnLayout {
        visible: root.kind === "convert"; Layout.fillWidth: true
        UiCombo { accessibleLabel: "Yeni tür"; id: targetType; objectName: "cleaningTarget"; model: ["Metin", "Tam sayı", "Pozitif tam sayı", "Ondalık sayı", "Doğru/yanlış", "Kesin ondalık (para gibi)", "Tarih", "Tarih ve saat"]; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Toplam basamak ve virgülden sonraki basamak"; visible: targetType.currentIndex === 5 }
        RowLayout { visible: targetType.currentIndex === 5; UiSpinBox { Accessible.name: "Toplam basamak ve virgülden sonraki basamak"; id: precision; from: 1; to: 38; value: 38; onValueModified: root.invalidate() } UiSpinBox { Accessible.name: "Toplam basamak ve virgülden sonraki basamak"; id: scale; from: 0; to: precision.value; value: 6; onValueModified: root.invalidate() } }
        UiLabel { text: "Tarih nasıl yazılmış? Boş bırakırsan 2026-12-31 biçimi beklenir. 31.12.2026 için %d.%m.%Y yaz."; visible: targetType.currentIndex >= 6 }
        UiTextField { id: dateFormat; objectName: "cleaningDateFormat"; Accessible.name: qsTr("Tarih biçimi"); Layout.fillWidth: true; visible: targetType.currentIndex >= 6; maximumLength: 100; onTextEdited: root.invalidate() }
        UiTextField { id: timezone; placeholderText: "Örnek: Europe/Istanbul. Boş bırakabilirsin."; Accessible.name: qsTr("Saat dilimi"); Layout.fillWidth: true; visible: targetType.currentIndex === 7; maximumLength: 100; onTextEdited: root.invalidate() }
        UiCombo { accessibleLabel: "Yaz saatinde iki kez yaşanan saat"; id: dst; model: ["Varsa işlemi durdur", "Erken olanı kullan", "Geç olanı kullan"]; visible: targetType.currentIndex === 7; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiCombo { accessibleLabel: "Çevrilemeyen değer olursa"; id: onError; objectName: "cleaningOnError"; model: ["İşlemi durdur", "Boş bırak"]; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Para gibi kuruşu kuruşuna doğru kalması gereken sayılar için “Kesin ondalık” seç."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
    }
    ColumnLayout {
        visible: root.kind === "ordered_fill" || root.kind === "dedup"; Layout.fillWidth: true
        UiLabel { text: "Satırlar hangi sütuna göre sıralansın?"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        UiCombo { accessibleLabel: "Sıra sütunu"; id: orderColumn; objectName: "cleaningOrder"; model: dataView.datasetColumns; textRole: "name"; valueRole: "id"; currentIndex: -1; onModelChanged: currentIndex = -1; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiCheckBox { id: descending; text: "Büyükten küçüğe sırala"; onToggled: root.invalidate() }
        UiCombo { accessibleLabel: "Hangi satır kalsın?"; id: keep; objectName: "cleaningKeep"; model: ["İlk satır", "Son satır"]; visible: root.kind === "dedup"; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Metinler birebir aynıysa eşit sayılır; başta ya da sonda boşluk varsa önce “Metin kırp” işlemini uygula. İki boş hücre birbirine eşittir."; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        UiCombo { accessibleLabel: "Doldurma yönü"; id: direction; objectName: "cleaningDirection"; model: ["Önceki değerle", "Sonraki değerle"]; visible: root.kind === "ordered_fill"; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Grup sütunları (en az bir)"; visible: root.kind === "ordered_fill"; Layout.fillWidth: true; wrapMode: Text.WordWrap }
        Repeater {
            model: root.kind === "ordered_fill" ? dataView.datasetColumns : []
            delegate: UiCheckBox {
                required property var modelData
                text: modelData.name; checked: root.groups.indexOf(modelData.id) >= 0
                onToggled: { let ids = root.groups.filter(id => id !== modelData.id); if (checked) ids.push(modelData.id); root.groups = ids; root.invalidate() }
            }
        }
    }
    ColumnLayout {
        visible: root.kind === "outlier"; Layout.fillWidth: true
        UiCombo { accessibleLabel: "Uzak değerlere ne yapılsın?"; id: outlierAction; objectName: "cleaningOutlierAction"; model: ["Yeni bir sütunda işaretle", "O satırları çıkar"]; Layout.fillWidth: true; onActivated: root.invalidate() }
        UiLabel { text: "Uzaklık çarpanı (1,5 olağan)" }
        UiTextField { id: multiplier; text: "1.5"; Accessible.name: "Uzaklık çarpanı (1,5 olağan)"; Layout.fillWidth: true; onTextEdited: root.invalidate() }
        UiTextField { id: flagName; text: "Aykırı_adayı"; Accessible.name: "İşaret sütununun adı"; visible: outlierAction.currentIndex === 0; Layout.fillWidth: true; onTextEdited: root.invalidate() }
    }
    UiButton { visible: false; tone: "mint"; text: "Yöntem ne işe yarar?"; onClicked: root.helpRequested(this, root.helpContext) }
}

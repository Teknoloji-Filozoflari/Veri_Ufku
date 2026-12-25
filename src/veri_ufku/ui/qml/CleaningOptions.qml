import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Temizlik araçları: yöntemi seç, yalnız o yöntemin kutuları görünür. Sonuç önce önizlenir.
ColumnLayout {
    id: root
    objectName: "cleaningOptions"
    signal helpRequested(var origin, string context)
    property var kinds: ["fill", "missing_rows", "missing_columns", "dedup", "trim", "map_categories", "convert", "ordered_fill", "outlier", "encode_categories"]
    property string kind: kinds[method.currentIndex]
    readonly property int fillMethodIndex: fillMethod.currentIndex
    readonly property string columnId: column.currentValue || ""
    property var selected: []
    property var groups: []
    property var mapping: []
    property var categoryOrder: []
    readonly property var choices: [{id: "", name: qsTr("Seçin")}].concat(dataView.datasetColumns || [])
    readonly property bool usesBlank: uses(["fill", "missing_rows", "missing_columns", "ordered_fill"])
    readonly property bool usesOrder: uses(["dedup", "ordered_fill"])
    readonly property bool usesMany: multi.checked && kind !== "outlier" && !(kind === "dedup" && allColumns.checked)
    readonly property var typeNames: [qsTr("Metin"), qsTr("Tam sayı"), qsTr("Pozitif tam sayı"), qsTr("Ondalık sayı"), qsTr("Doğru / yanlış"), qsTr("Kesin ondalık (para gibi)"), qsTr("Tarih"), qsTr("Tarih ve saat")]
    readonly property var dateStyles: targetType.currentIndex === 7 ? [
        {id: "", name: "2026-12-31 14:30"},
        {id: "%d.%m.%Y %H:%M", name: "31.12.2026 14:30"},
        {id: "%d.%m.%Y %H:%M:%S", name: "31.12.2026 14:30:00"},
        {id: "%d/%m/%Y %H:%M", name: "31/12/2026 14:30"},
        {id: "%m/%d/%Y %H:%M", name: qsTr("12/31/2026 14:30 (önce ay)")},
        {id: "other", name: qsTr("Başka: biçimi yaz")}
    ] : [
        {id: "", name: "2026-12-31"},
        {id: "%d.%m.%Y", name: "31.12.2026"},
        {id: "%d/%m/%Y", name: "31/12/2026"},
        {id: "%m/%d/%Y", name: qsTr("12/31/2026 (önce ay)")},
        {id: "%Y/%m/%d", name: "2026/12/31"},
        {id: "other", name: qsTr("Başka: biçimi yaz")}
    ]
    property var advice: ({
        fill: "Boş hücreleri doldurur. Çok hücre doldurursan verinin dağılımı değişir. Model eğiteceksen doldurmayı Model adımına bırakabilirsin.",
        missing_rows: "Boş hücresi olan satırları çıkarır. Satır sayısı azalır.",
        missing_columns: "Boş hücresi olan sütunları çıkarır; o sütundaki bilgi yeni sürümde olmaz.",
        dedup: "Aynı olan satırlardan birini bırakır. Aynı görünen iki satır iki ayrı olay da olabilir; önce kontrol et.",
        trim: "Metnin başındaki ve sonundaki görünmeyen boşlukları siler. Aradaki boşluklar ve harfler değişmez.",
        map_categories: "Farklı yazılmış aynı kategorileri tek ada toplar (“ist”, “İstanbul”). İki adı aynı yeni ada bağlarsan aralarındaki fark kaybolur.",
        convert: "Sütunun türünü değiştirir. Çevrilemeyen değer çıkarsa işlem durur ya da o hücre boş kalır; sen seçersin.",
        ordered_fill: "Boş hücreye aynı gruptaki önceki ya da sonraki değeri yazar. Sonraki değer gelecekten bilgi taşır; model eğiteceksen öncekini seç.",
        outlier: "Çoğunluktan uzak değerleri bulur (çeyrekler arası genişlik kuralı). Uzak değer hatalı demek değildir; önce işaretleyip bak.",
        encode_categories: "Kategorileri modelin okuyabileceği sayılara çevirir. Her kategoriye ayrı 0/1 sütunu açabilir ya da kategorileri sırayla numaralayabilir. Model eğiteceksen Model adımı bunu kendisi de yapabilir."
    })
    property string helpContext: kind === "fill" ? ["clean.fill.constant", "clean.fill.mean", "clean.fill.median", "clean.fill.mode"][fillMethod.currentIndex] : kind === "ordered_fill" ? ["clean.ordered-fill.forward", "clean.ordered-fill.backward"][direction.currentIndex] : ({fill: "clean.fill", missing_rows: "clean.missing-rows", missing_columns: "clean.missing-columns", dedup: "clean.dedup", trim: "clean.trim", map_categories: "clean.map-categories", convert: "clean.convert", ordered_fill: "clean.ordered-fill", outlier: "clean.outlier", encode_categories: "clean.encode-categories"})[kind]
    spacing: Theme.md
    function uses(names) { return names.indexOf(kind) >= 0 }
    function invalidate() { operations.discardPreview() }
    function setMethodKind(name) {
        let idx = kinds.indexOf(name)
        if (idx < 0)
            return
        method.currentIndex = idx
        root.reset()
    }
    function reset() {
        root.selected = []
        root.groups = []
        allColumns.checked = false
        multi.checked = false
        // Uzak değer yalnız sayılarda, metin temizliği yalnız metinde yapılır; uymayan sütun seçili kalmasın.
        root.categoryOrder = []
        let fits = root.kind === "encode_categories" ? /^(text|string|bool|u?int)/i : root.kind === "outlier" ? /^(u?int|float|decimal)/i : root.uses(["trim", "map_categories"]) ? /^(text|string)/i : null
        let cols = dataView.datasetColumns || []
        if (fits && !fits.test((cols[column.currentIndex] || {}).type || "")) {
            let first = cols.findIndex(c => fits.test(c.type || ""))
            if (first >= 0)
                column.currentIndex = first
        }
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
        } else if (draft.kind === "encode_categories") {
            encodeMethod.currentIndex = params.method === "codes" ? 1 : 0
            encodeSource.currentIndex = params.source === "drop" ? 1 : 0
            encodeUnlisted.currentIndex = params.unlisted === "null" ? 1 : 0
            root.categoryOrder = (params.order || []).slice()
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
            if (params.date_format && !dateStyle.select(String(params.date_format))) {
                dateStyle.select("other")
                dateFormat.text = String(params.date_format)
            }
        }
        root.invalidate()
    }
    function preview() {
        let ids = (root.kind === "dedup" && allColumns.checked) ? dataView.datasetColumns.map(c => c.id) : root.usesMany ? selected : [column.currentValue || ""]
        let missing = ["null", "null_nan", "null_nan_blank"][missingMode.currentIndex] || "null"
        let p = {}
        if (kind === "fill") p = {method: ["constant", "mean", "median", "mode"][fillMethod.currentIndex], missing: missing, value: fillValue.text, tie_policy: modeTie.currentIndex === 0 ? "reject" : "choose"}
        else if (kind === "missing_rows" || kind === "missing_columns") p = {missing: missing, rule: missingRule.currentIndex === 0 ? "all" : "any"}
        else if (kind === "trim") p = {side: ["both", "left", "right"][trimSide.currentIndex]}
        else if (kind === "map_categories") p = {mapping: mapping, unmapped: unmapped.currentIndex === 0 ? "keep" : "reject"}
        else if (kind === "convert") {
            let target = {kind: ["String", "Int64", "UInt64", "Float64", "Boolean", "Decimal", "Date", "Datetime"][targetType.currentIndex]}
            if (target.kind === "Decimal") { target.precision = precision.value; target.scale = scale.value }
            if (target.kind === "Datetime") { target.unit = "us"; target.zone = (zone.currentValue === "other" ? zoneName.text.trim() : zone.currentValue) || null }
            p = {target: target, on_error: onError.currentIndex === 0 ? "reject" : "null", date_format: targetType.currentIndex < 6 ? "" : dateStyle.currentValue === "other" ? dateFormat.text : dateStyle.currentValue || "", dst_policy: ["reject", "earliest", "latest"][dst.currentIndex]}
        } else if (kind === "dedup" || kind === "ordered_fill") {
            p = {order_columns: orderColumn.currentValue ? [orderColumn.currentValue] : [], descending: descending.checked, tie_policy: "input_order_then_rowid", null_order: "reject"}
            if (kind === "dedup") { p.keep = keep.currentIndex === 0 ? "first" : "last"; p.equality = "v1:null_equal;nan_equal;zero_equal;decimal_numeric;timezone_instant;text_exact" }
            else { p.direction = direction.currentIndex === 0 ? "forward" : "backward"; p.missing = missing; p.group_columns = groups }
        } else if (kind === "outlier") {
            p = {action: outlierAction.currentIndex === 0 ? "mark" : "filter", multiplier: multiplier.text.trim().replace(",", "."), flag_name: flagName.text, flag_column_id: operations.newColumnId()}
        }
        else if (kind === "encode_categories")
            p = {method: encodeMethod.currentIndex === 0 ? "indicators" : "codes", order: orderList.visible ? categoryOrder : [], unlisted: encodeUnlisted.currentIndex === 0 ? "reject" : "null", source: encodeSource.currentIndex === 0 ? "keep" : "drop"}
        if (operations.hasInspectDraft && operations.inspectDraft.origin)
            p.inspect_origin = operations.inspectDraft.origin
        operations.previewCleaning(kind, JSON.stringify(ids), JSON.stringify(p), destination.currentIndex === 0 ? "chain" : "copy")
    }
    SettingGrid {
        UiCombo {
            id: method
            objectName: "cleaningMethod"
            accessibleLabel: qsTr("Ne yapmak istiyorsun?")
            Layout.fillWidth: true
            model: [qsTr("Boş hücreleri doldur"), qsTr("Boş hücreli satırları çıkar"), qsTr("Boş hücreli sütunları çıkar"), qsTr("Tekrar eden satırları çıkar"), qsTr("Metindeki boşlukları temizle"), qsTr("Kategorileri birleştir"), qsTr("Sütunun türünü değiştir"), qsTr("Önceki ya da sonraki değerle doldur"), qsTr("Uzak değerleri işaretle ya da çıkar"), qsTr("Kategoriyi sayıya çevir")]
            enabled: !operations.busy
            onActivated: root.reset()
        }
        UiCombo {
            id: destination
            objectName: "cleaningDestination"
            accessibleLabel: qsTr("Sonuç nereye yazılsın?")
            Layout.fillWidth: true
            model: [qsTr("Bu verinin yeni sürümü"), qsTr("Ayrı bir kopya")]
            onActivated: root.invalidate()
        }
    }
    HintText { text: root.advice[root.kind] }

    // --- Hangi sütunlar ---
    UiCheckBox { id: allColumns; objectName: "cleaningAllColumns"; text: qsTr("Bütün sütunları karşılaştır"); visible: root.kind === "dedup"; onToggled: root.invalidate() }
    UiCheckBox { id: multi; objectName: "cleaningMany"; text: qsTr("Birden çok sütun seç"); visible: root.kind !== "outlier" && !allColumns.checked; onToggled: root.invalidate() }
    ColumnPicker {
        visible: root.usesMany
        label: qsTr("Sütun")
        emptyText: qsTr("Henüz sütun eklenmedi. Listeden seçip ekle.")
        fieldName: "cleaningManyColumn"
        buttonName: "cleaningManyAdd"
        columns: root.choices
        selected: root.selected
        maximum: 1000
        onEdited: function(values) { root.selected = values; root.invalidate() }
    }

    // --- Yöntemin ayarları ---
    SettingGrid {
        UiCombo {
            id: column
            objectName: "cleaningColumn"
            visible: !multi.checked && !(allColumns.checked && root.kind === "dedup")
            accessibleLabel: qsTr("Sütun")
            Layout.fillWidth: true
            model: dataView.datasetColumns
            textRole: "name"
            valueRole: "id"
            onActivated: root.invalidate()
        }
        UiCombo {
            id: missingMode
            objectName: "cleaningMissing"
            visible: root.usesBlank
            accessibleLabel: qsTr("Neler boş sayılsın?")
            Layout.fillWidth: true
            model: [qsTr("Yalnız boş hücreler"), qsTr("Boş hücreler ve geçersiz sayılar"), qsTr("Boş hücreler, geçersiz sayılar ve boş metin")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: missingRule
            objectName: "cleaningMissingRule"
            visible: root.uses(["missing_rows", "missing_columns"])
            accessibleLabel: qsTr("Ne zaman çıkarılsın?")
            Layout.fillWidth: true
            model: [qsTr("Hepsi boşsa"), qsTr("Biri bile boşsa")]
            onActivated: root.invalidate()
        }

        // Boş hücreleri doldur
        UiCombo {
            id: fillMethod
            objectName: "cleaningFillMethod"
            visible: root.kind === "fill"
            accessibleLabel: qsTr("Neyle doldurulsun?")
            Layout.fillWidth: true
            model: [qsTr("Yazdığım değer"), qsTr("Ortalama"), qsTr("Ortanca (medyan)"), qsTr("En sık değer")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: modeTie
            objectName: "cleaningModeTie"
            visible: root.kind === "fill" && fillMethod.currentIndex === 3
            accessibleLabel: qsTr("En sık iki değer eşitse")
            Layout.fillWidth: true
            model: [qsTr("Dur ve bana sor"), qsTr("Yazdığım değeri kullan")]
            onActivated: root.invalidate()
        }
        UiTextField {
            id: fillValue
            objectName: "cleaningValue"
            visible: root.kind === "fill" && (fillMethod.currentIndex === 0 || (fillMethod.currentIndex === 3 && modeTie.currentIndex === 1))
            label: qsTr("Yazılacak değer")
            placeholderText: qsTr("Örnek: 0 ya da Bilinmiyor")
            maximumLength: 4096
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }

        // Metindeki boşluklar
        UiCombo {
            id: trimSide
            objectName: "cleaningTrimSide"
            visible: root.kind === "trim"
            accessibleLabel: qsTr("Hangi uçtaki boşluklar?")
            Layout.fillWidth: true
            model: [qsTr("Baş ve son"), qsTr("Yalnız baş"), qsTr("Yalnız son")]
            onActivated: root.invalidate()
        }

        // Kategoriler
        UiCombo {
            id: unmapped
            objectName: "cleaningUnmapped"
            visible: root.kind === "map_categories"
            accessibleLabel: qsTr("Listede olmayan kategoriler")
            Layout.fillWidth: true
            model: [qsTr("Olduğu gibi kalsın"), qsTr("Varsa işlemi durdur")]
            onActivated: root.invalidate()
        }

        // Kategoriyi sayıya çevir
        UiCombo {
            id: encodeMethod
            objectName: "cleaningEncodeMethod"
            visible: root.kind === "encode_categories"
            accessibleLabel: qsTr("Nasıl çevrilsin?")
            Layout.fillWidth: true
            model: [qsTr("Her kategoriye 0/1 sütunu"), qsTr("Sıra numarası (0, 1, 2…)")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: encodeSource
            objectName: "cleaningEncodeSource"
            visible: root.kind === "encode_categories"
            accessibleLabel: qsTr("Eski sütun")
            Layout.fillWidth: true
            model: [qsTr("Kalsın"), qsTr("Çıkarılsın")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: encodeUnlisted
            objectName: "cleaningEncodeUnlisted"
            visible: orderList.visible && root.categoryOrder.length > 0
            accessibleLabel: qsTr("Listede olmayan kategoriler")
            Layout.fillWidth: true
            model: [qsTr("Varsa işlemi durdur"), qsTr("O hücreyi boş bırak")]
            onActivated: root.invalidate()
        }

        // Tür değiştirme
        UiCombo {
            id: targetType
            objectName: "cleaningTarget"
            visible: root.kind === "convert"
            accessibleLabel: qsTr("Yeni tür")
            Layout.fillWidth: true
            model: root.typeNames
            onActivated: root.invalidate()
        }
        UiCombo {
            id: onError
            objectName: "cleaningOnError"
            visible: root.kind === "convert"
            accessibleLabel: qsTr("Çevrilemeyen değer olursa")
            Layout.fillWidth: true
            model: [qsTr("İşlemi durdur"), qsTr("O hücreyi boş bırak")]
            onActivated: root.invalidate()
        }
        LabeledField {
            visible: root.kind === "convert" && targetType.currentIndex === 5
            label: qsTr("Toplam kaç basamak?")
            UiSpinBox { id: precision; objectName: "cleaningPrecision"; from: 1; to: 38; value: 38; Layout.fillWidth: true; Accessible.name: qsTr("Toplam kaç basamak?"); onValueModified: root.invalidate() }
        }
        LabeledField {
            visible: root.kind === "convert" && targetType.currentIndex === 5
            label: qsTr("Virgülden sonra kaç basamak?")
            UiSpinBox { id: scale; objectName: "cleaningScale"; from: 0; to: precision.value; value: 6; Layout.fillWidth: true; Accessible.name: qsTr("Virgülden sonra kaç basamak?"); onValueModified: root.invalidate() }
        }
        ChoiceCombo {
            id: dateStyle
            objectName: "cleaningDateStyle"
            visible: root.kind === "convert" && targetType.currentIndex >= 6
            label: qsTr("Verideki yazılışı")
            model: root.dateStyles
            onActivated: root.invalidate()
        }
        UiTextField {
            id: dateFormat
            objectName: "cleaningDateFormat"
            visible: dateStyle.visible && dateStyle.currentValue === "other"
            label: qsTr("Biçim")
            placeholderText: "%d-%m-%Y"
            maximumLength: 100
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        ChoiceCombo {
            id: zone
            objectName: "cleaningZone"
            visible: root.kind === "convert" && targetType.currentIndex === 7
            label: qsTr("Saat dilimi")
            model: [
                {id: "", name: qsTr("Saat dilimi yok")},
                {id: "Europe/Istanbul", name: qsTr("Türkiye")},
                {id: "UTC", name: "UTC"},
                {id: "Europe/Berlin", name: qsTr("Orta Avrupa")},
                {id: "Europe/London", name: qsTr("Birleşik Krallık")},
                {id: "America/New_York", name: "New York"},
                {id: "other", name: qsTr("Başka: adını yaz")}
            ]
            onActivated: root.invalidate()
        }
        UiTextField {
            id: zoneName
            objectName: "cleaningZoneName"
            visible: zone.visible && zone.currentValue === "other"
            label: qsTr("Saat diliminin adı")
            placeholderText: "Asia/Tokyo"
            maximumLength: 100
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        UiCombo {
            id: dst
            objectName: "cleaningDst"
            visible: zone.visible && zone.currentIndex > 0
            accessibleLabel: qsTr("Yaz saatinde iki kez yaşanan saat")
            Layout.fillWidth: true
            model: [qsTr("Varsa işlemi durdur"), qsTr("Erken olanı kullan"), qsTr("Geç olanı kullan")]
            onActivated: root.invalidate()
        }

        // Sıraya göre çalışanlar
        UiCombo {
            id: orderColumn
            objectName: "cleaningOrder"
            visible: root.usesOrder
            accessibleLabel: qsTr("Satırlar neye göre sıralansın?")
            Layout.fillWidth: true
            model: dataView.datasetColumns
            textRole: "name"
            valueRole: "id"
            currentIndex: -1
            displayText: currentIndex < 0 ? qsTr("Sütun seçin") : currentText
            onModelChanged: currentIndex = -1
            onActivated: root.invalidate()
        }
        UiCombo {
            id: keep
            objectName: "cleaningKeep"
            visible: root.kind === "dedup"
            accessibleLabel: qsTr("Hangi satır kalsın?")
            Layout.fillWidth: true
            model: [qsTr("İlk satır"), qsTr("Son satır")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: direction
            objectName: "cleaningDirection"
            visible: root.kind === "ordered_fill"
            accessibleLabel: qsTr("Hangi değer yazılsın?")
            Layout.fillWidth: true
            model: [qsTr("Önceki değer"), qsTr("Sonraki değer")]
            onActivated: root.invalidate()
        }

        // Uzak değerler
        UiCombo {
            id: outlierAction
            objectName: "cleaningOutlierAction"
            visible: root.kind === "outlier"
            accessibleLabel: qsTr("Uzak değerlere ne yapılsın?")
            Layout.fillWidth: true
            model: [qsTr("Yeni bir sütunda işaretle"), qsTr("O satırları çıkar")]
            onActivated: root.invalidate()
        }
        UiTextField {
            id: flagName
            objectName: "cleaningFlagName"
            visible: root.kind === "outlier" && outlierAction.currentIndex === 0
            label: qsTr("İşaret sütununun adı")
            text: "Aykırı_adayı"
            maximumLength: 200
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        UiTextField {
            id: multiplier
            objectName: "cleaningMultiplier"
            visible: root.kind === "outlier"
            label: qsTr("Uzaklık çarpanı (olağanı 1,5)")
            text: "1,5"
            maximumLength: 20
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
    }
    UiCheckBox { id: descending; objectName: "cleaningDescending"; text: qsTr("Büyükten küçüğe sırala"); visible: root.usesOrder; onToggled: root.invalidate() }

    // --- Grup sütunları ---
    ColumnPicker {
        visible: root.kind === "ordered_fill"
        label: qsTr("Grup sütunu")
        emptyText: qsTr("En az bir grup sütunu ekle; değer yalnız aynı gruptaki satırlardan alınır.")
        buttonText: qsTr("Grubu ekle")
        fieldName: "cleaningGroupColumn"
        buttonName: "cleaningAddGroup"
        columns: root.choices
        selected: root.groups
        onEdited: function(values) { root.groups = values; root.invalidate() }
    }

    // --- Kategorilerin sırası ---
    ColumnLayout {
        id: orderList
        objectName: "cleaningOrderList"
        visible: root.kind === "encode_categories" && encodeMethod.currentIndex === 1 && !root.usesMany
        Layout.fillWidth: true
        spacing: Theme.sm
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiTextField { id: orderValue; objectName: "cleaningOrderValue"; label: qsTr("Sıradaki kategori"); placeholderText: qsTr("Örnek: düşük"); Layout.fillWidth: true; onAccepted: orderAdd.clicked() }
            UiButton {
                id: orderAdd
                objectName: "cleaningOrderAdd"
                text: qsTr("Listeye ekle")
                leadIcon: "plus"
                enabled: orderValue.text.length > 0
                onClicked: {
                    if (orderValue.text.length === 0)
                        return
                    root.categoryOrder = root.categoryOrder.filter(v => v !== orderValue.text).concat([orderValue.text])
                    orderValue.text = ""
                    root.invalidate()
                }
            }
        }
        HintText {
            text: root.categoryOrder.length === 0 ? qsTr("Kategorilerin doğal bir sırası varsa (düşük, orta, yüksek) küçükten büyüğe ekle. Boş bırakırsan alfabe sırası kullanılır.") : qsTr("Çıkarmak istediğin kategoriye bas.")
        }
        Flow {
            visible: root.categoryOrder.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: root.categoryOrder
                UiButton {
                    required property string modelData
                    required property int index
                    text: qsTr("%1: %2").arg(index).arg(modelData)
                    trailIcon: "x"
                    Accessible.name: qsTr("%1 kategorisini listeden çıkar").arg(modelData)
                    onClicked: { root.categoryOrder = root.categoryOrder.filter((v, i) => i !== index); root.invalidate() }
                }
            }
        }
    }

    // --- Kategori eşleştirme listesi ---
    ColumnLayout {
        visible: root.kind === "map_categories"
        Layout.fillWidth: true
        spacing: Theme.sm
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            UiTextField { id: fromValue; objectName: "cleaningFrom"; label: qsTr("Verideki ad"); placeholderText: qsTr("Örnek: ist"); Layout.fillWidth: true }
            UiTextField { id: toValue; objectName: "cleaningTo"; label: qsTr("Yeni ad"); placeholderText: qsTr("Örnek: İstanbul"); Layout.fillWidth: true }
            UiButton {
                objectName: "cleaningAddMapping"
                text: qsTr("Listeye ekle")
                leadIcon: "plus"
                enabled: fromValue.text.length > 0
                onClicked: {
                    root.mapping = root.mapping.filter(m => m.from !== fromValue.text).concat([{from: fromValue.text, to: toValue.text}])
                    fromValue.text = ""
                    root.invalidate()
                }
            }
        }
        HintText {
            text: root.mapping.length === 0 ? qsTr("Henüz ad eklenmedi. Eski adı verideki gibi, büyük ve küçük harfine dikkat ederek yaz.") : qsTr("Çıkarmak istediğin satıra bas.")
        }
        Flow {
            visible: root.mapping.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: root.mapping
                UiButton {
                    required property var modelData
                    required property int index
                    text: qsTr("%1 yerine %2").arg(modelData.from).arg(modelData.to.length > 0 ? modelData.to : qsTr("boş metin"))
                    trailIcon: "x"
                    Accessible.name: qsTr("%1 satırını listeden çıkar").arg(modelData.from)
                    onClicked: { root.mapping = root.mapping.filter((m, i) => i !== index); root.invalidate() }
                }
            }
        }
    }
    HintText {
        visible: text.length > 0
        text: root.kind === "fill" && fillMethod.currentIndex === 1 ? qsTr("Tam sayı sütununda ortalama kesirli çıkabilir; o zaman önce türü ondalık sayıya çevir.")
            : root.kind === "dedup" ? qsTr("Metinler birebir aynıysa eşit sayılır, iki boş hücre de eşittir. Yazım farkı varsa önce “Metindeki boşlukları temizle” ya da “Kategorileri birleştir” aracını kullan.")
            : root.kind === "convert" && targetType.currentIndex === 3 ? qsTr("Kuruşu kuruşuna doğru kalması gereken sayılarda “Kesin ondalık” seç.")
            : root.kind === "encode_categories" && encodeMethod.currentIndex === 0 ? qsTr("Bir sütunda en çok 50 kategori olabilir. Daha çoksa önce az görülenleri “Kategorileri birleştir” ile topla.")
            : dateFormat.visible ? qsTr("%d gün, %m ay, %Y yıl, %H saat, %M dakika demektir. 31-12-2026 için %d-%m-%Y yaz.")
            : ""
    }
}

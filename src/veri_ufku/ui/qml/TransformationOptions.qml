import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Yeni sütun ve tablo dönüşümleri: yöntemi seç, yalnız o yöntemin kutuları görünür. Sonuç önce önizlenir.
ColumnLayout {
    id: root
    objectName: "transformationOptions"
    signal helpRequested(var origin, string context)
    property var kinds: ["computed", "text_split", "text_combine", "date_parts", "aggregate", "pivot", "unpivot", "append", "join", "country_iso", "window"]
    property string kind: kinds[method.currentIndex]
    property var selected: []
    property var groups: []
    property var metrics: []
    property var keyPairs: []
    property var mapping: []
    readonly property var columns: operations.transformColumns
    readonly property var choices: [{id: "", name: qsTr("Seçin")}].concat(columns)
    readonly property var other: operations.secondaryDatasets[secondary.currentIndex] || ({})
    readonly property var rightColumns: other.columns || []
    readonly property bool usesColumn: uses(["text_split", "date_parts", "window", "aggregate", "pivot", "country_iso"])
        && !(kind === "aggregate" && metricMethod.currentIndex === 0)
    readonly property bool usesOther: uses(["join", "append"])
    readonly property bool makesTable: uses(["aggregate", "pivot", "unpivot", "append", "join"])
    readonly property string equality: "v1:null_equal;nan_reject;zero_equal;decimal_numeric;timezone_instant;text_exact"
    readonly property var metricNames: ({count: qsTr("satır sayısı"), count_valid: qsTr("dolu hücre sayısı"), sum: qsTr("toplam"), mean: qsTr("ortalama"), min: qsTr("en küçük"), max: qsTr("en büyük")})
    readonly property var advice: ({
        computed: qsTr("Var olan sütunlardan yeni bir sütun hesaplar. Boş hücrenin sonucu boş kalır."),
        text_split: qsTr("Metni yazdığın ayraçtan iki yeni sütuna böler. Asıl sütun kalır."),
        text_combine: qsTr("Seçtiğin sütunları seçim sırasıyla tek metinde birleştirir."),
        date_parts: qsTr("Tarihten yıl, ay, gün, hafta ya da saat sütunu çıkarır. Haftanın günü pazartesi 1, pazar 7’dir."),
        window: qsTr("Önceki satırlara bakıp yeni sütun üretir. İlk satırların öncesi olmadığı için boş kalır."),
        aggregate: qsTr("Aynı gruptaki satırları tek satırda özetler. Grup sütunu eklemezsen bütün veri tek satır olur."),
        pivot: qsTr("Bir sütundaki her değeri ayrı sütuna çevirir."),
        unpivot: qsTr("Yan yana duran sütunları alt alta satırlara çevirir. Değer sütunlarının türü aynı olmalı."),
        append: qsTr("İkinci verinin satırlarını bu verinin altına ekler."),
        join: qsTr("İki veriyi ortak bir sütundan yan yana getirir. Ortak değer iki tarafta da tekrar ederse satırlar çoğalır; önizleme bunu gösterir."),
        country_iso: qsTr("Ülke adını 3 harfli ülke koduna çevirir (Türkiye, TUR). Kodla birleştirince yazım farkı yüzünden ülke kaybetmezsin.")
    })
    spacing: Theme.md
    Layout.fillWidth: true

    function uses(names) { return names.indexOf(kind) >= 0 }
    function reset() { selected = []; groups = []; metrics = []; keyPairs = []; mapping = []; invalidate() }
    function invalidate() { warning.text = ""; operations.discardPreview() }
    function setMethodKind(name) {
        let idx = kinds.indexOf(name)
        if (idx < 0)
            return
        method.currentIndex = idx
        reset()
    }
    function output(name, type) { return {id: operations.newColumnId(), name: name, original_name: name, type: type} }
    function descriptor(type) {
        if (type === "decimal") return {kind:"Decimal",precision:38,scale:6}
        if (type === "datetime") return {kind:"Datetime",unit:"us",zone:null}
        if (type === "Decimal") return {kind: "Decimal", precision: 38, scale: scale.value}
        if (type.indexOf("Decimal(") === 0) { let m = /precision=(\d+), scale=(\d+)/.exec(type); return {kind:"Decimal", precision:Number(m[1]), scale:Number(m[2])} }
        if (type.indexOf("Datetime(") === 0) { let m = /time_unit='([^']+)', time_zone=(None|'([^']+)')/.exec(type); return {kind:"Datetime",unit:m[1],zone:m[3] || null} }
        return {kind: ({text:"String",int64:"Int64",float64:"Float64",decimal:"Decimal",date:"Date",datetime:"Datetime",boolean:"Boolean"})[type] || type}
    }
    function typeText(d) { if (d.kind === "Decimal") return "Decimal(precision="+d.precision+", scale="+d.scale+")"; if (d.kind === "Datetime") return "Datetime(time_unit='"+d.unit+"', time_zone="+(d.zone ? "'"+d.zone+"'" : "None")+")"; return d.kind }
    function target() { return descriptor(["Decimal", "Int64", "Float64", "String", "Boolean"][targetType.currentIndex]) }
    function col(id) { return columns.find(c => c.id === id) || {} }
    function rightName(id) { return (rightColumns.find(c => c.id === id) || {}).name || "" }

    // Formülde sütunlar [ad] diye yazılır; hesaba kalıcı kimlikleri gider.
    function formula() {
        let text = expression.text
        columns.forEach(c => { text = text.split("[" + c.name + "]").join('col("' + c.id + '")') })
        let unknown = /\[([^\]]*)\]/.exec(text)
        if (unknown)
            throw new Error(qsTr("“%1” adlı bir sütun yok. Adı sütun listesindeki gibi yaz.").arg(unknown[1]))
        return text
    }
    function metric() {
        let m = ["count", "count_valid", "sum", "mean", "min", "max"][metricMethod.currentIndex]
        let source = col(column.currentValue)
        let dt = ["count", "count_valid"].indexOf(m) >= 0 ? {kind: "Int64"} : ["min", "max"].indexOf(m) >= 0 ? descriptor(source.type) : target()
        return {column_id: m === "count" ? null : column.currentValue, method: m, target: dt, output: output(metricName.text.trim() || metricName.placeholderText, typeText(dt))}
    }
    function pairs() { return keyPairs.length ? keyPairs : [{left: leftKey.currentValue, right: rightKey.currentValue}] }
    // İkinci veriden gelen sütunun adı bu veride varsa sonuna ek konur.
    function joinedNames() {
        let taken = columns.map(c => c.name)
        return rightColumns.map(c => {
            let name = c.name
            while (taken.indexOf(name) >= 0) name += suffix.text || "_2"
            taken.push(name)
            return name
        })
    }
    function guessKey() {
        let twin = rightColumns.find(c => c.name === leftKey.currentText)
        if (twin) rightKey.select(twin.id)
    }
    function chooseOther() {
        let i = operations.secondaryDatasets.findIndex(d => !d.current)
        if (i >= 0) secondary.currentIndex = i
        guessKey()
    }
    onKindChanged: if (usesOther) Qt.callLater(chooseOther)
    function prepareMapping() {
        let used = []
        let items = columns.map(c => { let twin = rightColumns.find(r => r.name === c.name); if (twin) used.push(twin.id); return {left_column: c.id, right_column: twin ? twin.id : null, output: output(c.name, typeText(descriptor(c.type)))} })
        rightColumns.filter(c => used.indexOf(c.id) < 0).forEach(c => { let name = c.name; if (items.some(m => m.output.name === name)) name += "_sağ"; items.push({left_column: null, right_column: c.id, output: output(name, typeText(descriptor(c.type)))}) })
        mapping = items
        approved.checked = false
        invalidate()
    }
    function parameters() {
        let t = target(), limit = maxRows.value, name = outputName.text, one = [column.currentValue]
        if (kind === "computed") {
            let text = formula()
            return [columns.filter(c => text.indexOf(c.id) >= 0).map(c => c.id), {expression: text, target: t, output: output(name, typeText(t)), zero_policy: zeroPolicy.currentIndex === 0 ? "reject" : "null"}]
        }
        if (kind === "text_split")
            return [one, {delimiter: separator.text, from_end: fromEnd.checked, outputs: [output(name, "String"), output(secondName.text, "String")]}]
        if (kind === "text_combine")
            return [selected, {separator: separator.text, null_policy: nullPolicy.currentIndex === 0 ? "propagate" : "skip", output: output(name, "String")}]
        if (kind === "country_iso")
            return [one, {output: output(name, "String")}]
        if (kind === "date_parts")
            return [one, {timezone: zone.currentValue === "other" ? zoneName.text.trim() : zone.currentValue, parts: [{part: ["year", "month", "day", "weekday", "week", "quarter", "hour", "minute"][datePart.currentIndex], output: output(name, "Int64")}]}]
        if (kind === "window") {
            let fn = ["lag", "diff", "rolling_mean", "rolling_median"][windowFunction.currentIndex], type = col(column.currentValue).type || ""
            let outType = fn === "lag" ? typeText(descriptor(type)) : fn === "diff" ? (type.toLowerCase().indexOf("float") === 0 ? "Float64" : "Int64") : "Float64"
            let ordered = windowOrder.currentIndex === 1
            return [ordered ? one.concat([windowOrderColumn.currentValue]) : one, {function: fn, periods: windowPeriods.value, order: ordered ? "column" : "row", output: output(name, outType)}]
        }
        if (kind === "aggregate") {
            let list = metrics.length ? metrics : [metric()]
            let ids = groups.concat(list.map(m => m.column_id).filter(i => i !== null && groups.indexOf(i) < 0))
            return [Array.from(new Set(ids)), {group_columns: groups, metrics: list, equality: equality, max_output_rows: limit}]
        }
        if (kind === "pivot") {
            let agg = ["reject", "count", "sum", "mean", "min", "max"][aggregation.currentIndex]
            let dt = agg === "count" ? {kind: "Int64"} : ["reject", "min", "max"].indexOf(agg) >= 0 ? descriptor(col(column.currentValue).type) : t
            return [Array.from(new Set(groups.concat([header.currentValue, column.currentValue]))), {group_columns: groups, header_column: header.currentValue, value_column: column.currentValue, aggregation: agg, target: dt, equality: equality, max_output_rows: limit}]
        }
        if (kind === "unpivot") {
            if (!selected.length)
                throw new Error(qsTr("Alt alta gelecek değer sütunlarını ekle."))
            return [Array.from(new Set(groups.concat(selected))), {index_columns: groups, value_columns: selected, variable_output: output(name, "String"), value_output: output(secondName.text, typeText(descriptor(col(selected[0]).type))), max_output_rows: limit}]
        }
        if (kind === "join") {
            let keys = pairs(), names = joinedNames()
            return [keys.map(k => k.left), {secondary_version_id: other.version_id, left_keys: keys.map(k => k.left), right_keys: keys.map(k => k.right), how: ["inner", "left", "right", "full"][joinType.currentIndex], nulls_equal: nullJoin.checked, right_outputs: rightColumns.map((c, i) => ({column_id: c.id, output: output(names[i], typeText(descriptor(c.type)))})), max_output_rows: limit, equality: equality}]
        }
        if (!mapping.length)
            throw new Error(qsTr("Önce “Sütunları eşleştir”e bas."))
        if (!approved.checked)
            throw new Error(qsTr("Eşleşmeyi gözden geçir, sonra altındaki kutuyu işaretle."))
        return [columns.map(c => c.id), {secondary_version_id: other.version_id, mapping: mapping, max_output_rows: limit}]
    }
    function preview() {
        warning.text = ""
        try {
            let made = parameters()
            operations.previewTransform(kind, JSON.stringify(made[0]), JSON.stringify(made[1]), destination.currentIndex === 0 ? "chain" : "copy")
        } catch (error) {
            warning.text = error.message
        }
    }

    SettingGrid {
        UiCombo {
            id: method
            objectName: "transformMethod"
            accessibleLabel: qsTr("Ne yapılsın?")
            Layout.fillWidth: true
            model: [qsTr("Hesapla"), qsTr("Metni böl"), qsTr("Metinleri birleştir"), qsTr("Tarihten yıl, ay, gün çıkar"), qsTr("Grupla ve özetle"), qsTr("Satırları sütuna çevir (pivot)"), qsTr("Sütunları satıra çevir (unpivot)"), qsTr("İkinci veriyi altına ekle"), qsTr("İkinci veriyle birleştir (join)"), qsTr("Ülke adından ülke kodu"), qsTr("Önceki değer, fark, hareketli ortalama")]
            onActivated: root.reset()
        }
        UiCombo {
            id: destination
            objectName: "transformDestination"
            accessibleLabel: qsTr("Sonuç nereye yazılsın?")
            Layout.fillWidth: true
            model: [qsTr("Bu verinin yeni sürümü"), qsTr("Ayrı bir kopya")]
            onActivated: root.invalidate()
        }
    }
    HintText { text: root.advice[root.kind] }

    // --- Hesapla ---
    ColumnLayout {
        visible: root.kind === "computed"
        Layout.fillWidth: true
        spacing: Theme.sm
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.sm
            ChoiceCombo { id: formulaColumn; objectName: "formulaColumn"; label: qsTr("Sütun"); model: root.columns }
            UiButton {
                objectName: "formulaInsertColumn"
                text: qsTr("Formüle ekle")
                leadIcon: "plus"
                onClicked: { expression.insert(expression.cursorPosition, "[" + formulaColumn.currentText + "]"); expression.forceActiveFocus(); root.invalidate() }
            }
        }
        LabeledField {
            label: qsTr("Formül")
            hint: qsTr("Sütun adını köşeli ayraçla yaz. + − * / ve karşılaştırma kullanabilirsin; abs, round, lower, upper, length, ifelse ve coalesce işlevleri de var.")
            Layout.maximumWidth: Infinity
            UiTextArea {
                id: expression
                objectName: "formulaExpression"
                Layout.fillWidth: true
                wrapMode: TextEdit.Wrap
                placeholderText: root.columns.length ? "[" + root.columns[root.columns.length - 1].name + "] * 2" : ""
                Accessible.name: qsTr("Formül")
                onTextChanged: root.invalidate()
            }
        }
    }

    // --- Birden çok sütun ---
    ColumnPicker {
        visible: root.uses(["aggregate", "pivot", "unpivot"])
        label: root.kind === "unpivot" ? qsTr("Olduğu gibi kalacak sütun") : qsTr("Gruplanacak sütun")
        fieldName: "transformGroupColumn"
        buttonName: "transformAddGroup"
        emptyText: root.kind === "unpivot" ? qsTr("Eklemezsen yalnız adlar ve değerler kalır.") : root.kind === "pivot" ? qsTr("Eklemezsen sonuç tek satır olur.") : qsTr("Henüz grup sütunu eklenmedi.")
        columns: root.choices
        selected: root.groups
        maximum: 64
        onEdited: function(values) { root.groups = values; root.invalidate() }
    }
    ColumnPicker {
        visible: root.uses(["text_combine", "unpivot"])
        label: root.kind === "unpivot" ? qsTr("Alt alta gelecek değer sütunu") : qsTr("Birleştirilecek sütun")
        fieldName: "transformValueColumn"
        buttonName: "transformAddValue"
        columns: root.choices
        selected: root.selected
        maximum: 64
        onEdited: function(values) { root.selected = values; root.invalidate() }
    }

    // --- Tek seçimler ---
    SettingGrid {
        ChoiceCombo {
            id: header
            objectName: "pivotHeader"
            visible: root.kind === "pivot"
            label: qsTr("Değerleri başlık olacak sütun")
            model: root.columns
            onActivated: root.invalidate()
        }
        UiCombo {
            id: metricMethod
            objectName: "transformMetric"
            visible: root.kind === "aggregate"
            accessibleLabel: qsTr("Nasıl özetlensin?")
            Layout.fillWidth: true
            model: [qsTr("Satır sayısı"), qsTr("Dolu hücre sayısı"), qsTr("Toplam"), qsTr("Ortalama"), qsTr("En küçük"), qsTr("En büyük")]
            onActivated: root.invalidate()
        }
        ChoiceCombo {
            id: column
            objectName: "transformColumn"
            visible: root.usesColumn
            label: root.kind === "aggregate" ? qsTr("Özetlenecek sütun") : root.kind === "pivot" ? qsTr("Hücrelere yazılacak sütun") : root.kind === "date_parts" ? qsTr("Tarih sütunu") : root.kind === "country_iso" ? qsTr("Ülke adı sütunu") : qsTr("Kullanılacak sütun")
            model: root.columns
            onActivated: root.invalidate()
        }
        UiCombo {
            id: aggregation
            objectName: "pivotAggregation"
            visible: root.kind === "pivot"
            accessibleLabel: qsTr("Aynı hücreye birden çok satır düşerse")
            Layout.fillWidth: true
            model: [qsTr("Durdur ve bildir"), qsTr("Satır sayısını yaz"), qsTr("Topla"), qsTr("Ortalamasını al"), qsTr("En küçüğünü al"), qsTr("En büyüğünü al")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: datePart
            objectName: "transformDatePart"
            visible: root.kind === "date_parts"
            accessibleLabel: qsTr("Hangi parça?")
            Layout.fillWidth: true
            model: [qsTr("Yıl"), qsTr("Ay"), qsTr("Gün"), qsTr("Haftanın günü (1–7)"), qsTr("Yılın haftası"), qsTr("Çeyrek"), qsTr("Saat"), qsTr("Dakika")]
            onActivated: root.invalidate()
        }
        ChoiceCombo {
            id: zone
            objectName: "transformZone"
            visible: root.kind === "date_parts"
            label: qsTr("Saat dilimi")
            model: [
                {id: "preserve", name: qsTr("Verideki gibi kalsın")},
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
            objectName: "transformZoneName"
            visible: root.kind === "date_parts" && zone.currentValue === "other"
            label: qsTr("Saat diliminin adı")
            placeholderText: "Asia/Tokyo"
            maximumLength: 100
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        UiCombo {
            id: windowFunction
            objectName: "transformWindowFunction"
            visible: root.kind === "window"
            accessibleLabel: qsTr("Ne hesaplansın?")
            Layout.fillWidth: true
            model: [qsTr("Önceki değer"), qsTr("Öncekiyle fark"), qsTr("Hareketli ortalama"), qsTr("Hareketli ortanca")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: windowOrder
            objectName: "transformWindowOrder"
            visible: root.kind === "window"
            accessibleLabel: qsTr("Satırların sırası")
            Layout.fillWidth: true
            model: [qsTr("Tablodaki sıra"), qsTr("Bir sütuna göre")]
            onActivated: root.invalidate()
        }
        ChoiceCombo {
            id: windowOrderColumn
            objectName: "transformWindowOrderColumn"
            visible: root.kind === "window" && windowOrder.currentIndex === 1
            label: qsTr("Sıralama sütunu")
            model: root.columns
            onActivated: root.invalidate()
        }
        UiTextField {
            id: separator
            objectName: "transformSeparator"
            visible: root.uses(["text_split", "text_combine"])
            label: root.kind === "text_split" ? qsTr("Nereden bölünsün? (ayraç)") : qsTr("Araya ne konsun?")
            text: "-"
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        UiCombo {
            id: nullPolicy
            objectName: "transformNullPolicy"
            visible: root.kind === "text_combine"
            accessibleLabel: qsTr("Boş hücre varsa")
            Layout.fillWidth: true
            model: [qsTr("Sonuç da boş kalsın"), qsTr("Boş olanı atla")]
            onActivated: root.invalidate()
        }
        UiTextField {
            id: outputName
            objectName: "transformOutputName"
            visible: root.uses(["computed", "text_split", "text_combine", "date_parts", "window", "unpivot", "country_iso"])
            label: root.kind === "unpivot" ? qsTr("Eski sütun adlarının yazılacağı sütun") : root.kind === "text_split" ? qsTr("İlk parçanın sütun adı") : qsTr("Yeni sütunun adı")
            text: "yeni_sutun"
            maximumLength: 200
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        UiTextField {
            id: secondName
            objectName: "transformSecondName"
            visible: root.uses(["text_split", "unpivot"])
            label: root.kind === "unpivot" ? qsTr("Değerlerin yazılacağı sütun") : qsTr("İkinci parçanın sütun adı")
            text: root.kind === "unpivot" ? "deger" : "yeni_sutun_2"
            maximumLength: 200
            Layout.fillWidth: true
            onTextEdited: root.invalidate()
        }
        UiTextField {
            id: metricName
            objectName: "transformMetricName"
            visible: root.kind === "aggregate"
            label: qsTr("Sonucun sütun adı")
            placeholderText: metricMethod.currentIndex === 0 ? "satir_sayisi" : (column.currentText || "") + ["", "_dolu", "_toplam", "_ortalama", "_en_kucuk", "_en_buyuk"][metricMethod.currentIndex]
            maximumLength: 200
            Layout.fillWidth: true
        }
        UiCombo {
            id: targetType
            objectName: "transformTarget"
            visible: root.kind === "computed" || (root.kind === "aggregate" && [2, 3].indexOf(metricMethod.currentIndex) >= 0) || (root.kind === "pivot" && [2, 3].indexOf(aggregation.currentIndex) >= 0)
            accessibleLabel: qsTr("Sonucun türü")
            Layout.fillWidth: true
            model: [qsTr("Kesin ondalık"), qsTr("Tam sayı"), qsTr("Ondalık sayı"), qsTr("Metin"), qsTr("Doğru / yanlış")]
            onActivated: root.invalidate()
        }
        UiCombo {
            id: zeroPolicy
            objectName: "formulaZeroPolicy"
            visible: root.kind === "computed"
            accessibleLabel: qsTr("Sıfıra bölme olursa")
            Layout.fillWidth: true
            model: [qsTr("İşlemi durdur"), qsTr("O hücreyi boş bırak")]
            onActivated: root.invalidate()
        }
        LabeledField {
            visible: targetType.visible && targetType.currentIndex === 0
            label: qsTr("Virgülden sonra kaç basamak?")
            UiSpinBox { id: scale; objectName: "transformScale"; from: 0; to: 38; value: 6; Layout.fillWidth: true; Accessible.name: qsTr("Virgülden sonra kaç basamak?"); onValueModified: root.invalidate() }
        }
        LabeledField {
            visible: root.kind === "window"
            label: windowFunction.currentIndex < 2 ? qsTr("Kaç satır geriye bakılsın?") : qsTr("Kaç satırın ortası alınsın?")
            UiSpinBox { id: windowPeriods; objectName: "transformWindowPeriods"; from: 1; to: 10000; value: 1; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Satır sayısı"); onValueModified: root.invalidate() }
        }
    }
    UiCheckBox { id: fromEnd; objectName: "transformFromEnd"; text: qsTr("Sondan böl: “…, Florida, USA” içinden son parçayı ayırır"); visible: root.kind === "text_split"; onToggled: root.invalidate() }

    // --- Birden çok ölçüm ---
    ColumnLayout {
        visible: root.kind === "aggregate"
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton {
            objectName: "transformAddMetric"
            text: qsTr("Bir özet daha ekle")
            leadIcon: "plus"
            onClicked: { root.metrics = root.metrics.concat([root.metric()]); metricName.text = ""; root.invalidate() }
        }
        Flow {
            visible: root.metrics.length > 0
            Layout.fillWidth: true
            spacing: Theme.sm
            Repeater {
                model: root.metrics
                UiButton {
                    required property var modelData
                    required property int index
                    text: modelData.output.name + ": " + (modelData.column_id ? root.col(modelData.column_id).name + ", " : "") + root.metricNames[modelData.method]
                    trailIcon: "x"
                    Accessible.name: qsTr("%1 özetini çıkar").arg(modelData.output.name)
                    onClicked: { root.metrics = root.metrics.filter((m, i) => i !== index); root.invalidate() }
                }
            }
        }
        HintText { visible: root.metrics.length > 0; text: qsTr("Önizleme yalnız eklediğin özetleri hesaplar.") }
    }

    // --- İkinci veri ---
    ColumnLayout {
        visible: root.usesOther
        Layout.fillWidth: true
        spacing: Theme.sm
        HintText {
            visible: operations.secondaryDatasets.length < 2
            text: qsTr("Projede tek veri var. Aktar sayfasından ikinci dosyayı ekleyince burada görünür.")
        }
        SettingGrid {
            ChoiceCombo {
                id: secondary
                objectName: "transformSecondary"
                label: qsTr("İkinci veri")
                textRole: "label"
                valueRole: "version_id"
                model: operations.secondaryDatasets
                onActivated: { root.keyPairs = []; root.mapping = []; root.guessKey(); root.invalidate() }
            }
            UiCombo {
                id: joinType
                objectName: "joinType"
                visible: root.kind === "join"
                accessibleLabel: qsTr("Hangi satırlar kalsın?")
                Layout.fillWidth: true
                model: [qsTr("Yalnız eşleşenler (inner)"), qsTr("Bu verinin hepsi (left)"), qsTr("İkinci verinin hepsi (right)"), qsTr("İkisinin de hepsi (full)")]
                onActivated: root.invalidate()
            }
            ChoiceCombo {
                id: leftKey
                objectName: "joinLeftKey"
                visible: root.kind === "join"
                label: qsTr("Bu verideki ortak sütun")
                model: root.columns
                onActivated: { root.guessKey(); root.invalidate() }
            }
            ChoiceCombo {
                id: rightKey
                objectName: "joinRightKey"
                visible: root.kind === "join"
                label: qsTr("İkinci verideki ortak sütun")
                model: root.rightColumns
                onActivated: root.invalidate()
            }
            UiTextField {
                id: suffix
                objectName: "joinRightSuffix"
                visible: root.kind === "join"
                label: qsTr("Aynı adlı sütuna eklenecek son ek")
                text: "_sağ"
                Layout.fillWidth: true
                onTextEdited: root.invalidate()
            }
        }
        ColumnLayout {
            visible: root.kind === "join"
            Layout.fillWidth: true
            spacing: Theme.sm
            UiCheckBox { id: nullJoin; objectName: "joinNullEqual"; text: qsTr("Boş hücreler de birbiriyle eşleşsin"); onToggled: root.invalidate() }
            UiButton {
                objectName: "joinAddKey"
                text: qsTr("Birden çok ortak sütun kullan")
                leadIcon: "plus"
                onClicked: {
                    let pair = {left: leftKey.currentValue, right: rightKey.currentValue}
                    if (!root.keyPairs.some(k => k.left === pair.left || k.right === pair.right)) root.keyPairs = root.keyPairs.concat([pair])
                    root.invalidate()
                }
            }
            Flow {
                visible: root.keyPairs.length > 0
                Layout.fillWidth: true
                spacing: Theme.sm
                Repeater {
                    model: root.keyPairs
                    UiButton {
                        required property var modelData
                        required property int index
                        text: root.col(modelData.left).name + " = " + root.rightName(modelData.right)
                        trailIcon: "x"
                        Accessible.name: qsTr("%1 eşleşmesini çıkar").arg(text)
                        onClicked: { root.keyPairs = root.keyPairs.filter((k, i) => i !== index); root.invalidate() }
                    }
                }
            }
            HintText { visible: root.keyPairs.length > 0; text: qsTr("Satırlar bu sütunların hepsi aynıysa eşleşir.") }
        }
        ColumnLayout {
            visible: root.kind === "append"
            Layout.fillWidth: true
            spacing: Theme.sm
            UiButton { objectName: "appendPrepareMapping"; text: qsTr("Sütunları eşleştir"); onClicked: root.prepareMapping() }
            SettingGrid {
                visible: root.mapping.length > 0
                Repeater {
                    model: root.mapping
                    ChoiceCombo {
                        required property var modelData
                        required property int index
                        label: qsTr("“%1” sütununa gelecek").arg(modelData.output.name)
                        model: [{id: "", name: qsTr("Karşılığı yok, boş kalsın")}].concat(root.rightColumns)
                        currentIndex: Math.max(0, model.findIndex(c => c.id === (modelData.right_column || "")))
                        onActivated: {
                            let items = root.mapping.slice()
                            items[index] = Object.assign({}, items[index], {right_column: currentValue || null})
                            root.mapping = items
                            approved.checked = false
                            root.invalidate()
                        }
                    }
                }
            }
            UiCheckBox { id: approved; objectName: "appendApproveMapping"; visible: root.mapping.length > 0; text: qsTr("Eşleşmeyi kontrol ettim"); onToggled: root.invalidate() }
        }
    }
    LabeledField {
        visible: root.makesTable
        label: qsTr("En çok kaç satır üretilsin?")
        hint: qsTr("Sonuç bunu aşarsa işlem durur.")
        UiSpinBox { id: maxRows; objectName: "transformMaxRows"; from: 1; to: 10000000; value: 1000000; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("En çok kaç satır üretilsin?"); onValueModified: root.invalidate() }
    }
    StateNotice {
        objectName: "transformWarning"
        visible: warning.text.length > 0
        Layout.fillWidth: true
        kind: "error"
        detail: warning.text
    }
    QtObject { id: warning; property string text: "" }
}

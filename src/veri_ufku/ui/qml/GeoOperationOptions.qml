import QtQuick
import QtQuick.Layouts

// Harita işlemleri: işlemi seç, yalnız o işlemin sorduğu kutular görünür. Sonuç önce önizlenir.
ColumnLayout {
    id: panel
    signal helpRequested(var origin, string context)
    property string helpContext: "geo-crs"
    readonly property string action: kind.currentValue || "geo_coordinates"
    readonly property bool fromColumns: action === "geo_coordinates"
    readonly property bool inMetres: ["geo_buffer", "geo_area", "geo_distance", "geo_block"].includes(action)
        || (action === "geo_moran" && neighbors.currentValue === "distance")
    readonly property bool asksSystem: fromColumns || action === "geo_assign" || !operations.mapSystem
    readonly property var columns: operations.transformColumns
    readonly property bool makesColumn: ["geo_coordinates", "geo_area", "geo_distance", "geo_join", "geo_block"].includes(action)
    readonly property var names: ({geo_coordinates: "konum", geo_area: "alan_m2", geo_distance: "uzaklik_m", geo_join: "eslesen_satirlar", geo_block: "bolge"})
    readonly property var hints: ({
        geo_coordinates: qsTr("Boylam ve enlem sütunlarından haritada çizilebilen bir konum sütunu oluşturur."),
        geo_assign: qsTr("Dosyada yazmayan koordinat sistemini belirtir. Sayılar değişmez."),
        geo_reproject: qsTr("Koordinatları başka bir sisteme çevirir. Metreyle ölçüm yapmadan önce verinin bulunduğu UTM dilimine çevir."),
        geo_repair: qsTr("Kenarları kesişen ya da kapanmayan şekilleri düzeltir."),
        geo_buffer: qsTr("Her şeklin çevresine verdiğin uzaklıkta bir alan çizer."),
        geo_area: qsTr("Her alanın kaç metrekare olduğunu yeni bir sütuna yazar."),
        geo_distance: qsTr("Her satırın verdiğin noktaya kuş uçuşu uzaklığını yeni bir sütuna yazar."),
        geo_clip: qsTr("Verdiğin sınırın dışında kalanları çıkarır; sınırdaki şekilleri keser."),
        geo_join: qsTr("Her satır için ikinci tablodaki şekillerden konumu uyanları bulur ve yeni bir sütuna yazar."),
        geo_block: qsTr("Satırları karelere böler. Modeli sınarken yakın yerler hem eğitimde hem sınavda yer almasın diye kullanılır."),
        geo_moran: qsTr("Yakın yerlerin değerleri birbirine benziyor mu, onu ölçer.")
    })
    spacing: Theme.md
    Layout.fillWidth: true

    function edited() { operations.discardPreview() }
    // Sütun adından tahmin; tutmazsa seçim olduğu gibi kalır.
    function guess(box, pattern) {
        for (let c of columns) if (pattern.test(c.name)) return box.select(c.id)
        return false
    }
    function guessColumns() {
        if (fromColumns) {
            guess(geometry, /^(boylam|longitude|long?|lng|x)$/i)
            guess(auxiliary, /^(enlem|latitude|lat|y)$/i)
        } else {
            guess(geometry, /geom|wkb|wkt|konum|şekil|sekil/i)
        }
    }
    onActionChanged: Qt.callLater(guessColumns)
    onColumnsChanged: Qt.callLater(guessColumns)
    function real(field, name) {
        let value = Number(field.text.trim().replace(",", "."))
        if (!field.text.trim() || !isFinite(value)) throw new Error(qsTr("“%1” kutusuna bir sayı yaz.").arg(name))
        return value
    }
    function border() {
        if (borderKind.currentValue === "text") return borderText.text.trim()
        let w = real(west, west.label), s = real(south, south.label), e = real(east, east.label), n = real(north, north.label)
        if (e <= w || n <= s) throw new Error(qsTr("Doğu batıdan, kuzey güneyden büyük olmalı."))
        return "POLYGON ((" + [[w, s], [e, s], [e, n], [w, n], [w, s]].map(function(p) { return p.join(" ") }).join(",") + "))"
    }
    function values() {
        let p = {crs: asksSystem ? source.value : operations.mapSystem}
        if (action === "geo_reproject") p.target_crs = target.value
        if (makesColumn) {
            p.output_id = operations.newColumnId()
            p.output_name = output.text.trim() || names[action]
        }
        if (action === "geo_buffer") p.distance = distance.value
        if (action === "geo_distance") p.reference_wkt = "POINT (" + real(pointX, pointX.label) + " " + real(pointY, pointY.label) + ")"
        if (action === "geo_clip") p.mask_wkt = border()
        if (action === "geo_join") {
            p.predicate = predicate.currentValue
            p.secondary_version_id = secondary.currentValue
            p.secondary_geometry = otherGeometry.currentValue
        }
        if (action === "geo_block") { p.block_size = blockSize.value; p.folds = folds.value; p.seed = seed.value }
        if (action === "geo_moran") {
            p.neighbors = neighbors.currentValue
            p.threshold = threshold.value
            p.standardization = weights.currentValue
            p.permutations = permutations.value
            p.seed = seed.value
        }
        return p
    }
    function preview() {
        warning.text = ""
        try {
            let ids = [geometry.currentValue]
            if (fromColumns || action === "geo_moran") ids.push(auxiliary.currentValue)
            operations.previewCleaning(action, JSON.stringify(ids), JSON.stringify(values()), "chain")
        } catch (error) {
            warning.text = error.message
        }
    }

    ChoiceCombo {
        id: kind
        objectName: "geoOperationKind"
        label: qsTr("Harita işlemi")
        model: [
            {id: "geo_coordinates", name: qsTr("Enlem ve boylamdan konum oluştur")},
            {id: "geo_assign", name: qsTr("Koordinat sistemini belirt")},
            {id: "geo_reproject", name: qsTr("Başka koordinat sistemine çevir")},
            {id: "geo_repair", name: qsTr("Bozuk şekilleri onar")},
            {id: "geo_buffer", name: qsTr("Çevresine alan çiz")},
            {id: "geo_area", name: qsTr("Alanını hesapla")},
            {id: "geo_distance", name: qsTr("Bir noktaya uzaklığını hesapla")},
            {id: "geo_clip", name: qsTr("Bir sınırın içinde kalanı al")},
            {id: "geo_join", name: qsTr("İki tabloyu konuma göre eşleştir")},
            {id: "geo_block", name: qsTr("Model sınaması için bölgelere ayır")},
            {id: "geo_moran", name: qsTr("Yakın yerler benziyor mu? (Moran I)")}
        ]
        onActivated: { output.text = ""; warning.text = ""; panel.edited() }
    }
    HintText { text: panel.hints[panel.action] }

    SettingGrid {
        ChoiceCombo {
            id: geometry
            objectName: "geoOperationGeometry"
            label: panel.fromColumns ? qsTr("Boylam sütunu") : qsTr("Konum ya da şekil sütunu")
            model: operations.transformColumns
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: auxiliary
            objectName: "geoOperationAuxiliary"
            visible: panel.fromColumns || panel.action === "geo_moran"
            label: panel.fromColumns ? qsTr("Enlem sütunu") : qsTr("Ölçülen değer")
            model: operations.transformColumns
            onActivated: panel.edited()
        }
        CrsField {
            id: source
            choiceName: "geoOperationSystem"
            codeName: "geoOperationCode"
            visible: panel.asksSystem
            label: panel.fromColumns ? qsTr("Sütunların koordinat sistemi") : qsTr("Verinin koordinat sistemi")
            onEdited: panel.edited()
        }
        CrsField {
            id: target
            choiceName: "geoOperationTarget"
            codeName: "geoOperationTargetCode"
            visible: panel.action === "geo_reproject"
            startCode: "EPSG:32635"
            label: qsTr("Çevrileceği sistem")
            onEdited: panel.edited()
        }
        LabeledField {
            visible: panel.action === "geo_buffer"
            label: qsTr("Uzaklık (metre)")
            UiSpinBox { id: distance; objectName: "geoDistance"; from: 1; to: 1000000; value: 100; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Uzaklık (metre)"); onValueModified: panel.edited() }
        }
        UiTextField { id: pointX; objectName: "geoPointX"; visible: panel.action === "geo_distance"; label: qsTr("Noktanın yatay koordinatı (X)"); Layout.fillWidth: true; onTextEdited: panel.edited() }
        UiTextField { id: pointY; objectName: "geoPointY"; visible: panel.action === "geo_distance"; label: qsTr("Noktanın dikey koordinatı (Y)"); Layout.fillWidth: true; onTextEdited: panel.edited() }
        ChoiceCombo {
            id: borderKind
            objectName: "geoBorderKind"
            visible: panel.action === "geo_clip"
            label: qsTr("Sınır")
            model: [{id: "box", name: qsTr("Dikdörtgen")}, {id: "text", name: qsTr("Şekli metin olarak yaz (WKT)")}]
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: secondary
            objectName: "geoJoinDataset"
            visible: panel.action === "geo_join"
            label: qsTr("İkinci tablo")
            textRole: "label"
            valueRole: "version_id"
            model: operations.secondaryDatasets
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: otherGeometry
            objectName: "geoJoinGeometry"
            visible: panel.action === "geo_join"
            label: qsTr("İkinci tablonun şekil sütunu")
            model: secondary.currentIndex >= 0 && secondary.model[secondary.currentIndex] ? secondary.model[secondary.currentIndex].columns : []
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: predicate
            objectName: "geoJoinPredicate"
            visible: panel.action === "geo_join"
            label: qsTr("Eşleşme kuralı")
            model: [
                {id: "intersects", name: qsTr("İki şekil birbirine değiyorsa")},
                {id: "within", name: qsTr("İkinci şeklin içindeyse")},
                {id: "contains", name: qsTr("İkinci şekli içine alıyorsa")}
            ]
            onActivated: panel.edited()
        }
        LabeledField {
            visible: panel.action === "geo_block"
            label: qsTr("Bölgenin kenarı (metre)")
            UiSpinBox { id: blockSize; objectName: "geoBlockSize"; from: 1; to: 1000000; value: 1000; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Bölgenin kenarı (metre)"); onValueModified: panel.edited() }
        }
        LabeledField {
            visible: panel.action === "geo_block"
            label: qsTr("Kaç parçada sınanacak")
            UiSpinBox { id: folds; objectName: "geoFolds"; from: 2; to: 10; value: 3; Layout.fillWidth: true; Accessible.name: qsTr("Kaç parçada sınanacak"); onValueModified: panel.edited() }
        }
        ChoiceCombo {
            id: neighbors
            objectName: "geoNeighbors"
            visible: panel.action === "geo_moran"
            label: qsTr("Kimler komşu sayılsın")
            model: [
                {id: "distance", name: qsTr("Belirli bir uzaklık içindekiler")},
                {id: "rook", name: qsTr("Ortak kenarı olan alanlar")},
                {id: "queen", name: qsTr("Ortak kenarı ya da köşesi olan alanlar")}
            ]
            onActivated: panel.edited()
        }
        LabeledField {
            visible: panel.action === "geo_moran" && neighbors.currentValue === "distance"
            label: qsTr("Komşuluk uzaklığı (metre)")
            UiSpinBox { id: threshold; objectName: "geoThreshold"; from: 1; to: 1000000; value: 1000; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Komşuluk uzaklığı (metre)"); onValueModified: panel.edited() }
        }
        ChoiceCombo {
            id: weights
            objectName: "geoWeights"
            visible: panel.action === "geo_moran"
            label: qsTr("Komşuların ağırlığı")
            model: [{id: "row", name: qsTr("Komşu sayısına bölünür")}, {id: "binary", name: qsTr("Her komşu eşit")}]
            onActivated: panel.edited()
        }
        LabeledField {
            visible: panel.action === "geo_moran"
            label: qsTr("Karıştırma sayısı")
            hint: qsTr("p değeri için; 0 ise hesaplanmaz.")
            UiSpinBox { id: permutations; objectName: "geoPermutations"; from: 0; to: 999; value: 99; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Karıştırma sayısı"); onValueModified: panel.edited() }
        }
        LabeledField {
            visible: panel.action === "geo_block" || panel.action === "geo_moran"
            label: qsTr("Rastgelelik sayısı")
            hint: qsTr("Aynı sayı aynı sonucu verir.")
            UiSpinBox { id: seed; objectName: "geoSeed"; from: 0; to: 1000000; value: 42; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Rastgelelik sayısı"); onValueModified: panel.edited() }
        }
        UiTextField {
            id: output
            objectName: "geoOutputName"
            visible: panel.makesColumn
            label: qsTr("Yeni sütunun adı")
            placeholderText: panel.names[panel.action] || ""
            maximumLength: 200
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
    }
    SettingGrid {
        visible: panel.action === "geo_clip" && borderKind.currentValue === "box"
        UiTextField { id: west; objectName: "geoWest"; label: qsTr("Batı (en küçük X)"); Layout.fillWidth: true; onTextEdited: panel.edited() }
        UiTextField { id: east; objectName: "geoEast"; label: qsTr("Doğu (en büyük X)"); Layout.fillWidth: true; onTextEdited: panel.edited() }
        UiTextField { id: south; objectName: "geoSouth"; label: qsTr("Güney (en küçük Y)"); Layout.fillWidth: true; onTextEdited: panel.edited() }
        UiTextField { id: north; objectName: "geoNorth"; label: qsTr("Kuzey (en büyük Y)"); Layout.fillWidth: true; onTextEdited: panel.edited() }
    }
    UiTextArea {
        id: borderText
        objectName: "geoBorderText"
        visible: panel.action === "geo_clip" && borderKind.currentValue === "text"
        Layout.fillWidth: true
        implicitHeight: 90
        placeholderText: "POLYGON ((29.0 41.0, 29.1 41.0, 29.1 41.1, 29.0 41.1, 29.0 41.0))"
        Accessible.name: qsTr("Sınırın metin hâli (WKT)")
        onTextChanged: panel.edited()
    }
    HintText {
        visible: !panel.asksSystem
        text: qsTr("Verinin koordinat sistemi: %1.").arg(operations.mapSystemName)
    }
    HintText {
        visible: panel.inMetres
        text: qsTr("Bu işlem metreyle ölçer. Verin enlem ve boylamsa önce “Başka koordinat sistemine çevir” ile bulunduğu UTM dilimine çevir.")
    }
    StateNotice {
        id: notice
        objectName: "geoOperationWarning"
        visible: warning.text.length > 0
        Layout.fillWidth: true
        kind: "error"
        detail: warning.text
    }
    QtObject { id: warning; property string text: "" }
    ResultSummary {
        objectName: "geoOperationSummary"
        visible: !!operations.mapReport.headline
        report: operations.mapReport
        record: operations.previewResult.diagnostics || null
    }
}

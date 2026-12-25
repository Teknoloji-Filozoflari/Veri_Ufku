import QtQuick
import QtQuick.Layouts

// Harita dosyası aktarma ayarları. Kaynak dosya değişmez.
ColumnLayout {
    id: panel
    signal helpRequested(var origin, string context)
    property string helpContext: "geo-crs"
    readonly property bool raster: imports.formatId === "geotiff" || imports.formatId === "tile"
    readonly property var picture: imports.choices.geospatial || ({})
    readonly property var region: (imports.settings.geo_window || []).length ? imports.settings.geo_window : (picture.window || [])
    spacing: Theme.md
    Layout.fillWidth: true

    function setRegion() {
        let values = [left.value, top.value, across.value, down.value]
        imports.setOption("geo_window", JSON.stringify(values))
    }

    SectionLabel { text: qsTr("Harita dosyası") }
    HintText {
        text: panel.raster
            ? qsTr("Görüntünün seçtiğin bölgesi tabloya aktarılır; en çok 65.536 hücre. Her satır bir hücredir.")
            : qsTr("Her şekil bir satır olur; en çok 10.000 satır. Şekiller “geometry” adlı sütuna yazılır.")
    }
    ResultSummary {
        objectName: "geoSourceMetadata"
        visible: !!imports.mapReport.headline
        report: imports.mapReport
        record: imports.choices.geospatial || null
    }
    SettingGrid {
        ChoiceCombo {
            objectName: "geoLayer"
            visible: imports.formatId === "geopackage"
            label: qsTr("Dosyadaki katman")
            model: (imports.choices.sheets || []).map(function(name) { return {id: name, name: name} })
            currentIndex: Math.max(0, (imports.choices.sheets || []).indexOf(imports.settings.sheet || ""))
            onActivated: imports.setOption("sheet", currentValue)
        }
        CrsField {
            choiceName: "geoImportSystem"
            codeName: "geoImportCrs"
            visible: !!imports.choices.geospatial && (!panel.picture.crs || !!imports.settings.geo_crs)
            label: qsTr("Dosyada yazmayan koordinat sistemi")
            emptyName: qsTr("Bilmiyorum")
            startCode: imports.settings.geo_crs || ""
            onEdited: imports.setOption("geo_crs", value)
        }
        UiTextField {
            objectName: "geoGeometryColumn"
            visible: imports.formatId === "geoparquet"
            label: qsTr("Şekillerin olduğu sütun")
            placeholderText: qsTr("Boşsa dosyanın kendi seçimi")
            text: imports.settings.geo_geometry || ""
            Layout.fillWidth: true
            onEditingFinished: imports.setOption("geo_geometry", text)
        }
        LabeledField {
            visible: panel.raster
            label: qsTr("Görüntü katmanı")
            UiSpinBox { objectName: "geoRasterBand"; from: 1; to: panel.picture.bands || 1024; value: imports.settings.geo_band || 1; Layout.fillWidth: true; Accessible.name: qsTr("Görüntü katmanı"); onValueModified: imports.setOption("geo_band", value) }
        }
    }
    SettingGrid {
        visible: panel.raster && panel.region.length === 4
        LabeledField {
            label: qsTr("Soldan başlangıç (hücre)")
            UiSpinBox { id: left; objectName: "geoRegionLeft"; from: 0; to: panel.picture.width || 1000000; value: panel.region[0] || 0; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Soldan başlangıç"); onValueModified: panel.setRegion() }
        }
        LabeledField {
            label: qsTr("Üstten başlangıç (hücre)")
            UiSpinBox { id: top; objectName: "geoRegionTop"; from: 0; to: panel.picture.height || 1000000; value: panel.region[1] || 0; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Üstten başlangıç"); onValueModified: panel.setRegion() }
        }
        LabeledField {
            label: qsTr("Genişlik (hücre)")
            UiSpinBox { id: across; objectName: "geoRegionWidth"; from: 1; to: 65536; value: panel.region[2] || 1; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Genişlik"); onValueModified: panel.setRegion() }
        }
        LabeledField {
            label: qsTr("Yükseklik (hücre)")
            UiSpinBox { id: down; objectName: "geoRegionHeight"; from: 1; to: 65536; value: panel.region[3] || 1; editable: true; Layout.fillWidth: true; Accessible.name: qsTr("Yükseklik"); onValueModified: panel.setRegion() }
        }
    }
}

import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Zaman serisi kartının sinyal ayarları. Sütunlar ve çalıştırma düğmesi sahibi karttadır.
ColumnLayout {
    id: panel
    objectName: "signalPanel"
    property bool wide: true
    property var columns: []
    property var numbers: []
    property var recordings: []
    property bool grouped: false
    property string mainName: ""
    property var channels: []
    property var blocks: []
    property var validation: []
    property var savedUnits: ({})
    signal edited()
    signal helpRequested(var origin, string context)
    spacing: Theme.sm
    Layout.fillWidth: true

    readonly property string operation: method.currentValue || "spectrogram"
    readonly property bool classifies: operation === "classification"
    readonly property bool band: ["bandpass", "bandstop"].includes(filter.currentValue)
    readonly property string missing: {
        if (!(Format.toNumber(rate.text) > 0))
            return qsTr("Saniyede kaç ölçüm alındığını yaz.")
        if (operation === "resample" && !(Format.toNumber(targetRate.text) > 0))
            return qsTr("Yeni ölçüm sıklığını yaz.")
        if (["filter", "zero-phase"].includes(operation) && filter.currentValue === "none")
            return qsTr("Hangi frekansların kalacağını seç.")
        if (overlap.value > length.value - 8)
            return qsTr("Pencereler en az 8 ölçüm kaymalı; ortak ölçüm sayısını azalt.")
        if (!classifies)
            return ""
        if (!grouped)
            return qsTr("Kayıtları ayıran sütunu seç.")
        if (!label.currentValue)
            return qsTr("Kaydın sınıfını tutan sütunu seç.")
        if (!blocks.length)
            return qsTr("Kişi, cihaz ya da oturum sütunu ekle; aynı kişi iki tarafa düşmesin.")
        if (!validation.length || validation.length === recordings.length)
            return qsTr("Kayıtların bir kısmını doğrulama için işaretle.")
        return ""
    }

    function select(id) {
        method.select(id)
        applied()
    }
    // Seçilen işin ihtiyacı olan ayarı hazırlar.
    function applied() {
        if (operation === "resample" && !(Format.toNumber(targetRate.text) > 0))
            targetRate.text = Format.plain(Math.round(Format.toNumber(rate.text) / 2))
        if (operation === "detrend" && detrend.currentValue === "none")
            detrend.select("linear")
        if (["filter", "zero-phase"].includes(operation) && filter.currentValue === "none")
            filter.select("lowpass")
    }

    function config(primary) {
        const list = [primary].concat(channels.filter(function(c) { return c !== primary })), units = {}
        list.forEach(function(c) { units[c] = unit.text.trim() ? unit.text.trim() : savedUnits[c] || "birimsiz" })
        const filtered = ["filter", "zero-phase"].includes(operation) ? filter.currentValue : "none"
        return {
            family: "signal", operation: operation, task: classifies ? "classification" : "analysis",
            sample_rate: Format.toNumber(rate.text), time_unit: timeUnit.currentValue,
            channels: list, channel_units: units,
            bandlimit_hz: Format.toNumber(limit.text) || 0,
            acquisition_note: note.text.trim() || qsTr("Ölçüm cihazının süzgeci bilinmiyor"),
            target_rate: operation === "resample" ? Format.toNumber(targetRate.text) : 0,
            allow_band_loss: loss.checked, mode: live.checked ? "online" : "offline",
            detrend: detrend.currentValue, window: windowShape.currentValue,
            segment_length: length.value, overlap: overlap.value, scaling: scaling.currentValue,
            filter_type: filtered,
            cutoff: band ? [Format.toNumber(low.text), Format.toNumber(high.text)] : [Format.toNumber(low.text)],
            order: order.value, zero_phase: operation === "zero-phase",
            prominence: Format.toNumber(prominence.text) || 0, peak_distance: distance.value,
            event: event.currentValue || "", block_columns: classifies ? blocks : [],
            train_recordings: classifies ? recordings.map(function(r) { return r.id })
                .filter(function(id) { return !validation.includes(id) }) : [],
            validation_recordings: classifies ? validation : [],
            label: classifies ? label.currentValue || "" : "", seed: seed.value
        }
    }

    function restore(s) {
        method.select(s.zero_phase ? "zero-phase" : s.operation)
        rate.text = Format.plain(s.sample_rate)
        timeUnit.select(s.time_unit)
        channels = s.channels.slice(1)
        savedUnits = s.channel_units
        const used = Object.keys(s.channel_units).map(function(k) { return s.channel_units[k] })
        unit.text = used.every(function(u) { return u === used[0] }) && used[0] !== "birimsiz" ? used[0] : ""
        limit.text = s.bandlimit_hz ? Format.plain(s.bandlimit_hz) : ""
        note.text = s.acquisition_note
        targetRate.text = s.target_rate ? Format.plain(s.target_rate) : ""
        loss.checked = s.allow_band_loss
        live.checked = s.mode === "online"
        detrend.select(s.detrend)
        windowShape.select(s.window)
        length.value = s.segment_length
        overlap.value = s.overlap
        scaling.select(s.scaling)
        filter.select(s.filter_type)
        low.text = Format.plain(s.cutoff[0])
        high.text = s.cutoff.length > 1 ? Format.plain(s.cutoff[1]) : ""
        order.value = s.order
        prominence.text = Format.plain(s.prominence)
        distance.value = s.peak_distance
        event.select(s.event)
        label.select(s.label)
        blocks = s.block_columns
        validation = s.validation_recordings
        seed.value = s.seed
    }

    UiButton {
        visible: false
        objectName: "signalHelp"
        text: qsTr("Yardım")
        onClicked: panel.helpRequested(this, "signal.sampling")
    }
    SettingGrid {
        wide: panel.wide
        ChoiceCombo {
            id: method
            objectName: "signalMethod"
            label: qsTr("Sinyale ne yapılsın?")
            model: timeSeries.signalChoices
            onActivated: { panel.applied(); panel.edited() }
        }
        UiTextField {
            id: rate
            objectName: "signalRate"
            label: qsTr("Saniyede kaç ölçüm var? (Hz)")
            text: "128"
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        ChoiceCombo {
            id: timeUnit
            objectName: "signalTimeUnit"
            label: qsTr("Zaman sütununun birimi")
            model: [{id: "s", name: qsTr("Saniye")}, {id: "ms", name: qsTr("Milisaniye")},
                    {id: "us", name: qsTr("Mikrosaniye")}, {id: "ns", name: qsTr("Nanosaniye")}]
            onActivated: panel.edited()
        }
        UiTextField {
            id: unit
            objectName: "signalUnit"
            label: qsTr("Ölçümün birimi (isteğe bağlı)")
            maximumLength: 40
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        UiTextField {
            id: targetRate
            visible: panel.operation === "resample"
            objectName: "signalTargetRate"
            label: qsTr("Yeni ölçüm sıklığı (Hz)")
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        ChoiceCombo {
            id: filter
            visible: ["filter", "zero-phase"].includes(panel.operation)
            objectName: "signalFilter"
            label: qsTr("Hangi frekanslar kalsın?")
            model: [
                {id: "none", name: qsTr("Hepsi kalsın")},
                {id: "lowpass", name: qsTr("Yavaş değişimler (alçak geçiren)")},
                {id: "highpass", name: qsTr("Hızlı değişimler (yüksek geçiren)")},
                {id: "bandpass", name: qsTr("Bir aralık kalsın (bant geçiren)")},
                {id: "bandstop", name: qsTr("Bir aralık silinsin (bant durduran)")}
            ]
            onActivated: panel.edited()
        }
        UiTextField {
            id: low
            visible: filter.visible && filter.currentValue !== "none"
            objectName: "signalCutoff"
            label: panel.band ? qsTr("Aralığın alt sınırı (Hz)") : qsTr("Sınır frekansı (Hz)")
            text: "20"
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        UiTextField {
            id: high
            visible: low.visible && panel.band
            objectName: "signalCutoffHigh"
            label: qsTr("Aralığın üst sınırı (Hz)")
            text: "40"
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        ChoiceCombo {
            id: label
            visible: panel.classifies
            objectName: "signalLabel"
            label: qsTr("Kaydın sınıfını tutan sütun")
            model: panel.columns
            onActivated: panel.edited()
        }
    }
    UiCheckBox {
        id: loss
        objectName: "signalBandLoss"
        visible: panel.operation === "resample"
        text: qsTr("Yüksek frekansların kaybolmasını kabul ediyorum")
        onToggled: panel.edited()
    }
    HintText {
        visible: panel.operation === "zero-phase"
        text: qsTr("Bu süzgeç gelecekteki ölçümleri de kullanır; canlı izlemede kullanılamaz.")
    }
    ColumnPicker {
        fieldName: "signalChannels"
        buttonName: "signalChannelAdd"
        label: qsTr("Birlikte incelenecek başka kanal")
        buttonText: qsTr("Kanalı ekle")
        emptyText: Format.fill(qsTr("Yalnız %1 incelenecek."), [panel.mainName || qsTr("ana kanal")])
        columns: panel.numbers
        selected: panel.channels
        maximum: 7
        onEdited: function(values) { panel.channels = values; panel.edited() }
    }
    ColumnLayout {
        visible: panel.classifies
        Layout.fillWidth: true
        spacing: Theme.sm
        ColumnPicker {
            fieldName: "signalBlocks"
            buttonName: "signalBlockAdd"
            label: qsTr("Kişi, cihaz ya da oturum sütunu")
            hintText: qsTr("Aynı kişi ya da cihaz hem öğrenmede hem doğrulamada yer almaz.")
            columns: panel.columns
            selected: panel.blocks
            maximum: 4
            onEdited: function(values) { panel.blocks = values; panel.edited() }
        }
        UiLabel { text: qsTr("Doğrulamada hangi kayıtlar sınansın?"); font.weight: Font.DemiBold }
        Flow {
            Layout.fillWidth: true
            spacing: Theme.md
            Repeater {
                model: panel.classifies ? panel.recordings : []
                UiCheckBox {
                    required property var modelData
                    objectName: "signalValidation_" + modelData.name
                    text: modelData.name
                    checked: panel.validation.includes(modelData.id)
                    onToggled: {
                        const rest = panel.validation.filter(function(x) { return x !== modelData.id })
                        panel.validation = checked ? rest.concat([modelData.id]) : rest
                        panel.edited()
                    }
                }
            }
        }
        HintText { text: qsTr("İşaretlemediğin kayıtlar öğrenmede kullanılır.") }
    }

    UiCheckBox {
        id: details
        objectName: "signalDetails"
        text: qsTr("Ayrıntılı ayarları göster")
    }
    SettingGrid {
        visible: details.checked
        wide: panel.wide
        ChoiceCombo {
            id: detrend
            objectName: "signalDetrend"
            label: qsTr("Uzun dönem kayma")
            model: [{id: "none", name: qsTr("Olduğu gibi bırak")}, {id: "constant", name: qsTr("Ortalamayı çıkar")},
                    {id: "linear", name: qsTr("Düz eğilimi çıkar")}]
            onActivated: panel.edited()
        }
        ChoiceCombo {
            id: windowShape
            objectName: "signalWindow"
            label: qsTr("Pencere biçimi")
            model: [{id: "hann", name: "Hann"}, {id: "boxcar", name: qsTr("Düz (dikdörtgen)")},
                    {id: "hamming", name: "Hamming"}, {id: "blackman", name: "Blackman"}]
            onActivated: panel.edited()
        }
        NumberBox {
            id: length
            name: "signalLength"
            label: qsTr("Pencere kaç ölçüm?")
            from: 32; to: 2048; value: 128; stepSize: 32
            onValueChanged: panel.edited()
        }
        NumberBox {
            id: overlap
            name: "signalOverlap"
            label: qsTr("Komşu pencerelerin ortak ölçümü")
            from: 0; to: 2040; value: 64; stepSize: 8
            onValueChanged: panel.edited()
        }
        ChoiceCombo {
            id: scaling
            objectName: "signalScaling"
            label: qsTr("Güç nasıl yazılsın?")
            model: [{id: "density", name: qsTr("Hz başına güç")}, {id: "spectrum", name: qsTr("Toplam güç")}]
            onActivated: panel.edited()
        }
        NumberBox {
            id: order
            visible: filter.visible
            name: "signalOrder"
            label: qsTr("Süzgecin keskinliği")
            from: 1; to: 8; value: 4
            onValueChanged: panel.edited()
        }
        UiTextField {
            id: prominence
            objectName: "signalProminence"
            label: qsTr("Tepe sayılmak için en az yükseklik")
            text: "0,1"
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        NumberBox {
            id: distance
            name: "signalPeakDistance"
            label: qsTr("İki tepe arasında en az ölçüm")
            from: 1; to: 8192; value: 1
            onValueChanged: panel.edited()
        }
        ChoiceCombo {
            id: event
            objectName: "signalEvent"
            label: qsTr("Olay sütunu (isteğe bağlı)")
            model: panel.columns
            onActivated: panel.edited()
        }
        UiTextField {
            id: limit
            objectName: "signalBand"
            label: qsTr("Cihazın ölçtüğü en yüksek frekans (Hz)")
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        UiTextField {
            id: note
            objectName: "signalAcquisition"
            label: qsTr("Cihaz ve ölçüm notu")
            maximumLength: 500
            Layout.fillWidth: true
            onTextEdited: panel.edited()
        }
        NumberBox {
            id: seed
            visible: panel.classifies
            name: "signalSeed"
            label: qsTr("Rastgelelik numarası")
            from: 0; to: 2147483647; value: 54
            onValueChanged: panel.edited()
        }
    }
    UiCheckBox {
        id: live
        objectName: "signalMode"
        visible: details.checked
        text: qsTr("Canlı izlemede de kullanılabilsin (gelecekteki ölçüm kullanılmaz)")
        onToggled: panel.edited()
    }
}

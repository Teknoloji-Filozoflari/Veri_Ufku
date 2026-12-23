import QtQuick
import QtQuick.Layouts

// Metnin sözcüklere nasıl ayrılacağı. Metin kartı ve Hazırla adımındaki metin sütunu birlikte kullanır.
ColumnLayout {
    id: options
    signal edited()
    // Hazır model sözcükleri tek tek kullanır; ikili ve sözlük boyu seçimi orada bir şey değiştirmez.
    property bool counting: true
    readonly property bool wide: options.width > 560 * Theme.scale
    spacing: Theme.sm
    Layout.maximumWidth: Number.POSITIVE_INFINITY

    function spec(column) {
        return {
            column: column, language: language.currentValue, normalization: signs.currentValue,
            lowercase: lowercase.checked, numbers: numbers.checked,
            stopwords: stops.currentValue, custom_stopwords: custom.text,
            ngram_min: phrases.currentValue[0], ngram_max: phrases.currentValue[1],
            max_features: vocab.value, preview: false, similarity: false
        }
    }
    function restore(s) {
        language.select(s.language)
        signs.select(s.normalization)
        lowercase.checked = s.lowercase
        numbers.checked = s.numbers
        stops.select(s.stopwords)
        custom.text = s.custom_stopwords
        for (let i = 0; i < phrases.model.length; i++)
            if (phrases.model[i].id[0] === s.ngram_min && phrases.model[i].id[1] === s.ngram_max)
                phrases.currentIndex = i
        vocab.value = s.max_features
    }

    SettingGrid {
        wide: options.wide
        ChoiceCombo {
            id: language
            objectName: "textLanguage"
            label: qsTr("Metnin dili")
            model: [
                {id: "tr", name: qsTr("Türkçe")},
                {id: "en", name: qsTr("İngilizce")},
                {id: "other", name: qsTr("Başka ya da karışık")}
            ]
            onActivated: options.edited()
        }
        ChoiceCombo {
            id: stops
            objectName: "textStopwords"
            label: qsTr("Sık bağlaçlar (ve, ile, bir)")
            model: [
                {id: "none", name: qsTr("Say")},
                {id: "tr", name: qsTr("Türkçe olanları atla")},
                {id: "en", name: qsTr("İngilizce olanları atla")}
            ]
            onActivated: options.edited()
        }
        ChoiceCombo {
            id: phrases
            objectName: "textPhrases"
            visible: options.counting
            label: qsTr("Neler sayılsın?")
            model: [
                {id: [1, 1], name: qsTr("Tek sözcükler")},
                {id: [1, 2], name: qsTr("Sözcükler ve ikililer")},
                {id: [1, 3], name: qsTr("Sözcükler, ikililer, üçlüler")},
                {id: [2, 2], name: qsTr("Yalnız ikililer")},
                {id: [2, 3], name: qsTr("İkililer ve üçlüler")},
                {id: [3, 3], name: qsTr("Yalnız üçlüler")}
            ]
            onActivated: options.edited()
        }
    }
    UiCheckBox {
        id: details
        objectName: "textDetails"
        text: qsTr("Ayrıntılı ayarları göster")
    }
    ColumnLayout {
        visible: details.checked
        Layout.fillWidth: true
        spacing: Theme.sm
        UiCheckBox {
            id: lowercase
            objectName: "textLowercase"
            text: qsTr("Büyük ve küçük harfi aynı say")
            checked: true
            onClicked: options.edited()
        }
        UiCheckBox {
            id: numbers
            objectName: "textNumbers"
            text: qsTr("Sayıları da sözcük say")
            checked: true
            onClicked: options.edited()
        }
        SettingGrid {
            wide: options.wide
            UiTextField {
                id: custom
                objectName: "textCustomStopwords"
                label: qsTr("Atlanacak başka sözcükler")
                placeholderText: qsTr("Boşlukla ayır: ürün mağaza")
                maximumLength: 4000
                Layout.fillWidth: true
                onTextEdited: options.edited()
            }
            NumberBox {
                id: vocab
                name: "textVocab"
                visible: options.counting
                label: qsTr("En çok kaç sözcük tutulsun?")
                from: 1; to: 10000; value: 2000; stepSize: 100
                onValueChanged: options.edited()
            }
            ChoiceCombo {
                id: signs
                objectName: "textUnicode"
                label: qsTr("Benzer işaretler")
                model: [
                    {id: "NFC", name: qsTr("Yalnız aynı harfleri birleştir")},
                    {id: "NFKC", name: qsTr("Farklı yazılmış biçimleri de birleştir")}
                ]
                onActivated: options.edited()
            }
        }
        HintText { text: qsTr("Sözcükler kökleriyle birleştirilmez: ‘kitap’ ve ‘kitaplar’ ayrı sayılır.") }
    }
}

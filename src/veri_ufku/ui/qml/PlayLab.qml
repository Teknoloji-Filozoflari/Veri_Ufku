import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Öğren: "Kendin dene" etkileşimli laboratuvarları. Yapay veri, ağ ve proje yok.
ColumnLayout {
    id: root
    objectName: "playLab"
    property int lab: 0
    spacing: Theme.md
    readonly property var labs: [
        { title: qsTr("Regresyon doğrusunu sürükle"), key: "regression" },
        { title: qsTr("k-means'i kendin oyna"), key: "kmeans" },
        { title: qsTr("p değeri simülasyonu"), key: "pvalue" },
        { title: qsTr("Eksik ve aşırı öğrenme"), key: "complexity" },
        { title: qsTr("Kaç küme? Dirsek ve siluet"), key: "clustercount" },
        { title: qsTr("Sinir ağını eğit"), key: "neural" },
        { title: qsTr("Z-skoru ve normal dağılım"), key: "zscore" }
    ]

    UiLabel { text: qsTr("Kendin dene"); font.pixelSize: Theme.subheading; font.bold: true; Layout.fillWidth: true }
    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Yapay veriyle oyna, sonucu hemen gör. Projene ya da verine dokunmaz; her açılışta aynı başlangıç verisi gelir.")
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        Repeater {
            model: root.labs
            UiButton {
                required property var modelData
                required property int index
                objectName: "playLabTab_" + modelData.key
                text: modelData.title
                tone: "mint"
                checkable: true
                checked: root.lab === index
                multiline: false
                onClicked: root.lab = index
            }
        }
    }
    RegressionPlay { visible: root.lab === 0; Layout.fillWidth: true }
    KMeansPlay { visible: root.lab === 1; Layout.fillWidth: true }
    PValuePlay { visible: root.lab === 2; Layout.fillWidth: true }
    ComplexityPlay { visible: root.lab === 3; Layout.fillWidth: true }
    ClusterCountPlay { visible: root.lab === 4; Layout.fillWidth: true }
    NeuralPlay { visible: root.lab === 5; Layout.fillWidth: true }
    ZScorePlay { visible: root.lab === 6; Layout.fillWidth: true }
}

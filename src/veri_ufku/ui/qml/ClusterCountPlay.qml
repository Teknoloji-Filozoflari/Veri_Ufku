import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// Kaç küme? k'yı değiştir; dirsek (küme içi hata) ve siluet birlikte okunur.
// Gerçek küme sayısı gizlidir; "Gerçeği göster" ile açılır.
ColumnLayout {
    id: root
    objectName: "clusterCountPlay"
    spacing: Theme.sm

    property int seed: 1
    property int k: 2
    property bool reveal: false
    property var study: ({})
    readonly property string verdict: {
        if (study.k === undefined) return ""
        if (study.k === 1) return qsTr("k=1 tüm veriyi tek öbek sayar; siluet tanımsızdır.")
        if (study.k === study.best_k) return qsTr("Siluetin en yüksek olduğu k. Dirsekte de eğrinin belirgin büküldüğü yere bak; iki işaret birbirini doğruluyorsa güven artar.")
        return qsTr("Siluet bu k'da en iyi değil (en yükseği k=%1). Yine de siluet tek başına karar vermez; öbekler gerçekten ayrışıyor mu, grafiğe bak.").arg(study.best_k)
    }

    function run() { study = playLab.clusterCountStudy(seed, k); scatter.requestPaint(); sweep.requestPaint() }
    Component.onCompleted: run()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("Gizli sayıda öbekten oluşan yapay veri. k küme sayısını değiştir: dirsek grafiğinde küme içi hata (inertia) hep düşer, bu yüzden tek başına en iyi k'yı söylemez; siluet ise öbeklerin ne kadar ayrıştığını ölçer.")
    }
    Canvas {
        id: scatter
        objectName: "clusterCountScatter"
        Layout.fillWidth: true
        Layout.preferredHeight: 260
        Accessible.name: qsTr("Seçili k için kümelere renklenmiş noktalar")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.study.points) return
            var f = Plot.frame(width, height, 0, 10, 0, 10)
            Plot.axes(ctx, f, 0, 10, 0, 10, Theme.secondary.toString(), Theme.border.toString())
            for (var i = 0; i < root.study.points.length; i++)
                Plot.dot(ctx, f.x(root.study.points[i][0]), f.y(root.study.points[i][1]), 4, Plot.PALETTE[root.study.labels[i] % Plot.PALETTE.length])
        }
    }
    GridLayout {
        Layout.fillWidth: true
        columns: width > 560 ? 2 : 1
        UiLabel { text: qsTr("Küme sayısı k: %1").arg(root.k) }
        Slider { objectName: "clusterCountK"; Layout.fillWidth: true; from: 1; to: 8; stepSize: 1; value: root.k; Accessible.name: qsTr("Küme sayısı k"); onMoved: { root.k = Math.round(value); root.run() } }
    }
    Canvas {
        id: sweep
        objectName: "clusterCountSweep"
        Layout.fillWidth: true
        Layout.preferredHeight: 200
        Accessible.name: qsTr("k'ya göre inertia (dirsek) ve siluet")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.study.inertia) return
            var ks = [1, 2, 3, 4, 5, 6, 7, 8], top = root.study.inertia[0]
            var f = Plot.frame(width, height, 1, 8, 0, 1)
            Plot.axes(ctx, f, 1, 8, 0, 1, Theme.secondary.toString(), Theme.border.toString())
            Plot.polyline(ctx, f, ks, root.study.inertia.map(function(v) { return v / top }), Theme.dataTone.toString(), 2, 0, 1)
            Plot.polyline(ctx, f, ks, root.study.silhouette.map(function(v) { return v === null ? null : Math.max(0, v) }), Theme.accent.toString(), 2, 0, 1)
            Plot.vline(ctx, f, root.study.k, Theme.learningTone.toString(), true)
        }
    }
    UiLabel {
        objectName: "clusterCountScore"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: root.study.k === undefined ? "" : qsTr("k=%1 · inertia %2 · siluet %3 (mavi: inertia/ilk değer, sarı: siluet)").arg(root.study.k).arg(root.study.inertia[root.study.k - 1].toFixed(1)).arg(root.study.silhouette[root.study.k - 1] === null ? "—" : root.study.silhouette[root.study.k - 1].toFixed(2))
    }
    UiLabel { objectName: "clusterCountVerdict"; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.learningTone; text: root.verdict }
    UiLabel {
        objectName: "clusterCountTruth"
        visible: root.reveal && root.study.hidden_blobs !== undefined
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: root.study.hidden_blobs === undefined ? "" : qsTr("Veriyi üreten gerçek öbek sayısı: %1. Gerçek veride bu bilgi yoktur; bu yüzden karar tek ölçüte bırakılmaz.").arg(root.study.hidden_blobs)
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "clusterCountReveal"; text: root.reveal ? qsTr("Gerçeği gizle") : qsTr("Gerçek öbek sayısını göster"); onClicked: root.reveal = !root.reveal }
        UiButton { objectName: "clusterCountNew"; text: qsTr("Yeni veri"); quiet: true; onClicked: { root.seed = root.seed + 1; root.reveal = false; root.run() } }
    }
}

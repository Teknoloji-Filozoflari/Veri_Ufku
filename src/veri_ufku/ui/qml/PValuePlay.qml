import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "PlayPlot.js" as Plot

// p değeri simülasyonu: iki grup, gerçek fark ve örnek büyüklüğü seçilir.
// Tek çalışma "fark yok" dünyasıyla kıyaslanır; yinelenen çalışmalar p<0,05 payını gösterir.
ColumnLayout {
    id: root
    objectName: "pvaluePlay"
    spacing: Theme.sm

    property int seed: 1
    property int n: 20
    property real effect: 0
    property var study: ({})
    property var repeated: ({})

    function run() { study = playLab.pvalueStudy(seed, n, effect); repeated = ({}); nullCanvas.requestPaint(); repeatCanvas.requestPaint() }
    function again() { seed = seed + 1; run() }
    function repeat() { repeated = playLab.pvalueRepeat(seed, n, effect); repeatCanvas.requestPaint() }
    Component.onCompleted: run()

    UiLabel {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.secondary
        text: qsTr("İki grup düşün. Gerçek farkı ve grup büyüklüğünü sen seç. Gri dağılım, \"gerçekte fark yok\" olsaydı tesadüfen çıkacak farkları gösterir; sarı çizgi senin çalışmandaki fark.")
    }
    GridLayout {
        Layout.fillWidth: true
        columns: width > 560 ? 4 : 2
        UiLabel { text: qsTr("Grup başına gözlem: %1").arg(root.n) }
        Slider { objectName: "pvalueN"; Layout.fillWidth: true; from: 5; to: 100; stepSize: 1; value: root.n; Accessible.name: qsTr("Grup başına gözlem sayısı"); onMoved: { root.n = Math.round(value); root.run() } }
        UiLabel { text: qsTr("Gerçek fark: %1 SS").arg(root.effect.toFixed(2)) }
        Slider { objectName: "pvalueEffect"; Layout.fillWidth: true; from: 0; to: 1.5; stepSize: 0.05; value: root.effect; Accessible.name: qsTr("Gruplar arası gerçek fark (standart sapma cinsinden)"); onMoved: { root.effect = value; root.run() } }
    }
    Canvas {
        id: nullCanvas
        objectName: "pvalueNullCanvas"
        Layout.fillWidth: true
        Layout.preferredHeight: 240
        Accessible.name: qsTr("Fark yokken tesadüfen çıkan farkların dağılımı ve gözlenen fark")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.study.edges) return
            var e = root.study.edges
            var span = Math.max(Math.abs(e[0]), Math.abs(e[e.length - 1]), Math.abs(root.study.observed) * 1.1)
            var f = Plot.frame(width, height, -span, span, 0, 100)
            Plot.axes(ctx, f, -span, span, 0, 100, Theme.secondary.toString(), Theme.border.toString())
            Plot.histogram(ctx, f, root.study.counts, e, Theme.muted.toString())
            Plot.vline(ctx, f, root.study.observed, Theme.accent.toString(), false)
            Plot.vline(ctx, f, -root.study.observed, Theme.accent.toString(), true)
        }
    }
    UiLabel {
        objectName: "pvalueResult"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: root.study.p_value === undefined ? "" : qsTr("Gözlenen fark %1 · p = %2").arg(root.study.observed.toFixed(2)).arg(root.study.p_value.toFixed(3))
    }
    UiLabel {
        objectName: "pvalueMeaning"
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        color: Theme.learningTone
        text: root.study.p_value === undefined ? "" : (root.study.p_value < 0.05
              ? qsTr("Fark yokken bu kadar büyük bir farkın çıkması nadir (yaklaşık %1 olasılık). Bu, farkın büyüklüğünü ya da önemini söylemez.").arg("%" + Math.round(root.study.p_value * 100))
              : qsTr("Fark yokken bile bu kadar fark sık çıkar (yaklaşık %1). Bu, \"fark yok\" demek değil; elde yeterli kanıt yok demektir.").arg("%" + Math.round(root.study.p_value * 100)))
    }
    Canvas {
        id: repeatCanvas
        objectName: "pvalueRepeatCanvas"
        visible: !!root.repeated.counts
        Layout.fillWidth: true
        Layout.preferredHeight: 200
        Accessible.name: qsTr("Yinelenen çalışmaların p değeri dağılımı")
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            if (!root.repeated.edges) return
            var f = Plot.frame(width, height, 0, 1, 0, 100)
            Plot.axes(ctx, f, 0, 1, 0, 100, Theme.secondary.toString(), Theme.border.toString())
            Plot.histogram(ctx, f, root.repeated.counts, root.repeated.edges, Theme.dataTone.toString())
            Plot.vline(ctx, f, 0.05, Theme.accent.toString(), true)
        }
    }
    UiLabel {
        objectName: "pvalueRepeatResult"
        visible: !!root.repeated.counts
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        font.bold: true
        text: !root.repeated.counts ? "" : (root.effect === 0
              ? qsTr("%1 çalışmada p<0,05 çıkan pay: %2. Oysa gerçek fark sıfır; bu yanlış alarmdır (beklenen: yaklaşık %3).").arg(root.repeated.studies).arg("%" + Math.round(root.repeated.share_significant * 100)).arg("%5")
              : qsTr("%1 çalışmada p<0,05 çıkan pay: %2. Bu, bu fark ve grup büyüklüğünde farkı yakalama gücüdür.").arg(root.repeated.studies).arg("%" + Math.round(root.repeated.share_significant * 100)))
    }
    Flow {
        Layout.fillWidth: true
        spacing: Theme.sm
        UiButton { objectName: "pvalueAgain"; text: qsTr("Çalışmayı yeniden yap"); primary: true; onClicked: root.again() }
        UiButton { objectName: "pvalueRepeat"; text: qsTr("500 kez tekrarla"); onClicked: root.repeat() }
    }
}

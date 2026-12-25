import QtQuick
import QtQuick.Layouts
import "Format.js" as Format

// Neden-sonuç haritası: kutular sütunları, oklar varsayılan etkiyi gösterir. Kutular sürüklenebilir.
ColumnLayout {
    id: editor
    property var graph: ({nodes: [], edges: []})
    property var columns: []
    property bool wide: true
    property string helpContext: "causal"
    readonly property var roles: [
        {id: "treatment", name: qsTr("Uygulama")}, {id: "outcome", name: qsTr("Sonuç")},
        {id: "confounder", name: qsTr("Karıştırıcı")}, {id: "mediator", name: qsTr("Ara adım")},
        {id: "collider", name: qsTr("Ortak sonuç")}, {id: "other", name: qsTr("Diğer")}
    ]
    readonly property real boxWidth: 132 * Theme.scale
    readonly property real boxHeight: 52 * Theme.scale
    signal edited()
    spacing: Theme.sm
    Layout.fillWidth: true

    function label(id) {
        const found = columns.find(function(c) { return c.id === id })
        return found ? found.name : String(id).replace("latent:", "")
    }
    function roleName(id) {
        const found = roles.find(function(r) { return r.id === id })
        return found ? found.name : id
    }
    function copy() { return JSON.parse(JSON.stringify(graph)) }
    function change(next) {
        graph = next
        edited()
    }
    function nodeNames() {
        return [{id: "", name: qsTr("Seçin")}].concat(graph.nodes.map(function(n) { return {id: n.id, name: label(n.id)} }))
    }
    function addNode() {
        const hidden = latent.text.trim()
        const id = hidden ? "latent:" + hidden : (node.currentValue || "")
        if (!id || !reason.text.trim())
            return
        const next = copy()
        const existing = next.nodes.find(function(n) { return n.id === id })
        if (existing) {
            existing.role = role.currentValue
            existing.reason = reason.text
        } else {
            const count = next.nodes.length
            next.nodes.push({id: id, role: role.currentValue, reason: reason.text, x: 0.15 + 0.16 * (count % 5), y: 0.25 + 0.35 * Math.min(2, Math.floor(count / 5))})
        }
        change(next)
        latent.text = ""
        reason.text = ""
    }
    function addEdge() {
        const from = fromNode.currentValue, to = toNode.currentValue
        if (!from || !to || from === to || !edgeReason.text.trim())
            return
        const next = copy()
        if (next.edges.some(function(e) { return e.from === from && e.to === to }))
            return
        next.edges.push({from: from, to: to, reason: edgeReason.text})
        change(next)
        edgeReason.text = ""
    }
    function removeNode(id) {
        const next = copy()
        next.nodes = next.nodes.filter(function(n) { return n.id !== id })
        next.edges = next.edges.filter(function(e) { return e.from !== id && e.to !== id })
        change(next)
    }
    function removeEdge(index) {
        const next = copy()
        next.edges.splice(index, 1)
        change(next)
    }
    onGraphChanged: canvas.requestPaint()

    Rectangle {
        objectName: "causalDagCanvas"
        visible: editor.graph.nodes.length > 0
        Layout.fillWidth: true
        Layout.preferredHeight: 260 * Theme.scale
        color: Theme.field
        border.color: Theme.border
        radius: Theme.radius
        clip: true
        Canvas {
            id: canvas
            readonly property color ink: Theme.secondary
            anchors.fill: parent
            onInkChanged: requestPaint()
            onWidthChanged: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                ctx.reset()
                ctx.strokeStyle = ink
                ctx.fillStyle = ink
                ctx.lineWidth = 2
                for (const e of editor.graph.edges) {
                    const a = editor.graph.nodes.find(function(n) { return n.id === e.from })
                    const b = editor.graph.nodes.find(function(n) { return n.id === e.to })
                    if (!a || !b)
                        continue
                    const ax = a.x * width, ay = a.y * height
                    let bx = b.x * width, by = b.y * height
                    const angle = Math.atan2(by - ay, bx - ax)
                    const gap = Math.min((editor.boxWidth / 2 + 4) / Math.max(0.001, Math.abs(Math.cos(angle))), (editor.boxHeight / 2 + 4) / Math.max(0.001, Math.abs(Math.sin(angle))))
                    bx -= gap * Math.cos(angle)
                    by -= gap * Math.sin(angle)
                    ctx.beginPath()
                    ctx.moveTo(ax, ay)
                    ctx.lineTo(bx, by)
                    ctx.stroke()
                    ctx.beginPath()
                    ctx.moveTo(bx, by)
                    ctx.lineTo(bx - 10 * Math.cos(angle - 0.5), by - 10 * Math.sin(angle - 0.5))
                    ctx.lineTo(bx - 10 * Math.cos(angle + 0.5), by - 10 * Math.sin(angle + 0.5))
                    ctx.closePath()
                    ctx.fill()
                }
            }
        }
        Repeater {
            model: editor.graph.nodes
            Rectangle {
                id: vertex
                required property var modelData
                required property int index
                x: modelData.x * parent.width - width / 2
                y: modelData.y * parent.height - height / 2
                width: editor.boxWidth
                height: editor.boxHeight
                radius: Theme.radius
                color: Theme.surface
                border.color: modelData.role === "treatment" || modelData.role === "outcome" ? Theme.accent : Theme.border
                clip: true
                Column {
                    anchors.centerIn: parent
                    width: parent.width - Theme.sm * 2
                    UiLabel {
                        width: parent.width
                        text: editor.label(vertex.modelData.id)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap
                    }
                    UiLabel {
                        width: parent.width
                        text: editor.roleName(vertex.modelData.role)
                        color: Theme.secondary
                        font.pixelSize: Theme.small
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        wrapMode: Text.NoWrap
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.SizeAllCursor
                    drag.target: vertex
                    onReleased: {
                        const next = editor.copy()
                        next.nodes[vertex.index].x = Math.max(0.05, Math.min(0.95, (vertex.x + vertex.width / 2) / vertex.parent.width))
                        next.nodes[vertex.index].y = Math.max(0.05, Math.min(0.95, (vertex.y + vertex.height / 2) / vertex.parent.height))
                        editor.change(next)
                    }
                }
            }
        }
    }

    UiCheckBox {
        id: editing
        objectName: "causalDagEdit"
        Layout.fillWidth: true
        text: qsTr("Haritayı elle düzenle")
    }
    SettingGrid {
        visible: editing.checked
        wide: editor.wide
        ChoiceCombo {
            id: node
            objectName: "causalDagNode"
            label: qsTr("Kutu için sütun")
            model: editor.columns
        }
        UiTextField {
            id: latent
            objectName: "causalDagLatent"
            label: qsTr("ya da ölçülmeyen bir neden")
            Layout.fillWidth: true
        }
        ChoiceCombo {
            id: role
            objectName: "causalDagRole"
            label: qsTr("Rolü")
            model: editor.roles
        }
    }
    RowLayout {
        visible: editing.checked
        Layout.fillWidth: true
        spacing: Theme.sm
        UiTextField {
            id: reason
            objectName: "causalDagReason"
            label: qsTr("Bu rolü neden verdin?")
            Layout.fillWidth: true
        }
        UiButton {
            objectName: "causalDagAddNode"
            Layout.alignment: Qt.AlignBottom
            text: qsTr("Kutu ekle")
            leadIcon: "plus"
            onClicked: editor.addNode()
        }
    }
    SettingGrid {
        visible: editing.checked && editor.graph.nodes.length > 1
        wide: editor.wide
        ChoiceCombo {
            id: fromNode
            objectName: "causalDagFrom"
            label: qsTr("Ok nereden çıkıyor?")
            model: editor.nodeNames()
        }
        ChoiceCombo {
            id: toNode
            objectName: "causalDagTo"
            label: qsTr("Nereye gidiyor?")
            model: editor.nodeNames()
        }
    }
    RowLayout {
        visible: editing.checked && editor.graph.nodes.length > 1
        Layout.fillWidth: true
        spacing: Theme.sm
        UiTextField {
            id: edgeReason
            objectName: "causalDagEdgeReason"
            label: qsTr("Bu etkiyi neden bekliyorsun?")
            Layout.fillWidth: true
        }
        UiButton {
            objectName: "causalDagAddEdge"
            Layout.alignment: Qt.AlignBottom
            text: qsTr("Ok ekle")
            leadIcon: "plus"
            onClicked: editor.addEdge()
        }
    }
    Repeater {
        model: editing.checked ? editor.graph.nodes : []
        RowLayout {
            required property var modelData
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText { text: editor.label(parent.modelData.id) + " · " + editor.roleName(parent.modelData.role) + " · " + parent.modelData.reason }
            UiButton {
                text: qsTr("Kutuyu sil")
                quiet: true
                leadIcon: "trash-2"
                onClicked: editor.removeNode(parent.modelData.id)
            }
        }
    }
    Repeater {
        model: editing.checked ? editor.graph.edges : []
        RowLayout {
            required property var modelData
            required property int index
            Layout.fillWidth: true
            spacing: Theme.sm
            HintText { text: Format.fill(qsTr("%1, %2 sütununu etkiler · %3"), [editor.label(parent.modelData.from), editor.label(parent.modelData.to), parent.modelData.reason]) }
            UiButton {
                text: qsTr("Oku sil")
                quiet: true
                leadIcon: "trash-2"
                onClicked: editor.removeEdge(parent.index)
            }
        }
    }
}

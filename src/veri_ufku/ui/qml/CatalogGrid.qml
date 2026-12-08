import QtQuick
import QtQuick.Layouts

// Katalog ızgarası: kartlar genişliğe göre 1–4 sütuna dizilir.
GridLayout {
    id: grid
    Layout.fillWidth: true
    columns: Math.max(1, Math.min(4, Math.floor((width + columnSpacing) / (230 + columnSpacing))))
    columnSpacing: Theme.sm
    rowSpacing: Theme.sm
    uniformCellWidths: true
}

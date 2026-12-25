import QtQuick
import QtQuick.Layouts

// Ekrandaki sonucu veren modelin eğitim kodu; kod olarak yazılamayan sonuçta görünmez.
PythonCode {
    visible: validation.modelPython.length > 0
    title: qsTr("Bu modelin Python kodu")
    hint: qsTr("Veriyi aynı satırlardan böler, modeli eğitir ve başarısını ölçer. Uygulama olmadan çalışır. Kod dosya yolunu ve sütun adlarını içerir; paylaşmadan önce gözden geçir.")
    code: open ? validation.modelPython : ""
    suggestedName: "model.py"
    onSave: function(path) { validation.saveModelPython(path) }
}

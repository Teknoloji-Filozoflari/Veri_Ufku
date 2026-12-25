import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: panel
    objectName: "connectorPanel"
    property string helpContext: "connector-connection"
    property bool expanded: false
    readonly property string kind: kindInput.currentText
    readonly property bool databaseSource: ["postgresql", "mysql", "mariadb", "duckdb"].indexOf(kind) >= 0
    readonly property bool sqlServer: ["postgresql", "mysql", "mariadb"].indexOf(kind) >= 0
    Layout.fillWidth: true
    spacing: Theme.md
    function request() {
        return JSON.stringify({kind: kind, endpoint: endpointInput.text, database: databaseInput.text,
            user: userInput.text, port: portInput.value, credential_ref: referenceInput.text, ca_file: caInput.text,
            schema: schemaInput.text, table: tableInput.text, key_column: keyInput.text,
            columns: columnsInput.text.length ? columnsInput.text.split(",").map(x => x.trim()) : [],
            filters: JSON.parse(filtersInput.text || "[]"), timeout: timeoutInput.value,
            max_rows: rowsInput.value, max_bytes: bytesInput.value * 1024 * 1024,
            max_pages: pagesInput.value, terms_acknowledged: terms.checked,
            allow_loopback_http: loopback.checked, field_mapping: JSON.parse(mappingInput.text || "{}"),
            bucket: bucketInput.text, object_key: objectInput.text, version_id: versionInput.text,
            object_format: objectFormat.currentText, snapshot_header: snapshotInput.text,
            attribution: attributionInput.text, cache_policy: cacheInput.checked ? "project-permitted" : "", tile_z: tileZ.value, tile_x: tileX.value, tile_y: tileY.value, records_field: recordsInput.text, next_field: nextInput.text, total_field: totalInput.text})
    }
    function submit(tables) {
        try {
            formError.text = ""
            if (tables) imports.listTables(request()); else imports.connectSource(request())
        } catch (error) { formError.text = "Filtre ya da eşleme metni okunamadı; yazımını kontrol et." }
    }
    UiButton { objectName: "connectorToggle"; text: panel.expanded ? "Veri kaynağına bağlan" : "Veritabanı, web servisi ya da bulut dosyası"; tone: "cyan"; onClicked: panel.expanded = !panel.expanded }
    ColumnLayout {
        visible: panel.expanded
        enabled: !imports.busy
        Layout.fillWidth: true
        spacing: Theme.sm
        UiLabel { text: "Veritabanından, web servisinden ya da bulut dosyasından veri al. Bağlantı yalnız düğmeye basınca kurulur; veri önce bilgisayarına kopyalanır."; wrapMode: Text.Wrap; Layout.fillWidth: true }
        UiCombo { id: kindInput; objectName: "connectorKind"; accessibleLabel: "Kaynağın türü"; model: imports.connectorKinds; Layout.fillWidth: true; onActivated: { imports.connectionEdited(); referenceInput.text = ""; secretInput.text = ""; schemaInput.text = currentText === "duckdb" ? "main" : currentText === "mysql" || currentText === "mariadb" ? databaseInput.text : "public" } }
        UiLabel { text: panel.kind === "duckdb" ? "Yerel DuckDB dosyası" : "Adres"; Layout.fillWidth: true }
        ConnectorField { id: endpointInput; objectName: "connectorEndpoint"; Accessible.name: "Adres"; placeholderText: panel.kind === "duckdb" ? "/home/…/kaynak.duckdb" : panel.databaseSource ? "db.example.org" : "https://api.example.org/data"; Layout.fillWidth: true; enabled: !imports.busy }
        ConnectorField { id: databaseInput; objectName: "connectorDatabase"; Accessible.name: "Veritabanı adı"; visible: panel.sqlServer; placeholderText: "Veritabanı"; Layout.fillWidth: true }
        UiSpinBox { onValueModified: imports.connectionEdited(); id: portInput; objectName: "connectorPort"; Accessible.name: "Port (0: olağan)"; visible: panel.sqlServer; from: 0; to: 65535; value: 0; Layout.fillWidth: true }
        ConnectorField { id: userInput; objectName: "connectorUser"; Accessible.name: "Kullanıcı adı"; visible: panel.sqlServer; placeholderText: "Yalnız okuma izni olan kullanıcı"; Layout.fillWidth: true }
        ConnectorField { id: referenceInput; objectName: "connectorCredentialRef"; Accessible.name: "Kayıtlı parola"; placeholderText: "Bu parolaya verdiğin ad"; Layout.fillWidth: true }
        ConnectorField { id: secretInput; objectName: "connectorSecret"; Accessible.name: "Parola ya da anahtar"; placeholderText: "Bilgisayarının parola kasasında saklanır"; echoMode: TextInput.Password; Layout.fillWidth: true }
        UiButton { objectName: "connectorSaveSecret"; text: "Parolayı kasaya kaydet"; enabled: !imports.busy && referenceInput.text.length > 0 && secretInput.text.length > 0; onClicked: { imports.saveCredential(referenceInput.text, secretInput.text); secretInput.text = "" } }
        ConnectorField { id: caInput; objectName: "connectorCA"; Accessible.name: "Sertifika dosyası (isteğe bağlı)"; placeholderText: "Boşsa bilgisayarındakiler kullanılır"; Layout.fillWidth: true; visible: panel.kind !== "duckdb" }
        UiLabel { text: "Seçtiğin tablo ve sütunlar yalnız okunur. Yazma izni olan hesapla bağlanılmaz."; visible: panel.databaseSource; wrapMode: Text.Wrap; Layout.fillWidth: true }
        UiButton { objectName: "connectorListTables"; text: "Bağlan, tabloları göster"; visible: panel.databaseSource; enabled: !imports.busy && terms.checked; onClicked: panel.submit(true) }
        UiCombo { objectName: "connectorTableChoice"; accessibleLabel: "Tablo"; visible: panel.databaseSource && imports.connectorTables.length > 0; model: imports.connectorTables.map(x => x.schema + "." + x.table); Layout.fillWidth: true; onActivated: { imports.connectionEdited(); schemaInput.text = imports.connectorTables[currentIndex].schema; tableInput.text = imports.connectorTables[currentIndex].table } }
        ConnectorField { id: schemaInput; objectName: "connectorSchema"; Accessible.name: "Kaynak şeması"; visible: panel.databaseSource; text: "public"; placeholderText: "Şema"; Layout.fillWidth: true }
        ConnectorField { id: tableInput; objectName: "connectorTable"; Accessible.name: "Kaynak tablosu"; visible: panel.databaseSource; placeholderText: "Tablo"; Layout.fillWidth: true }
        ConnectorField { id: keyInput; objectName: "connectorKey"; Accessible.name: "Satırı tanıtan sütun"; text: "id"; placeholderText: "Örnek: id"; visible: panel.kind !== "s3"; Layout.fillWidth: true }
        ConnectorField { id: columnsInput; objectName: "connectorColumns"; Accessible.name: "Alınacak sütunlar"; visible: panel.databaseSource; placeholderText: "Virgülle ayır; boşsa hepsi"; Layout.fillWidth: true }
        ConnectorField { id: filtersInput; objectName: "connectorFilters"; Accessible.name: "Filtre"; property string helpContext: "connector-query"; visible: panel.databaseSource; text: "[]"; placeholderText: '[{"column":"amount","op":">=","value":10}]'; Layout.fillWidth: true }
        UiLabel { text: "JSON dönen adresler okunur. Çok sayfalı sonuçlarda okuma sırasında veri değişirse satır atlanmış olabilir."; visible: (panel.kind === "http" || panel.kind === "geocoding"); wrapMode: Text.Wrap; Layout.fillWidth: true }
        ConnectorField { id: recordsInput; objectName: "connectorRecordsField"; Accessible.name: "Satırların bulunduğu alan"; text: "items"; visible: (panel.kind === "http" || panel.kind === "geocoding"); Layout.fillWidth: true }
        ConnectorField { id: nextInput; objectName: "connectorNextField"; Accessible.name: "Sonraki sayfanın adres alanı"; text: "next"; visible: (panel.kind === "http" || panel.kind === "geocoding"); Layout.fillWidth: true }
        ConnectorField { id: totalInput; objectName: "connectorTotalField"; Accessible.name: "Toplam satır sayısı alanı"; text: "total"; visible: (panel.kind === "http" || panel.kind === "geocoding"); Layout.fillWidth: true }
        ConnectorField { id: snapshotInput; objectName: "connectorSnapshotHeader"; Accessible.name: "Sürüm başlığı"; property string helpContext: "connector-snapshot"; placeholderText: "Boş bırakabilirsin"; visible: (panel.kind === "http" || panel.kind === "geocoding"); Layout.fillWidth: true }
        ConnectorField { id: mappingInput; objectName: "connectorFieldMapping"; Accessible.name: "Alan eşlemesi (JSON)"; text: "{}"; visible: (panel.kind === "http" || panel.kind === "geocoding"); Layout.fillWidth: true }
        ConnectorField { id: bucketInput; objectName: "connectorBucket"; Accessible.name: "Depo adı (bucket)"; visible: panel.kind === "s3"; placeholderText: "Bucket"; Layout.fillWidth: true }
        ConnectorField { id: objectInput; objectName: "connectorObject"; Accessible.name: "Dosyanın yolu"; visible: panel.kind === "s3"; placeholderText: "Dosyanın yolu"; Layout.fillWidth: true }
        ConnectorField { id: versionInput; objectName: "connectorVersion"; Accessible.name: "Dosya sürümü"; visible: panel.kind === "s3"; placeholderText: "Boşsa en son sürüm"; Layout.fillWidth: true }
        UiCombo { id: objectFormat; objectName: "connectorObjectFormat"; accessibleLabel: "Dosya biçimi"; model: ["parquet", "jsonl", "csv", "ipc"]; visible: panel.kind === "s3"; Layout.fillWidth: true }
        UiLabel { text: "S3 deposundan tek dosya okunur. Anahtarları parola alanına JSON olarak yaz: access_key, secret_key, gerekirse session_token."; visible: panel.kind === "s3"; wrapMode: Text.Wrap; Layout.fillWidth: true }
        UiLabel { text: "Sınırlar: bekleme (saniye), satır, boyut (MB), sayfa"; wrapMode: Text.Wrap; Layout.fillWidth: true }
        UiSpinBox { onValueModified: imports.connectionEdited(); id: timeoutInput; objectName: "connectorTimeout"; Accessible.name: "En çok bekleme (saniye)"; from: 1; to: 60; value: 10; Layout.fillWidth: true }
        UiSpinBox { onValueModified: imports.connectionEdited(); id: rowsInput; objectName: "connectorRowLimit"; Accessible.name: "En çok satır"; from: 1; to: 1000000; value: 100000; Layout.fillWidth: true }
        UiSpinBox { onValueModified: imports.connectionEdited(); id: bytesInput; objectName: "connectorByteLimit"; Accessible.name: "En büyük boyut (MB)"; from: 1; to: 512; value: 64; Layout.fillWidth: true }
        UiSpinBox { onValueModified: imports.connectionEdited(); id: pagesInput; objectName: "connectorPageLimit"; Accessible.name: "En çok sayfa"; property string helpContext: "connector-pagination"; from: 1; to: 1000; value: 100; Layout.fillWidth: true; visible: (panel.kind === "http" || panel.kind === "geocoding") }
        UiCheckBox { id: loopback; objectName: "connectorLoopback"; text: "Bu bilgisayardaki deneme sunucusuna şifresiz bağlan"; visible: (panel.kind === "http" || panel.kind === "geocoding") || panel.kind === "s3"; Layout.fillWidth: true }
        ConnectorField { id:attributionInput;objectName:"geoOnlineAttribution";Accessible.name:"Kaynak bilgisi";visible:panel.kind==="tile"||panel.kind==="geocoding";placeholderText:"Haritanın kaynağı ve lisansı";Layout.fillWidth:true }
        UiCheckBox {id:cacheInput;objectName:"geoOnlineCache";text:"Sağlayıcı koşulları bu verinin projede saklanmasına ve dışa aktarılmasına izin veriyor";visible:panel.kind==="tile"||panel.kind==="geocoding";Layout.fillWidth:true}
        UiSpinBox {id:tileZ;objectName:"geoTileZ";Accessible.name:"Harita karesi: yakınlık";from:0;to:18;value:0;visible:panel.kind==="tile";Layout.fillWidth:true}
        UiSpinBox {id:tileX;objectName:"geoTileX";Accessible.name:"Harita karesi: x";from:0;to:262143;value:0;visible:panel.kind==="tile";Layout.fillWidth:true}
        UiSpinBox {id:tileY;objectName:"geoTileY";Accessible.name:"Harita karesi: y";from:0;to:262143;value:0;visible:panel.kind==="tile";Layout.fillWidth:true}
        UiLabel {text:"Seçtiğin tek harita karesi ya da adres sonucu internetten alınır. Kullanım koşulları sağlayıcınındır.";visible:panel.kind==="tile"||panel.kind==="geocoding";Layout.fillWidth:true;wrapMode:Text.Wrap}
        UiCheckBox { id: terms; objectName: "connectorTerms"; text: "Bu kaynağa bağlanmayı ve kullanım koşullarını onaylıyorum"; Layout.fillWidth: true }
        UiLabel { id: formError; text: ""; visible: text.length > 0; color: Theme.error; wrapMode: Text.Wrap; Layout.fillWidth: true }
        UiButton { objectName: "connectorRead"; text: panel.databaseSource ? "Veriyi al ve göster" : "Veriyi al ve göster"; enabled: !imports.busy && terms.checked; tone: "cyan"; onClicked: panel.submit(false) }
        UiLabel { visible: imports.formatMetadata.length > 0 && ["postgresql", "mysql", "mariadb", "duckdb", "http", "s3", "tile", "geocoding"].indexOf(imports.formatId) >= 0; text: imports.formatMetadata; textFormat: Text.PlainText; wrapMode: Text.WrapAnywhere; Layout.fillWidth: true }
    }
}

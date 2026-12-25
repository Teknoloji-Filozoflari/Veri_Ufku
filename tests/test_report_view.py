"""Paylaşılan rapor dosyaları ham kayıt değil, okunur cümle ve tablo taşır."""

import io
import struct
import zipfile

from veri_ufku.exports import docx, report_html, report_slides, report_view
from veri_ufku.exports.report_builder import readable_html

ANALYSIS = dict(
    method="welch_t",
    used_rows=891,
    excluded_rows=0,
    group_labels=["hayatta = 0", "hayatta = 1"],
    spec=dict(path="independent"),
    primary=dict(
        p_value=0.0179,
        effect=dict(
            name="Ortalama farkı (ilk grup−ikinci grup)",
            value=-3.163,
            confidence_interval=dict(low=-5.78, high=-0.55, level=0.95),
        ),
        effect_sizes=[dict(name="Cohen d", value=-0.1586)],
    ),
    summaries=[
        dict(label="hayatta = 0", n=419, mean=17.48, median=11.42, std=19.27),
        dict(label="hayatta = 1", n=472, mean=20.65, median=14.43, std=20.52),
    ],
)


def value():
    png = b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + struct.pack(">II", 1000, 650)
    parts = report_view.reading("analysis", "result", ANALYSIS)
    note = "Keşif raporu."
    blocks = [
        dict(
            kind="findings",
            title="Bulgular",
            findings=["f:1"],
            entries=[
                dict(
                    question="Yaşın beşte biri eksik",
                    method="Not",
                    result="Not · tablonun tamamı",
                    interpretation="Yaşın beşte biri eksik",
                    decision="",
                    stage="incele",
                    stage_label="İlk bakış",
                    counts=[],
                    stale=True,
                )
            ],
        ),
        dict(kind="result", title="Analiz", record_id="run:1", reading=parts, data={}),
        dict(
            kind="chart",
            title="Keşfet",
            record_id="run:2",
            image="chart.png",
            caption="",
            data=dict(spec=dict(kind="box"), used_n=891),
        ),
        dict(
            kind="dictionary",
            title="Veri sözlüğü",
            data=dict(
                columns=[dict(name="yas", type="Decimal(precision=38, scale=1)")]
            ),
        ),
        dict(kind="bibliography", title="Kaynakça", references=[]),
    ]
    spec = dict(title="Titanik", protocol="exploratory", protocol_note=note)
    return dict(spec=spec, blocks=blocks, stale=[dict(kind="dataset_stale")]), {
        "chart.png": png
    }


def test_every_shared_file_reads_as_sentences_and_tables():
    report, files = value()
    page = readable_html(report)
    outputs = [
        page,
        report_html.document(report, files),
        report_slides.document(report, files),
        zipfile.ZipFile(io.BytesIO(docx.document(report, files)))
        .read("word/document.xml")
        .decode(),
    ]
    for text in outputs:
        assert "rastlantıyla açıklanması zor bir fark var (p = 0,018)" in text
        assert "hayatta = 0−hayatta = 1" in text and "-5,78 ile -0,55" in text
        assert "Cohen d = -0,16 (çok küçük)" in text
        assert "Ondalık sayı" in text and "Decimal(" not in text
        assert "tablonun eski hâline ait" in text
        # Kimlikler ve ham alan adları yalnız report.md dökümünde kalır.
        assert "run:1" not in text and "record_id" not in text
        assert "not_recorded" not in text and "Kaynakça" not in text
        assert "report.md" in text
    # Not başlığı aynı cümleyi ikinci kez yazmaz.
    assert page.count("Yaşın beşte biri eksik") == 1


def test_word_report_has_real_tables_and_pictures():
    report, files = value()
    archive = zipfile.ZipFile(io.BytesIO(docx.document(report, files)))
    body = archive.read("word/document.xml").decode()
    assert body.count("<w:tbl>") == 2
    assert archive.read("word/media/image1.png") == files["chart.png"]
    assert "media/image1.png" in archive.read("word/_rels/document.xml.rels").decode()


def test_each_finding_gets_its_own_slide():
    report, _ = value()
    titles = [title for title, _ in report_slides.slides_of(report)]
    assert titles[:3] == ["Titanik", "Yaşın beşte biri eksik", "Analiz"]


def test_model_record_keeps_recorded_numbers():
    record = dict(
        mode="validation",
        selected_model="logistic",
        model_card=dict(target="hayatta", features=[dict(name="yas")]),
        comparison=[
            dict(model="baseline", cv_f1=0.3456),
            dict(model="logistic", cv_f1=0.7361),
        ],
        cv_summary=[dict(metric="accuracy", mean=0.7374, standard_deviation=0.041)],
        evaluations=[
            dict(
                scope="validation",
                evaluation_n=178,
                metrics=[
                    dict(metric="accuracy", value=0.7022, ci_low=0.631, ci_high=0.765)
                ],
            )
        ],
    )
    parts = report_view.reading("baseline", "result", record)
    assert [
        "text",
        "Seçilen model: Lojistik regresyon. Tahmin edilen sütun: hayatta.",
    ] in parts
    tables = [p for p in parts if p[0] == "table"]
    assert tables[0][2] == [
        ["Başlangıç modeli", "0,346"],
        ["Lojistik regresyon", "0,736"],
    ]
    assert tables[1][2][0][0] == "Doğruluk"
    assert tables[1][2][0][2] == "0,737 ± 0,04"

"""Kayıtlı sonuca da yazılan hata metinlerinin sade karşılıkları.

Bu metinler sonuç dosyasının parçasıdır ve açılışta yeniden hesaplanıp karşılaştırılır;
bu yüzden motorda değişmez, yalnız ekranda sade karşılığı gösterilir.
"""

PLAIN = {
    "Prediction strata mevcut group etiketi olmalı.": "Tahmin için grup sütununda bulunan bir değer seç.",
    "AFT predictor tasarımı rank deficient.": "Açıklayıcı sütunlar birbirinin tekrarı gibi. Birini çıkarıp yeniden dene.",
    "AFT convergence/boundary/separation sorunu; model/prediction kapalı.": "Model çözüme ulaşamadı. Açıklayıcı sütun sayısını azaltıp yeniden dene.",
    "AFT observed information singular; separation/CI doğrulanamadı.": "Modelin güven aralığı hesaplanamadı. Açıklayıcı sütun sayısını azalt.",
    "AFT extreme katsayı/nonfinite covariance; separation kontrolü başarısız.": "Model aşırı katsayılar üretti; sonuç güvenilir değil. Açıklayıcı sütunları gözden geçir.",
    "Cox predictors full rank ve değişken olmalı; intercept/constant eklemeyin.": "Açıklayıcı sütunlar değişken olmalı ve birbirinin tekrarı olmamalı.",
    "Cox strata event azlığı; her stratada en az 5/2×predictor event gerekli.": "Bazı gruplarda olay sayısı bu model için az. Grubu kaldır ya da sütun sayısını azalt.",
    "Cox separation/nonconvergence/ill-conditioned bilgi; inference/prediction kapalı.": "Model çözüme ulaşamadı; bir sütun olayı tek başına ayırıyor olabilir. Sütun seçimini değiştir.",
    "Prediction profili model predictor sırasıyla uyuşmuyor.": "Her açıklayıcı sütun için bir değer yaz.",
    "Prediction1–12artan zaman ve takip desteği içinde olmalı; extrapolation kapalı.": "1–12 arası, artan zaman yaz. Zamanlar gözlenen süreyi aşamaz.",
    "Prediction profili eğitim predictor desteği dışında; extrapolation kapalı.": "Yazdığın değerler modelin gördüğü aralığın dışında. Aralık içinden değer yaz.",
    "Prediction strata mevcut model grubuyla aynı olmalı.": "Modelde bulunan bir grup seç.",
    "Prediction extreme log-hazard extrapolation reddi.": "Bu değerler için tahmin aşırı uca kayıyor. Daha tipik değerler yaz.",
    "Event azlığı: model için en az 20/10×parametre observed event gerekli.": "Olay sayısı bu model için az; en az 20 olay ve sütun başına 10 olay gerekir.",
    "Nuisance fold sızıntısı.": "Ara tahminlerde aynı satır iki kez kullanıldı; hesap durduruldu.",
    "Nuisance tasarımı rank deficient; covariate değiştirin.": "Karıştırıcı sütunlar birbirinin tekrarı gibi. Birini çıkarıp yeniden dene.",
    "Propensity separation/nonconvergence; positivity doğrulanamadı.": "Uygulama grupları karıştırıcılarla tamamen ayrılıyor; adil karşılaştırma yapılamaz.",
    "Outcome nuisance arm örneklemi/rank yetersiz.": "Gruplardan birinde bu kadar karıştırıcı için yeterli satır yok.",
    "Out-of-fold kapsamı/sonlu nuisance doğrulanamadı.": "Bazı satırlar için ara tahmin hesaplanamadı. Karıştırıcı sütunları azalt.",
    "Propensity exact0/1: positivity yok; infinite weights hesaplanmaz.": "Bazı satırların uygulama alma olasılığı tam 0 ya da 1; gruplar karşılaştırılamaz.",
    "Her adjustment covariate DAG üzerinde gerekçeli seçilmeli.": "Karıştırıcı sütunların hepsi haritada bir kutu olmalı.",
    "Total etki için tedavi sonrası descendant/mediator adjustment reddi.": "Uygulamadan sonra oluşan bir sütunu karıştırıcı seçtin; bu, etkiyi gizler. Çıkar.",
    "Collider/mediator adjustment total ATE şablonuna uygun değil.": "Ara adım ya da ortak sonuç olan bir sütun karıştırıcı olarak kullanılamaz. Çıkar.",
    "Seçili covariate seti beyan edilen DAG'de backdoor yollarını kapatmıyor.": "Haritada uygulama ile sonucu birlikte etkileyen, hesaba katılmamış bir neden var.",
    "DAG randomizasyon beyanıyla çelişiyor: açık backdoor yolu.": "Haritadaki bir ok, grupların rastgele dağıtıldığı bilgisiyle çelişiyor.",
    "Instrument DAG üzerinde gerekçeli node olmalı.": "Araç değişken haritada bir kutu olmalı.",
    "IV independence DAG'de gerekçelendirilemiyor: instrument incoming cause.": "Haritada araç değişkeni etkileyen bir ok var; araç dışarıdan gelmeli.",
    "IV exclusion DAG çelişkisi: treatment dışında outcome yolu.": "Haritada araç, sonucu uygulama dışında bir yoldan da etkiliyor.",
    "DAG instrument→treatment relevance hipotezi içermiyor.": "Haritada araç değişkenden uygulamaya giden ok yok.",
    "Randomizasyon allocation/SRM uyumsuzluğu; ITT yorumu engelli.": "Grup büyüklükleri planlanan orana uymuyor; dağıtım bozulmuş olabilir.",
    "Nuisance singularity.": "Karıştırıcı sütunlarla ara tahmin hesaplanamadı. Sütunları azalt.",
    "Positivity/extreme weights sorunu: clipping/trimming otomatik yapılmaz.": "Bazı satırların öteki grupta benzeri yok; ağırlıklar aşırı büyüyor.",
    "Propensity iki kol aralıkları örtüşmüyor.": "İki grup birbirine hiç benzemiyor; adil karşılaştırma yapılamaz.",
    "Caliper içinde en az 3 matched pair yok.": "Yeterince benzeyen en az 3 çift bulunamadı. Benzerlik sınırını gevşet.",
    "Pretrend placebo farkı görünür; parallel-trends şablonu desteklenmiyor.": "Gruplar uygulamadan önce de farklı yönde gidiyormuş; bu yöntem uygun değil.",
    "Weak/relevance instrument sorunu; weak-IV robust inference yok.": "Araç değişken uygulamayı çok zayıf etkiliyor; güvenilir hesap yapılamaz.",
}


def plain(text):
    text = str(text or "")
    for original, shown in PLAIN.items():
        text = text.replace(original, shown)
    return text

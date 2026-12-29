"""Ortak test altyapısı.

Buradaki iki düzenleme **yalnız test ortamını** etkiler; ürünün bütçe ve kabul
sözleşmesi değişmez.

1. **Oturum bellek bütçesi.** `ComputeBudget.ram_bytes` varsayılanı 2 GiB'dir ve
   bellek nöbetçileri bunu **işlemin kendi RSS'iyle** karşılaştırır
   (`importers/delimited.py`, `jobs/supervision.py`). Uygulamada süreç tek bir
   projeyi taşır; test koşucusunda ise aynı süreç binlerce testin yerel
   kütüphane tamponlarını (hdf5 · arrow · ses · netcdf) üst üste biriktirir.
   Süreç 2 GiB'ı geçtiğinde sonraki **bütün** işlemler "bellek bütçesi aşıldı"
   ile reddedilir ve uzun oturumlarda kaskat hataları oluşur. Test oturumunda
   bu tavan, oturumun birikimini kapsayacak biçimde yükseltilir; bütçenin
   **anlamı** değişmez, yalnız "tek uygulama oturumu" ölçeğinden çıkılır.
   Nöbetçinin kendisi ayrı testlerde açık bütçelerle sınanır
   (`test_performance.py`, `test_compute_budget.py`).

2. **Kalan işçi süreçleri.** `jobs/admission.py` süreç rezervasyonunu süreç içi
   global bir listede tutar ve `max_processes=1` olduğu için aynı anda tek işçi
   yaşayabilir. Bir test işçisini hâlâ çalışırken bitirirse rezervasyon boşalmaz
   ve sonraki testlerin işçi başlatmaları reddedilir.
"""

import dataclasses
import importlib.metadata
import importlib.util
import os

import pytest

# Qt import'undan önce ayarlanmalı.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from veri_ufku.compat import TORCH_VERSION  # noqa: E402
from veri_ufku.domain.contracts import ComputeBudget  # noqa: E402


def _raise_session_ram_budget():
    """Test oturumunun varsayılan RAM bütçesini oturum birikimine göre ayarla.

    Yalnız `ComputeBudget()` ile oluşturulan varsayılanlar değişir; açık bütçe
    veren her test kendi değerini kullanmaya devam eder.
    """
    requested = int(os.environ.get("VU_TEST_RAM_BYTES", 8 * 1024**3))
    defaults = ComputeBudget.__init__.__defaults__
    if not defaults:
        return
    names = [field.name for field in dataclasses.fields(ComputeBudget)]
    index = names.index("ram_bytes")
    patched = list(defaults)
    patched[index] = requested
    ComputeBudget.__init__.__defaults__ = tuple(patched)


_raise_session_ram_budget()


def _terminate(process):
    """Süreci nazikçe kapat; zaten kapanmışsa sessizce geç."""
    try:
        alive = (
            process.is_alive()
            if hasattr(process, "is_alive")
            else process.poll() is None
        )
    except (OSError, ValueError):
        alive = False
    if not alive:
        return
    try:
        if hasattr(process, "terminate"):
            process.terminate()
        elif hasattr(process, "kill"):
            process.kill()
    except (OSError, ValueError):
        pass
    try:
        if hasattr(process, "join"):
            process.join(timeout=1)
        elif hasattr(process, "wait"):
            process.wait(timeout=1)
    except (OSError, ValueError):
        pass


@pytest.fixture(autouse=True)
def _forget_registered_plugins():
    """Testin kaydettiği eklenti yeteneklerini test sonunda kayıt defterinden sil.

    `plugins/discovery.register` güvenilen eklentiyi süreç içi `CAPABILITIES`
    sözlüğüne ekler (uygulamada oturum boyunca kalması doğrudur). Test koşucusunda
    bu kayıt sonraki testlere sızar ve "her yetenek tam destek ayrıntısı taşır"
    gibi kayıt defteri denetimleri, eklenti testinden sonra koşunca düşer.
    Yalnız test sırasında eklenen `plugin.` kimlikleri silinir; içe aktarma
    anında kaydolan yerleşik yeteneklere dokunulmaz.
    """
    from veri_ufku.domain.capabilities import CAPABILITIES

    before = {k for k in CAPABILITIES if k.startswith("plugin.")}
    yield
    for key in [k for k in CAPABILITIES if k.startswith("plugin.")]:
        if key not in before:
            CAPABILITIES.pop(key, None)


@pytest.fixture(autouse=True)
def _reap_leaked_workers():
    """Test sonunda kalan işçi süreçlerini kapat ve rezervasyonu boşalt."""
    yield
    try:
        from veri_ufku.jobs import admission
    except ImportError:  # pragma: no cover
        return
    with admission._LOCK:
        leaked = list(admission._RUNNING)
        admission._RUNNING.clear()
    for process, _ in leaked:
        _terminate(process)
        close = getattr(process, "close", None)
        if close is not None and hasattr(process, "is_alive"):
            try:
                if not process.is_alive():
                    close()
            except (OSError, ValueError):
                pass


# 3. **Takılan kapanış.** Bazı yerel kütüphaneler (loky semaforları, Qt) testler
#    bittikten sonra yorumlayıcı kapanışında asılı kalabiliyor; CI koşusu bu yüzden
#    saatlerce "çalışıyor" görünür. `VU_TEST_HARD_EXIT=1` verildiğinde, pytest
#    raporunu ve junit dosyasını yazdıktan sonra süreç pytest'in çıkış koduyla
#    doğrudan kapanır. Sonuç değişmez; yalnız asılı kapanış atlanır.
_EXIT_STATUS = {}


def pytest_sessionfinish(session, exitstatus):
    _EXIT_STATUS["status"] = int(exitstatus)


@pytest.hookimpl(trylast=True)
def pytest_unconfigure(config):
    if os.environ.get("VU_TEST_HARD_EXIT") == "1" and "status" in _EXIT_STATUS:
        import sys

        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(_EXIT_STATUS["status"])


# Ek paket (extra) kurulu olmayan yerel ortamda ilgili test dosyaları toplanamaz ya da
# yetenek kapalı olduğu için düşer. Burada o dosyalar açıkça atlanır ve başlıkta yazılır.
# CI'da (`CI` tanımlı) hiçbir şey atlanmaz: orada tüm eklentiler kurulu olmak zorundadır.
EXTRA_TESTS = {
    "duckdb": (
        "test_connector_gui",
        "test_connectors",
        "test_relational_backends",
        "test_connector_optional_servers",
    ),
    "boto3": ("test_connector_gui",),
    "pyogrio": ("test_geo_boundaries",),
    "rasterio": (
        "test_geo",
        "test_geo_boundaries",
        "test_geo_network",
        "test_geo_world",
    ),
    "pymc": ("test_bayes", "test_bayes_gui"),
    "torch": (
        "test_neural",
        "test_neural_gui",
        "test_recurrent",
        "test_recurrent_gui",
        "test_vision",
        "test_vision_gui",
        "test_vision_network",
    ),
}
# Dosyanın geri kalanı ek paket olmadan da çalışır; yalnız bu testler ister.
EXTRA_TEST_ITEMS = {
    "vosk": (
        "test_real_audio_gui_missing_speech_model_and_cancel",
        "test_frozen_package_carries_what_addons_and_dynamic_imports_need",
    ),
}
PINNED = {"torch": TORCH_VERSION}
_SKIPPED: dict[str, str] = {}


def _extra_problem(name):
    if importlib.util.find_spec(name) is None:
        return "kurulu değil"
    wanted = PINNED.get(name)
    if wanted:
        try:
            have = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return "kurulu değil"
        if have != wanted:
            return f"sürüm {have}, uygulama {wanted} ister"
    return None


def pytest_ignore_collect(collection_path, config):
    if os.environ.get("CI"):
        return None
    stem = collection_path.stem
    for name, files in EXTRA_TESTS.items():
        if stem in files:
            problem = _extra_problem(name)
            if problem:
                _SKIPPED[stem] = f"{name} {problem}"
                return True
    return None


def pytest_report_header(config):
    if _SKIPPED:
        return "ek paket eksiği nedeniyle atlanan dosyalar: " + ", ".join(
            f"{k} ({v})" for k, v in sorted(_SKIPPED.items())
        )
    return None


def pytest_collection_modifyitems(config, items):
    if os.environ.get("CI"):
        return
    # Dosya adı açıkça verildiğinde `pytest_ignore_collect` çalışmaz: toplanabilen ama ek
    # paket isteyen dosyaların testleri burada atlanır.
    for item in items:
        stem = item.path.stem
        for name, files in EXTRA_TESTS.items():
            problem = _extra_problem(name) if stem in files else None
            if problem:
                _SKIPPED[stem] = f"{name} {problem}"
                item.add_marker(pytest.mark.skip(reason=f"{name} {problem}"))
        for name, tests in EXTRA_TEST_ITEMS.items():
            problem = _extra_problem(name)
            if problem and getattr(item, "originalname", item.name) in tests:
                item.add_marker(pytest.mark.skip(reason=f"{name} {problem}"))

"""Adresten dosya indirme: kullanıcının açık eylemiyle, HTTPS, boyut sınırlı.

İndirilen dosya kullanıcının kendi indirdiği bir dosya gibi davranır: kalıcı
"İndirilenler" klasörüne yazılır, sonra olağan Aktar yolundan (değişmez kopya,
önizleme, tür önerisi, içe aktarma) geçer. HTML sayfası kazınmaz; sayfa yanıtı
reddedilir. Kimlik bilgisi taşıyan adres ve HTTPS dışı yönlendirme kabul edilmez.
"""

import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlsplit

from veri_ufku.importers.connector_contracts import safe_url
from veri_ufku.storage.project_model import ProjectError

MAX_BYTES = 512 * 1024 * 1024
CHUNK = 1024 * 1024
SUFFIXES = {
    ".csv",
    ".tsv",
    ".txt",
    ".json",
    ".jsonl",
    ".ndjson",
    ".parquet",
    ".xlsx",
    ".ods",
    ".zip",
    ".gz",
    ".feather",
    ".arrow",
    ".sqlite",
    ".db",
}
TYPES = {
    "text/csv": ".csv",
    "application/csv": ".csv",
    "text/tab-separated-values": ".tsv",
    "application/json": ".json",
    "application/x-ndjson": ".jsonl",
    "application/vnd.apache.parquet": ".parquet",
    "application/x-parquet": ".parquet",
    "application/zip": ".zip",
    "application/gzip": ".gz",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
}


def _redirects(allow_loopback):
    class Checked(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            safe_url(newurl, allow_loopback)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return Checked


def file_name(url, content_type):
    """Adresin son parçasından güvenli bir dosya adı; uzantı yoksa türden."""
    raw = unquote(Path(urlsplit(url).path).name) or "indirilen"
    name = re.sub(r"[^\w.\-]+", "_", raw).strip("._") or "indirilen"
    name = name[:120]
    suffix = Path(name).suffix.lower()
    if suffix not in SUFFIXES:
        guessed = TYPES.get(content_type)
        if guessed is None:
            raise ProjectError(
                "Adres bir veri dosyası vermiyor (CSV, JSON, Parquet, XLSX…). "
                "Web sayfalarından tablo kazınmaz; dosyanın doğrudan indirme adresini verin."
            )
        name += guessed
    return name


def unique(directory, name):
    target = directory / name
    stem, suffix, n = target.stem, target.suffix, 1
    while target.exists():
        n += 1
        target = directory / f"{stem}-{n}{suffix}"
    return target


def download(
    url,
    directory,
    control,
    allow_loopback=False,
    ca_file="",
    timeout=30,
    max_bytes=MAX_BYTES,
):
    url = safe_url(str(url or "").strip(), allow_loopback)
    context = ssl.create_default_context(cafile=ca_file or None)
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=context), _redirects(allow_loopback)
    )
    request = urllib.request.Request(
        url, headers={"User-Agent": "Veri_Ufku", "Accept": "*/*"}
    )
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    try:
        with opener.open(request, timeout=timeout) as response:
            content_type = response.headers.get_content_type()
            if content_type in ("text/html", "application/xhtml+xml"):
                raise ProjectError(
                    "Adres bir web sayfası döndürdü, veri dosyası değil. "
                    "Web sayfalarından tablo kazınmaz; dosyanın doğrudan indirme adresini verin."
                )
            length = response.headers.get("Content-Length")
            if length and length.isdigit() and int(length) > max_bytes:
                raise ProjectError(
                    f"Dosya {max_bytes // (1024 * 1024)} MiB indirme sınırını aşıyor."
                )
            target = unique(directory, file_name(response.geturl(), content_type))
            partial = target.with_name(target.name + ".part")
            received = 0
            try:
                with open(partial, "wb") as out:
                    while True:
                        control.check()
                        chunk = response.read(CHUNK)
                        if not chunk:
                            break
                        received += len(chunk)
                        if received > max_bytes:
                            raise ProjectError(
                                f"Dosya {max_bytes // (1024 * 1024)} MiB indirme sınırını aşıyor."
                            )
                        out.write(chunk)
                        control.progress("indiriliyor (bayt)", received, None)
                if received == 0:
                    raise ProjectError("Adres boş bir dosya döndürdü.")
                partial.replace(target)
            finally:
                partial.unlink(missing_ok=True)
            return target
    except urllib.error.HTTPError as error:
        raise ProjectError(f"Sunucu indirmeyi reddetti (HTTP {error.code}).") from error
    except urllib.error.URLError as error:
        raise ProjectError(f"Adrese ulaşılamadı: {error.reason}") from error
    except TimeoutError as error:
        raise ProjectError("İndirme zaman aşımına uğradı.") from error

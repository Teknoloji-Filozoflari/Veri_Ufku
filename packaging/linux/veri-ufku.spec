# rpmbuild input for scripts/build_linux_packages.py: repackages the PyInstaller folder.
%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none
# Libraries in the private folder are neither offered to nor asked from the system.
%global __provides_exclude_from ^/usr/lib/veri-ufku/.*$
%global __requires_exclude_from ^/usr/lib/veri-ufku/.*$
# Zstandard on every processor: small file, fast to install.
%global _binary_payload w16T0.zstdio

Name: veri-ufku
Version: %{app_version}
Release: %{app_release}
Summary: Local and offline data science workspace
License: GPL-3.0-or-later
URL: https://github.com/Teknoloji-Filozoflari/Veri_Ufku
%{app_requires}

%description
Veri_Ufku imports data, cleans it with reversible steps, draws charts, runs
statistical analyses and trains models on your own computer. Python, Qt and the
scientific libraries are included in the private application folder.

%install
mkdir -p %{buildroot}
cp -al %{app_tree}/usr %{buildroot}/

%files
/usr/lib/veri-ufku
/usr/bin/veri-ufku
/usr/share/applications/org.veriufku.Veri_Ufku.desktop
/usr/share/icons/hicolor/*/apps/org.veriufku.Veri_Ufku.png
/usr/share/metainfo/org.veriufku.Veri_Ufku.metainfo.xml
/usr/share/doc/veri-ufku

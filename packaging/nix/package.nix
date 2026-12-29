# Uygulamayı uv.lock'taki paketlerin aynısıyla kurar (uv2nix); hazır Linux paketini açmaz.
{
  lib,
  pkgs,
  python313,
  callPackage,
  runCommand,
  makeWrapper,
  pyproject-nix,
  uv2nix,
  pyproject-build-systems,
}:
let
  workspace = uv2nix.lib.workspace.loadWorkspace { workspaceRoot = ../..; };

  # Qt'nin, tekerleklerinin içinde gelmeyen sistem kitaplıkları.
  qtLibraries = with pkgs; [
    alsa-lib
    dbus
    expat
    fontconfig
    freetype
    glib
    libdrm
    libgbm
    krb5.lib
    libGL
    libpulseaudio
    libxkbcommon
    nspr
    nss
    systemdLibs
    wayland
    xcb-util-cursor
    xorg.libX11
    xorg.libXcomposite
    xorg.libXcursor
    xorg.libXdamage
    xorg.libXext
    xorg.libXfixes
    xorg.libXi
    xorg.libXrandr
    xorg.libXrender
    xorg.libXtst
    xorg.libxcb
    xorg.libxkbfile
    xorg.xcbutil
    xorg.xcbutilimage
    xorg.xcbutilkeysyms
    xorg.xcbutilrenderutil
    xorg.xcbutilwm
    zlib
    zstd
  ];
  qtOverrides =
    final: prev:
    let
      libraries = names: map (name: "${final.${name}}/lib/python3.13/site-packages") names;
      patched =
        name: others:
        prev.${name}.overrideAttrs (old: {
          buildInputs = (old.buildInputs or [ ]) ++ qtLibraries;
          # Uygulamanın açmadığı Qt parçaları (veritabanı sürücüleri, GTK teması) eksik kalabilir.
          autoPatchelfIgnoreMissingDeps = true;
          preFixup = (old.preFixup or "") + lib.concatMapStrings (site: ''
            for folder in "${site}/shiboken6" "${site}/PySide6" "${site}/PySide6/Qt/lib"; do
              if [ -d "$folder" ]; then addAutoPatchelfSearchPath "$folder"; fi
            done
          '') (libraries others);
        });
    in
    {
      pyside6-essentials = patched "pyside6-essentials" [ "shiboken6" ];
      pyside6-addons = patched "pyside6-addons" [
        "shiboken6"
        "pyside6-essentials"
      ];
      # Kilitli paketler içinde yalnız kaynağı yayımlanan tek paket.
      srt = prev.srt.overrideAttrs (old: {
        nativeBuildInputs = (old.nativeBuildInputs or [ ]) ++ final.resolveBuildSystem { setuptools = [ ]; };
      });
    };

  pythonSet = (callPackage pyproject-nix.build.packages { python = python313; }).overrideScope (
    lib.composeManyExtensions [
      pyproject-build-systems.overlays.default
      (workspace.mkPyprojectOverlay { sourcePreference = "wheel"; })
      qtOverrides
    ]
  );
  environment = pythonSet.mkVirtualEnv "veri-ufku-env" {
    veri-ufku = [
      "formats"
      "arrays"
      "audio"
      "graphs"
      "privacy"
      "audio-speech"
    ];
  };
  version = (builtins.fromTOML (builtins.readFile ../../pyproject.toml)).project.version;
  # NixOS dışında ekran kartı sürücüsü bu yoldan bulunamaz; pencere Mesa ile açılır.
  softwareGraphics = pkgs.writeText "veri-ufku-graphics.sh" ''
    export __GLX_VENDOR_LIBRARY_NAME=mesa
    export __EGL_VENDOR_LIBRARY_DIRS=${pkgs.mesa}/share/glvnd/egl_vendor.d
    export LIBGL_DRIVERS_PATH=${pkgs.mesa}/lib/dri
    export GBM_BACKENDS_PATH=${pkgs.mesa}/lib/gbm
    export LD_LIBRARY_PATH=${pkgs.mesa}/lib''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
  '';
  qt = "${environment}/lib/python3.13/site-packages/PySide6/Qt";
in
runCommand "veri-ufku-${version}"
  {
    inherit version;
    pname = "veri-ufku";
    nativeBuildInputs = [ makeWrapper ];
    passthru = { inherit environment; };
    meta = {
      description = "Local and offline data science workspace";
      homepage = "https://github.com/Teknoloji-Filozoflari/Veri_Ufku";
      license = lib.licenses.gpl3Plus;
      platforms = [ "x86_64-linux" ];
      mainProgram = "veri-ufku";
    };
  }
  ''
    # LD_LIBRARY_PATH: indirilen eklentiler sıradan Linux paketleridir, bunları sistemde arar.
    for name in veri-ufku python; do
      target=$name
      if [ "$name" = python ]; then target=../libexec/veri-ufku-python; fi
      mkdir -p "$out/bin" "$out/libexec"
      makeWrapper "${environment}/bin/$name" "$out/bin/$target" \
        --set QT_PLUGIN_PATH "${qt}/plugins" \
        --set QML_IMPORT_PATH "${qt}/qml" \
        --set QML2_IMPORT_PATH "${qt}/qml" \
        --set-default FONTCONFIG_FILE "${pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; }}" \
        --run '[ -e /run/opengl-driver ] || . ${softwareGraphics}' \
        --prefix LD_LIBRARY_PATH : "${
          lib.makeLibraryPath [
            pkgs.stdenv.cc.cc.lib
            pkgs.zlib
          ]
        }"
    done
    branding=${../../src/veri_ufku/assets/branding}
    install -Dm644 "$branding/org.veriufku.Veri_Ufku.desktop" -t "$out/share/applications"
    install -Dm644 ${../linux/org.veriufku.Veri_Ufku.metainfo.xml} \
      "$out/share/metainfo/org.veriufku.Veri_Ufku.metainfo.xml"
    install -Dm644 ${../../LICENSE} "$out/share/doc/veri-ufku/copyright"
    for size in 16 24 32 48 64 128 256 512; do
      install -Dm644 "$branding/icon-$size.png" \
        "$out/share/icons/hicolor/''${size}x$size/apps/org.veriufku.Veri_Ufku.png"
    done
  ''

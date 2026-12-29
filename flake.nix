{
  description = "Veri_Ufku — yerel ve çevrimdışı veri bilimi uygulaması";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    pyproject-nix = {
      url = "github:pyproject-nix/pyproject.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    uv2nix = {
      url = "github:pyproject-nix/uv2nix";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    pyproject-build-systems = {
      url = "github:pyproject-nix/build-system-pkgs";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.uv2nix.follows = "uv2nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      self,
      nixpkgs,
      pyproject-nix,
      uv2nix,
      pyproject-build-systems,
    }:
    let
      # uv.lock'taki vosk paketi Linux'ta yalnız bu işlemci için hazır.
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
      package = pkgs.callPackage ./packaging/nix/package.nix {
        inherit pyproject-nix uv2nix pyproject-build-systems;
      };
    in
    {
      packages.${system} = {
        veri-ufku = package;
        default = package;
      };
      apps.${system}.default = {
        type = "app";
        program = "${package}/bin/veri-ufku";
      };
      checks.${system} = {
        inherit package;
        smoke = pkgs.runCommand "veri-ufku-installed-smoke" { nativeBuildInputs = [ package ]; } ''
          export HOME="$TMPDIR" QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
          veri-ufku --smoke-test
          touch "$out"
        '';
      };
    };
}

{
  description = "Iot Server";
  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs?ref=nixos-unstable";
    naersk.url = "github:nix-community/naersk";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = {
    self,
    nixpkgs,
    naersk,
    flake-utils,
  }: let
    supportedSystems = [
      "x86_64-linux"
      "aarch64-linux"
    ];
  in
    flake-utils.lib.eachSystem supportedSystems (
      system: let
        pkgs = nixpkgs.legacyPackages.${system};
        naerskLib = pkgs.callPackage naersk {};
        nativeBuildInputs = with pkgs; [
          rustPlatform.bindgenHook
          pkg-config
        ];
        buildInputs = with pkgs; [
        ];
      in {
        packages.default = naerskLib.buildPackage {
          pname = "iot-server";
          version = "0.1.0-git";
          src = self;

          inherit buildInputs nativeBuildInputs;

          release = false;
        };
        devShells.default = pkgs.mkShell {
          inherit buildInputs nativeBuildInputs;
          packages = with pkgs; [
            cargo
            rustc
            rust-analyzer
            rustfmt

            python314
            python314Packages.streamlit
            python314Packages.pandas
            python314Packages.pandas-stubs
            python314Packages.plotly
            python314Packages.openai
          ];
          shellHook = ''
            export SHELL=/run/current-system/sw/bin/bash
          '';
        };
      }
    );
}

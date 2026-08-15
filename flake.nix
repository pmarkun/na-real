{
  description = "Na Real - comparador de planos de governo";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
    in {
      devShells = forAllSystems (system:
        let pkgs = import nixpkgs { inherit system; };
        in {
          default = pkgs.mkShell {
            packages = with pkgs; [
              nodejs_22
              pnpm
              python312
              uv
              just
              poppler-utils
              tesseract5
              sqlite
              curl
              unzip
            ];
            shellHook = ''
              export UV_PYTHON=${pkgs.python312}/bin/python
              export PYTHONUTF8=1
            '';
          };
        });
    };
}


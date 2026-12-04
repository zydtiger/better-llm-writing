{
  description = "Local CLI for rewriting English prose with a GGUF model via llama.cpp";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
  };

  outputs =
    { self, nixpkgs }:
    let
      inherit (nixpkgs) lib;
      systems = [
        "aarch64-darwin"
        "x86_64-darwin"
        "aarch64-linux"
        "x86_64-linux"
      ];
      forAllSystems = lib.genAttrs systems;
      mkPackage =
        pkgs:
        pkgs.python3Packages.buildPythonApplication {
          pname = "better-llm-writing";
          version = "0.1.0";
          pyproject = true;

          src = self;

          build-system = [ pkgs.python3Packages.hatchling ];

          checkPhase = ''
            runHook preCheck
            python3 -m unittest discover -s tests -v
            runHook postCheck
          '';

          meta = {
            description = "Local CLI for rewriting English prose with a GGUF model via llama.cpp";
            homepage = "https://github.com/zydtiger/better-llm-writing";
            license = lib.licenses.mit;
            platforms = lib.platforms.unix;
            mainProgram = "better-llm-writing";
          };
        };
    in
    {
      packages = forAllSystems (
        system:
        let
          better-llm-writing = mkPackage nixpkgs.legacyPackages.${system};
        in
        {
          inherit better-llm-writing;
          default = better-llm-writing;
        }
      );

      checks = forAllSystems (system: {
        package = self.packages.${system}.default;
      });

      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          default = pkgs.mkShell {
            packages = [
              pkgs.python3
              pkgs.uv
            ];
          };
        }
      );

      formatter = forAllSystems (system: nixpkgs.legacyPackages.${system}.nixfmt-tree);
    };
}

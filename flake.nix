{
  description = "Data-driven NixOS/Home Manager host framework and declarative service helpers";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
  };

  outputs =
    { nixpkgs, ... }:
    let
      systems = [ "x86_64-linux" ];
      forAllSystems = nixpkgs.lib.genAttrs systems;
      pkgsFor = system: nixpkgs.legacyPackages.${system};
    in
    {
      lib = {
        # The framework itself: core (attrs/lists/toggles/registry/
        # composition/validation/package-routing), framework
        # (host/home/package/bundle/preset/resolve/export/waybar/webui),
        # render (command/kdl/css), theme + symbols. System-independent.
        framework = import ./lib/framework;

        # Typed option specs shared by consumers and by the helper
        # modules below (ipv4, checked, serviceDefSpec, ...).
        types = import ./lib/types.nix { inherit (nixpkgs) lib; };

        # Function { lib, pkgs, root } -> type -> checked registry
        # imported from <root>/<type>.nix.
        packageRegistry = import ./lib/package-registry.nix;

        # Function { pkgs } -> { formatter, check } (nixfmt wrapper;
        # the formatting script is bundled in lib/format-nix.sh).
        formatting = import ./lib/formatting.nix;

        # The declarative helper aggregator (mkServiceUser,
        # mkPostgresDatabase(s), mkReverseProxy, mkDeclarativeService,
        # mkSetupSops, waybar/system/ci/topology script libraries).
        # helpersFor takes a system; helpers is the x86_64-linux pin.
        helpersFor = system: import ./lib/default.nix (pkgsFor system);
        helpers = import ./lib/default.nix (pkgsFor "x86_64-linux");
      };

      formatter = forAllSystems (
        system: (import ./lib/formatting.nix { pkgs = pkgsFor system; }).formatter
      );

      checks = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
          formatting = import ./lib/formatting.nix { inherit pkgs; };
        in
        {
          formatting = formatting.check ./.;

          eval-smoke = pkgs.runCommand "nixweave-eval-smoke" { nativeBuildInputs = [ pkgs.nix ]; } ''
            export HOME="$TMPDIR" NIX_STATE_DIR="$TMPDIR/nix-state" NIX_LOG_DIR="$TMPDIR/nix-log"
            nix-instantiate --eval --strict --json -E '
              let
                pkgs = import ${pkgs.path} { system = "${system}"; };
                fw = import (${./lib} + "/framework");
                helpers = import (${./lib} + "/default.nix") pkgs;
                types = import (${./lib} + "/types.nix") { inherit (pkgs) lib; };
                reconciler = helpers.mkSafeReconciler {
                  name = "smoke";
                  script = "true";
                };
                ip = types.checked types.ipv4 "10.0.0.1";
                fakeRegistryRoot = ${./tests/fixtures/packages};
                registry = helpers.mkPackageRegistry fakeRegistryRoot "system";
              in {
                inherit ip;
                hasApplyHost = fw.framework.host ? applyHost;
                hasApplyHome = fw.framework.home ? applyHome;
                reconcilerName = builtins.head (builtins.attrNames reconciler.systemd.services);
                registryHasHello = pkgs.lib.attrNames registry == [ "fixture" ];
              }
            ' > smoke.json
            ${pkgs.jq}/bin/jq -e '.hasApplyHost and .hasApplyHome and (.registryHasHello) and (.ip == "10.0.0.1")' smoke.json
            cat smoke.json
            touch "$out"
          '';
        }
      );
    };
}

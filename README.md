# nixweave

A data-driven framework for NixOS + Home Manager hosts, plus a library
of declarative service helpers. Hosts are described by plain data
files (`roles.nix`, `presets.nix`, `packages.nix`, `settings.nix`,
`module-flags.nix` below a `data/hosts/<host>/` directory); the
framework resolves roles → bundles/presets → typed settings, validates
the result (unknown fields and ill-typed values abort evaluation),
and renders the enabled package/module flags into NixOS options.

Extracted from the homelab flake that uses it in production
(`flakesonnix/homelab`) — this repository is the single source for
the framework code; the homelab consumes it as a flake input.

![nix flake check](assets/screenshot-flake-check.png)

## Layout

- `lib/framework/`
  - `core/` — attrs, lists, toggles, registry, composition,
    validation, package routing. Pure functions over attrsets.
  - `framework/` — `host` (`loadHostDirectory`, `applyHost`), `home`
    (`loadHomeDirectory`, `applyHome`), `package`, `bundle`,
    `preset`, `resolve`, `keys`, `actions`, `export`, `waybar`,
    `webui`, `data`.
  - `render/` — command, KDL (niri) and CSS renderers.
  - `theme.nix`, `symbols.nix`, `flake/checks.nix` — the consumer-side
    check suite (see below).
- `lib/*.nix` — helper libraries (all take `{ lib, pkgs, ... }`):
  - `types.nix` — typed specs (`checked`, `ipv4`, `serviceDefSpec`,
    `packageRegistryType`, …). Unknown/ill-typed fields abort.
  - `services.nix`, `network.nix`, `storage.nix`,
    `reconciliation.nix` — `mkServiceUser`, `mkPostgresDatabase(s)`,
    `mkReverseProxy`, `mkOIDCClient`, `mkDeclarativeService`
    (idempotent systemd reconcilers), DNS records/zones, storage
    volumes/shares, backup policies.
  - `package-registry.nix` — typed, checked import of
    `<root>/<type>.nix` package registries.
  - `ci.nix`, `secret-keys.nix`, `system-scripts.nix`,
    `waybar-scripts.nix`, `topology.nix`, `topology-fixer.nix` —
    script libraries (CI check apps, keygen services, waybar/mako
    scripts, nix-topology SVG fixing).
  - `formatting.nix` — nixfmt formatter + check derivation
    (script bundled as `lib/format-nix.sh`).
  - `default.nix` — aggregator: `import ./lib/default.nix pkgs`
    returns every helper above plus `mkSetupSops`.

No host-, user- or network-specific values are baked in: roots,
registries, package paths and allowed module-flag roots are all
parameters (with documented defaults where a sensible generic exists).

## Consuming it

```nix
# flake.nix
inputs.nixweave.url = "github:flakesonnix/nixweave";
```

Pass the framework to your hosts as a special argument, enriched with
the shared `types` if your modules validate values against them:

```nix
# flake/hosts.nix (sketch)
let
  frameworkLib = inputs.nixweave.lib.framework // {
    types = inputs.nixweave.lib.types;
    helpers = inputs.nixweave.lib.helpers;
  };
in
{
  nixosConfigurations.myhost = nixpkgs.lib.nixosSystem {
    system = "x86_64-linux";
    specialArgs = { inherit frameworkLib; };
    modules = [ ./hosts/myhost/configuration.nix ];
  };

  flake.lib = inputs.nixweave.lib.framework;
}
```

Then glue each host to its data directory (this file stays in the
consumer repo — it is the only host-specific wiring):

```nix
# hosts/myhost/host.nix
root:
{ config, lib, pkgs, wrappers, frameworkLib, systemPackageRegistry, ... }:
{
  config = frameworkLib.framework.host.applyHost {
    inherit lib;
    host = frameworkLib.framework.host.loadHostDirectory {
      inherit lib root;
      args = { inherit config pkgs wrappers; };
    };
    presetRoot = ../../data/presets;
    roleRoot = ../../data/roles;
    packageRegistry = systemPackageRegistry;
    packagePath = [ "myservices" ];         # rendered option path
    basePackagePath = [ "myservices" "basePackages" ];
  };
}
```

Helpers are plain functions — import the aggregator in flake files
(`inputs.nixweave.lib.helpers`) or thread it through
`specialArgs`/`extraSpecialArgs` into modules.

### Consumer check suite

`lib/framework/flake/checks.nix` is written against a consuming
data-driven flake (it expects `self.nixosConfigurations.p53` and a
`data/hosts/p53` + `data/home/lucy` layout) and can be imported from
the consumer's `flake/checks.nix`:

```nix
frameworkChecks =
  (import "${inputs.nixweave}/lib/framework/flake/checks.nix" {
    inherit self pkgs;
    p53-config = self.nixosConfigurations.p53;
  }).checks;
```

## Development

```sh
nix flake check   # eval smoke test + formatting check
nix fmt           # format tracked .nix files (git-aware)
```

## License

MIT — see `LICENSE`.

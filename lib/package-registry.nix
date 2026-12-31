{
  lib,
  pkgs,
  root,
}:
type:
let
  inherit (import ./types.nix { inherit lib; }) checked packageRegistryType;
in
checked packageRegistryType (import (root + "/${type}.nix") { inherit pkgs; })

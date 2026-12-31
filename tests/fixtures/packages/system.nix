{ pkgs }:
{
  fixture = {
    description = "Eval-smoke fixture registry";
    packages = {
      system = [ pkgs.hello ];
      home = [ pkgs.hello ];
    };
  };
}

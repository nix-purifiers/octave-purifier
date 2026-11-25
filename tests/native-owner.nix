{ pkgs, project, environment, specification, packages }:
let
  wrongOwner = pkgs.writeText "wrong-octave-native-owner.json" (builtins.toJSON {
    specification = specification // {
      symbols = specification.symbols // { upfirdn = "purifierproof"; };
    };
    inherit packages;
  });
in
pkgs.runCommand "octave-native-owner-control" { } ''
  if ${pkgs.python3}/bin/python3 ${../pkgs/build-octave-project/native-library.py} \
      ${project} ${environment} ${pkgs.octave} ${wrongOwner} "$TMPDIR/rejected" > log 2>&1; then
    echo "Accepted a symbol from another package" >&2
    exit 1
  fi
  grep -F 'File outside original owner:' log | grep -F 'upfirdn.oct'
  mkdir "$out"
  cp log "$out/"
''

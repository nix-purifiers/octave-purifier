{
  lib,
  runCommandCC,
  python3,
  octave,
  writeText,
}:
{
  project,
  environment,
  specification,
  packages,
}:
let
  relative =
    value:
    builtins.isString value
    && value != ""
    && builtins.all (part: part != "" && part != "." && part != "..") (lib.splitString "/" value);
  identifier =
    value: builtins.isString value && builtins.match "[A-Za-z_][A-Za-z0-9_]*" value != null;
  expected = writeText "octave-native-bridge.json" (
    builtins.toJSON {
      inherit specification packages;
    }
  );
in
assert lib.assertMsg (
  builtins.attrNames specification == [
    "bridge"
    "exports"
    "header"
    "initialize"
    "symbols"
  ]
  && relative specification.bridge
  && relative specification.header
  && builtins.all identifier specification.exports
  && builtins.elem specification.initialize specification.exports
  && lib.unique specification.exports == specification.exports
  && specification.symbols != { }
  && builtins.all identifier (builtins.attrNames specification.symbols)
  && builtins.all (name: builtins.hasAttr name packages) (builtins.attrValues specification.symbols)
) "Invalid native Octave bridge specification";
runCommandCC "octave-native-bridge" {
  nativeBuildInputs = [ python3 ];
  passthru.nativeContext = { inherit project environment specification packages; };
} ''
  python3 ${./native-library.py} ${project} ${environment} ${octave} ${expected} "$out"
''

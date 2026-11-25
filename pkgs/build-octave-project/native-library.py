"""Link an authored facade against the original Octave interpreter package."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

project, environment, sdk, configuration, output = map(Path, sys.argv[1:])
data = json.loads(configuration.read_text())
spec = data['specification']


def owned(path, root):
    path = path.resolve(strict=True)
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f'File outside original owner: {path}')
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


registry = owned(environment / '.octave_packages', environment)
# Ask the original SDK to read its native registry and resolve the named symbols.
program = [
    f'pkg("local_list", {json.dumps(str(registry))});',
    '[local, global_packages] = pkg("list");',
    'assert(isempty(global_packages));',
    'entries = struct("name", {}, "version", {}, "dir", {});',
    'for k = 1:numel(local), p = local{k}; entries(k) = struct("name", p.name, "version", p.version, "dir", p.dir); endfor;',
    'paths = struct();',
]
for package in sorted(set(spec['symbols'].values())):
    program.append(f'pkg("load", {json.dumps(package)});')
for name in spec['symbols']:
    program.append(f'paths.{name} = which({json.dumps(name)});')
program.append('disp(jsonencode(struct("entries", entries, "paths", paths)));')
home = Path('home').absolute()
home.mkdir()
env = dict(os.environ, HOME=str(home))
env.pop('OCTAVE_PATH', None)
receipt = json.loads(subprocess.check_output([
    owned(sdk / 'bin/octave-cli', sdk), '--no-init-all', '--quiet', '--eval', ' '.join(program),
], text=True, env=env))
rows = receipt['entries']
if isinstance(rows, dict):
    rows = [rows]
entries = {row['name']: row for row in rows}
if {name: row['version'] for name, row in entries.items()} != data['packages']:
    raise ValueError('Original Octave package registry differs from locked project graph')
roots = {name: Path(row['dir']).resolve(strict=True) for name, row in entries.items()}
if not all(root.is_relative_to(environment.resolve()) for root in roots.values()):
    raise ValueError('Original Octave package registry points outside its environment')
origins = {
    name: owned(Path(receipt['paths'][name]), roots[package])
    for name, package in spec['symbols'].items()
}

source = (project / 'source').resolve()
bridge, header = (owned(source / spec[key], source) for key in ('bridge', 'header'))
# Preserve C declarations even in a C++ bridge.
probe = Path('bridge-checked.cc')
probe.write_text(f'#include {json.dumps(str(bridge))}\n#include {json.dumps(str(header))}\n')
with probe.open('a') as declarations:
    for name in spec['exports']:
        declarations.write(f'\nstatic decltype(&{name}) check_{name} = &{name};\n')

mkoctfile = owned(sdk / 'bin/mkoctfile', sdk)
includes = shlex.split(subprocess.check_output([mkoctfile, '-p', 'INCFLAGS'], text=True))
libdir = Path(subprocess.check_output([mkoctfile, '-p', 'OCTLIBDIR'], text=True).strip())
libraries = [owned(libdir / name, sdk) for name in ('liboctinterp.so', 'liboctave.so')]
(output / 'lib').mkdir(parents=True)
(output / 'include').mkdir()
library = output / 'lib/libapplication.so'
export_map = Path('exports.map')
export_map.write_text('{ global: ' + ' '.join(f'{name};' for name in spec['exports']) +
                      ' local: *; };\n')
subprocess.run([
    'c++', '-std=c++20', '-shared', '-fPIC', '-Wl,-z,defs',
    f'-Wl,--version-script,{export_map}', '-o', library, probe, *includes,
    '-DOCTAVE_PROJECT_ENVIRONMENT=' + json.dumps(str(environment)),
    f'-Wl,-rpath,{libdir}', *libraries, '-ldl',
], check=True)
symbols = subprocess.check_output(['nm', '-D', '--defined-only', library], text=True)
definitions = {parts[-1]: parts[-2] for line in symbols.splitlines()
               if len(parts := line.split()) >= 3}
if set(definitions) != set(spec['exports']) or any(kind not in ('T', 'W') for kind in definitions.values()):
    raise ValueError('Dynamic ABI symbols differ from declared function exports')
shutil.copyfile(header, output / 'include' / header.name)
(output / 'native-library.json').write_text(json.dumps({
    'environment': str(environment),
    'packages': data['packages'],
    'symbols': spec['symbols'],
    'exports': spec['exports'],
    'origins': {name: str(path) for name, path in origins.items()},
    'inputs': {str(path): digest(path) for path in [registry, bridge, header, mkoctfile, *libraries, *origins.values()]},
    'librarySHA256': digest(library),
}, sort_keys=True) + '\n')

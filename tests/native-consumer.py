"""Load the projected bridge and join Octave's actual symbol paths to the build."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import sys

library = Path(sys.argv[1])
metadata = json.loads((library.parent.parent / 'native-library.json').read_text())
assert hashlib.sha256(library.read_bytes()).hexdigest() == metadata['librarySHA256']
if sys.argv[2] == 'ctypes':
    bridge = ctypes.CDLL(str(library))
    bridge.native_answer.argtypes = [ctypes.c_int]
    bridge.native_origin.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t]
    bridge.native_origin.restype = ctypes.c_int
else:
    from cffi import FFI
    ffi = FFI()
    ffi.cdef('int native_init(void); int native_answer(int);')
    bridge = ffi.dlopen(str(library))
assert bridge.native_init() == 0
assert all(bridge.native_answer(i) == i + 42 for i in range(100))
if sys.argv[2] == 'ctypes':
    for name, expected in metadata['origins'].items():
        buffer = ctypes.create_string_buffer(4096)
        assert bridge.native_origin(name.encode(), buffer, len(buffer)) == 0
        path = Path(os.fsdecode(buffer.value)).resolve()
        assert path == Path(expected)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == metadata['inputs'][expected]

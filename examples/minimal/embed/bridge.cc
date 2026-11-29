#include <climits>
#include <cstring>
#include <dlfcn.h>
#include <octave/oct.h>
#include <octave/interpreter.h>

static octave::interpreter *runtime;
static int anchor;

extern "C" int native_init() {
  if (runtime) return -1;
  try {
    Dl_info self;
    if (!dladdr(&anchor, &self)
        || !dlopen(self.dli_fname, RTLD_NOW | RTLD_GLOBAL | RTLD_NODELETE))
      return -1;
    runtime = new octave::interpreter;
    runtime->read_site_files(false);
    runtime->read_user_files(false);
    runtime->initialize_history(false);
    runtime->initialize();
    runtime->feval("pkg", ovl("local_list", OCTAVE_PROJECT_ENVIRONMENT "/.octave_packages"), 0);
    runtime->feval("pkg", ovl("load", "purifierproof"), 0);
    return 0;
  } catch (...) { return -1; }
}

extern "C" int native_answer(int input) {
  if (!runtime || input > INT_MAX - 42) return -1;
  try {
    return input + runtime->feval("purifier_answer", {}, 1)(0).int_value();
  } catch (...) { return -1; }
}

extern "C" int native_origin(const char *name, char *out, size_t size) {
  if (!runtime || !name || !out) return -1;
  try {
    std::string path = runtime->feval("which", ovl(name), 1)(0).string_value();
    if (path.empty() || path.size() >= size) return -1;
    std::memcpy(out, path.c_str(), path.size() + 1);
    return 0;
  } catch (...) { return -1; }
}

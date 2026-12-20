/* SansScript VM — browser entry point (built with emscripten, see web/build.sh).
 * sans_compile(path) compiles a source file with the embedded self-hosted
 * compiler; sans_run() runs what it made. Each returns the exit status: errors
 * print to stderr and return 1 instead of exiting. */
#include "vm.h"
#include "loader.h"
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <emscripten/emscripten.h>

static int run_sanb(const char *path, int argc, char **argv) {
    SanbModule *module = sanb_load(path);
    if (!module) return 1;
    VM *vm = malloc(sizeof *vm);
    if (!vm) { sanb_free(module); return 1; }
    vm_init(vm, module, argc, argv);
    jmp_buf abort_point;
    int result;
    if (setjmp(abort_point) == 0) {
        vm->abort_jmp = &abort_point;
        result = vm_run(vm);
    } else {
        result = 1;   /* an uncaught error; values it held are left to the next page load */
    }
    fflush(stdout);
    fflush(stderr);
    vm_free(vm);
    free(vm);
    sanb_free(module);
    return result;
}

EMSCRIPTEN_KEEPALIVE
int sans_compile(const char *source_path) {
    char *args[] = {(char *)source_path, "/tmp/program.sanb", "/lib"};
    return run_sanb("/compiler.sanb", 3, args);
}

EMSCRIPTEN_KEEPALIVE
int sans_run(void) {
    return run_sanb("/tmp/program.sanb", 0, NULL);
}

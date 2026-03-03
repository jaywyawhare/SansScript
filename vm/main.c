/* SansScript v2 VM — Entry point */
#include "vm.h"
#include "loader.h"
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "Usage: sansvm <file.sanb>\n");
        return 1;
    }

    SanbModule *module = sanb_load(argv[1]);
    if (!module) return 1;

    VM vm;
    vm_init(&vm, module, argc - 2, argv + 2);
    int result = vm_run(&vm);
    vm_free(&vm);
    sanb_free(module);
    return result;
}

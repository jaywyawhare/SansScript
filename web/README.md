# Playground

SansScript in the browser: the VM compiled to WebAssembly, running the
self-hosted compiler and then your program, in a worker so a runaway loop can
be stopped.

    ./web/build.sh                      # needs emcc (emscripten)
    python3 -m http.server -d web 8000  # then open http://localhost:8000

`node tools/test_web.mjs` runs the conformance programs through the build.

What is different from the command line: there are no files or program
arguments, and `पठ्यताम्` (read a line) asks with the browser's prompt.
The standard library imports as usual: `"सूची.sans" आनीयताम् ।`.

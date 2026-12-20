// The playground runner, shared by index.html and tools/test_web.mjs.
// createPlayground(SansVM) resolves to { run(source, files) → {code, out, err} }.
// files maps extra paths (relative to the program) to their text, for imports.
(function (root) {
  async function createPlayground(SansVM) {
    let out = [], err = [];
    const mod = await SansVM({
      print: (s) => out.push(s),
      printErr: (s) => err.push(s),
    });
    mod.FS.mkdirTree('/lib');
    for (const [name, text] of Object.entries(root.SANS_STDLIB || {})) {
      mod.FS.writeFile('/lib/' + name, text);
    }
    mod.FS.mkdirTree('/play');
    return {
      run(source, files = {}) {
        out = []; err = [];
        for (const [path, text] of Object.entries(files)) {
          const full = '/play/' + path;
          mod.FS.mkdirTree(full.slice(0, full.lastIndexOf('/')));
          mod.FS.writeFile(full, text);
        }
        mod.FS.writeFile('/play/main.sans', source);
        let code = mod.ccall('sans_compile', 'number', ['string'], ['/play/main.sans']);
        if (code === 0) {
          out = [];   // the compiler's own report
          code = mod.ccall('sans_run', 'number', [], []);
        }
        return { code, out: out.join('\n'), err: err.join('\n') };
      },
    };
  }
  root.createPlayground = createPlayground;
})(globalThis);

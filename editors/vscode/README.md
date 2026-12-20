# SansScript for VS Code

Highlights `.sans` files: keywords, verbs, built-ins, properties after `स्य`,
strings with `{…}` interpolation, numbers (both digit scripts, and decimals), `#` and nested `{- -}` comments, and
`#!` pragmas. `॥ … इति` counts as a bracket pair, and Enter after `॥` indents.

Install it by linking this folder into your extensions directory:

    ln -s "$PWD" ~/.vscode/extensions/sansscript

then reload the window. To format a file, run `python3 tools/fmt.py FILE`.

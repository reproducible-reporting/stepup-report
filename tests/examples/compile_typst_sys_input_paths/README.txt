Compile a Typst document whose input `persons` is a path, given with `sys_input_paths`.
Another step builds the file, and a function in `lib/` reads it.
This works because Typst receives the path relative to the project root.
The second step runs in `sub` with `workdir`, so its paths are relative to `sub`.

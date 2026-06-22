# Third-party notices — Il2CppDumper-GUI

This folder is a **graphical wrapper** around third-party software. The GUI
(`Il2CppDumper_GUI.pyw`) and its launcher (`Il2CppDumper GUI.bat`) are original
work, licensed under the repository's MIT `LICENSE`. The components below are
**not** original work and retain their own licenses.

## Il2CppDumper  (MIT License)

The bundled engine binaries and disassembler scripts are from the
**Il2CppDumper** project by **Perfare**:

- `Il2CppDumper.exe`, `Il2CppDumper-x86.exe`
- `config.json`
- `ida.py`, `ida_py3.py`, `ida_with_struct.py`, `ida_with_struct_py3.py`
- `ghidra.py`, `ghidra_wasm.py`, `ghidra_with_struct.py`
- `il2cpp_header_to_ghidra.py`

- Project: https://github.com/Perfare/Il2CppDumper
- License: MIT

```
MIT License

Copyright (c) 2016 Perfare

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

> **Tip:** instead of bundling the two `.exe` files, you can ship just the GUI
> and have users download the official Il2CppDumper release from the link above.
> Uncomment the matching lines in the repository `.gitignore` to do that.

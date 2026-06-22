# Il2CppDumper — GUI Edition

Extract C# metadata (classes, methods, fields, strings) from Unity games built
with **IL2CPP**. This folder is the standard [Il2CppDumper](https://github.com/Perfare/Il2CppDumper)
engine plus a **graphical front-end** that makes the whole workflow point-and-click.

---

## Quick start (GUI)

1. **Double-click `Il2CppDumper GUI.bat`** (or `Il2CppDumper_GUI.pyw` if Python is
   associated with `.pyw`).
2. Click **🔍 Auto-detect from game folder…** and pick the game's install folder.
   The binary and `global-metadata.dat` are found for you.
   *(Or set them by hand with the Browse buttons.)*
3. Leave the options at their defaults and click **▶ DUMP**.
4. When it finishes, click **Open output folder**.

That's it. The GUI writes `config.json` for you and never leaves a console window
hanging — no drag-and-drop, no hand-editing JSON.

> **Requirement:** Python 3.7+ with tkinter (the standard Windows installer from
> [python.org](https://www.python.org/downloads/) includes it — tick *"Add
> python.exe to PATH"*). The dumper itself is Windows-only.

---

## What the GUI does for you

| Feature | What it replaces |
| --- | --- |
| **Auto-detect** | Hunting through `*_Data/il2cpp_data/Metadata/` by hand |
| **File pickers** | Dragging files onto the `.exe` in the right order |
| **Option checkboxes** | Editing `config.json` in a text editor |
| **x64 / x86 switch** | Knowing which `.exe` to run |
| **Live log + progress bar** | A black console that closes itself |
| **Generate Ghidra header** | Running `il2cpp_header_to_ghidra.py` manually |
| **Open output folder** | Digging for where the files went |

### Speed / size tip
Every option you untick is work the dumper skips and files it doesn't write. If
you only need `dump.cs`, you can untick **Dummy DLLs** and **Struct headers** for
a noticeably faster, smaller dump. If you're heading into IDA/Ghidra, keep
**Struct headers** on.

---

## Output files

After a dump, the output folder contains:

| File / folder | Use it for |
| --- | --- |
| `dump.cs` | The reconstructed C# — open in any editor |
| `DummyDll\` | Load these in **dnSpy** / **ILSpy** to browse types interactively |
| `il2cpp.h` | C struct header for **IDA Pro** |
| `il2cpp_ghidra.h` | Ghidra-friendly header (made by *Generate Ghidra header*) |
| `script.json` | Address → name map consumed by the IDA / Ghidra scripts |
| `stringliteral.json` | Decrypted string literals |

---

## Disassembler scripts (IDA Pro & Ghidra)

After dumping with **Struct headers** enabled, feed the results into your
disassembler. Pick the script that matches your tool:

### IDA Pro
Run via *File → Script file…*

| Script | When |
| --- | --- |
| `ida_with_struct_py3.py` | **Recommended.** IDA 7.x+ (Python 3), applies types |
| `ida_py3.py` | Python 3, names only (no struct types) |
| `ida_with_struct.py` | Legacy IDA on Python 2, applies types |
| `ida.py` | Legacy IDA on Python 2, names only |

The `*_with_struct` scripts ask for **`script.json`** *and* **`il2cpp.h`**.

### Ghidra
Run via the *Script Manager*.

| Script | When |
| --- | --- |
| `ghidra_with_struct.py` | **Recommended.** Applies struct types + signatures |
| `ghidra.py` | Names only (no types) |
| `ghidra_wasm.py` | WebAssembly targets (needs the Ghidra wasm plugin) |

**Ghidra header first:** click **Generate Ghidra header** in the GUI to create
`il2cpp_ghidra.h`, then in Ghidra do *File → Parse C Source*, add that file, and
finally run `ghidra_with_struct.py` and select `script.json`.

---

## Command line (still supported)

The GUI is just a wrapper; the engine works exactly as before:

```bat
Il2CppDumper.exe <binary> <global-metadata.dat> <output-directory>
```

Example:

```bat
Il2CppDumper.exe GameAssembly.dll global-metadata.dat .\output
```

`config.json` controls what gets dumped (the GUI edits this same file).

---

## config.json reference

| Key | Default | Meaning |
| --- | --- | --- |
| `DumpMethod` / `DumpField` / `DumpProperty` | `true` | Include these members in `dump.cs` |
| `DumpAttribute` | `true` | Include attributes like `[Serializable]` |
| `DumpFieldOffset` / `DumpMethodOffset` | `true` | Annotate members with offsets / RVA |
| `DumpTypeDefIndex` | `true` | Annotate types with their TypeDefinition index |
| `GenerateDummyDll` | `true` | Produce the `DummyDll\` reference assemblies |
| `GenerateStruct` | `true` | Produce `il2cpp.h` + `script.json` (needed for IDA/Ghidra) |
| `DummyDllAddToken` | `true` | Embed metadata tokens in the dummy DLLs |
| `ForceIl2CppVersion` / `ForceVersion` | `false` / `16` | Override version auto-detection |
| `ForceDump` | `false` | Continue even if metadata looks corrupt |
| `NoRedirectedPointer` | `false` | Disable pointer redirection (try if a dump fails) |
| `RequireAnyKey` | `true` | Wait for a keypress at the end *(the GUI forces this off)* |

---

## Troubleshooting

- **"Python 3 was not found"** — install Python and re-run the `.bat`.
- **Dump fails / wrong version** — tick **Force IL2CPP version** and try the
  game's known version, or enable **Force dump** / **No redirected ptr**.
- **`il2cpp.h not found` when generating the Ghidra header** — run a dump first
  with **Struct headers** enabled.
- **x86 game** — switch the architecture radio to **x86** before dumping.

---

## Files in this folder

```
Il2CppDumper GUI.bat        ← double-click to launch the GUI
Il2CppDumper_GUI.pyw        ← the GUI itself (Python/tkinter, no extra installs)
Il2CppDumper.exe            ← dumper engine (x64)
Il2CppDumper-x86.exe        ← dumper engine (x86)
config.json                 ← dump options (managed by the GUI)
ida*.py / ghidra*.py        ← import scripts for IDA Pro / Ghidra
il2cpp_header_to_ghidra.py  ← standalone header converter (the GUI does this too)
```

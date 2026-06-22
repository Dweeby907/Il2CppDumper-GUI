#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Il2CppDumper GUI
================
A zero-dependency graphical front-end for Il2CppDumper (by Perfare).

It removes every manual step of the classic workflow:
  * no more drag-and-dropping files onto the .exe
  * no more hand-editing config.json
  * auto-detects the binary + global-metadata.dat inside a game folder
  * picks the right architecture (x64 / x86) for you
  * streams the dumper's output live
  * one click to generate the Ghidra-compatible header (il2cpp_ghidra.h)
  * one click to open the output folder

Requires only Python 3.7+ (tkinter ships with the standard Windows installer).
Double-click "Il2CppDumper GUI.bat" or this .pyw file to launch.
"""

import json
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

# --------------------------------------------------------------------------- #
#  Paths & constants
# --------------------------------------------------------------------------- #
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
EXE_X64 = os.path.join(BASE_DIR, "Il2CppDumper.exe")
EXE_X86 = os.path.join(BASE_DIR, "Il2CppDumper-x86.exe")
DEFAULT_OUTPUT = os.path.join(BASE_DIR, "output")

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# Default config (matches the stock Il2CppDumper config.json schema).
DEFAULT_CONFIG = {
    "DumpMethod": True,
    "DumpField": True,
    "DumpProperty": True,
    "DumpAttribute": True,
    "DumpFieldOffset": True,
    "DumpMethodOffset": True,
    "DumpTypeDefIndex": True,
    "GenerateDummyDll": True,
    "GenerateStruct": True,
    "DummyDllAddToken": True,
    "RequireAnyKey": True,
    "ForceIl2CppVersion": False,
    "ForceVersion": 16,
    "ForceDump": False,
    "NoRedirectedPointer": False,
}

# (config-key, label, tooltip) for the boolean options shown as checkboxes.
BOOL_OPTIONS = [
    ("DumpMethod", "Dump methods", "Write method declarations to dump.cs."),
    ("DumpField", "Dump fields", "Write field declarations to dump.cs."),
    ("DumpProperty", "Dump properties", "Write property declarations to dump.cs."),
    ("DumpAttribute", "Dump attributes", "Write attributes (e.g. [Serializable]) to dump.cs."),
    ("DumpFieldOffset", "Field offsets", "Annotate each field with its memory offset."),
    ("DumpMethodOffset", "Method offsets", "Annotate each method with its file offset / RVA."),
    ("DumpTypeDefIndex", "TypeDef index", "Annotate each type with its TypeDefinition index."),
    ("GenerateDummyDll", "Dummy DLLs", "Create reference DLLs you can load in dnSpy / ILSpy."),
    ("GenerateStruct", "Struct headers", "Create il2cpp.h + script.json for IDA / Ghidra."),
    ("DummyDllAddToken", "DLL tokens", "Embed metadata tokens in the dummy DLLs."),
    ("ForceDump", "Force dump", "Keep going even when the metadata looks corrupt."),
    ("NoRedirectedPointer", "No redirected ptr", "Disable pointer redirection (try if a dump fails)."),
]

# Hint shown after a successful dump.
NEXT_STEPS = (
    "Next steps:\n"
    "  - dump.cs            -> the decompiled C# (open in any text editor)\n"
    "  - DummyDll\\          -> load these in dnSpy / ILSpy to browse types\n"
    "  - IDA Pro            -> run ida_with_struct_py3.py, pick script.json + il2cpp.h\n"
    "  - Ghidra             -> click 'Generate Ghidra header', then run ghidra_with_struct.py\n"
)


# --------------------------------------------------------------------------- #
#  Small tooltip helper
# --------------------------------------------------------------------------- #
class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, _=None):
        if self.tip or not self.text:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            self.tip, text=self.text, justify="left",
            background="#1e1e1e", foreground="#e0e0e0",
            relief="solid", borderwidth=1, padx=6, pady=3,
            font=("Segoe UI", 8),
        )
        label.pack()

    def _hide(self, _=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


# --------------------------------------------------------------------------- #
#  Main application
# --------------------------------------------------------------------------- #
class Il2CppDumperGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Il2CppDumper GUI")
        self.geometry("760x720")
        self.minsize(680, 640)

        self.log_queue = queue.Queue()
        self.worker = None

        # Variables ---------------------------------------------------------
        self.binary_var = tk.StringVar()
        self.metadata_var = tk.StringVar()
        self.output_var = tk.StringVar(value=DEFAULT_OUTPUT)
        self.arch_var = tk.StringVar(value="x64" if os.path.exists(EXE_X64) else "x86")
        self.force_ver_enabled = tk.BooleanVar(value=False)
        self.force_ver_value = tk.StringVar(value="16")
        self.bool_vars = {key: tk.BooleanVar(value=DEFAULT_CONFIG[key]) for key, _, _ in BOOL_OPTIONS}
        self.status_var = tk.StringVar(value="Ready.")

        self._build_style()
        self._build_widgets()
        self._load_config()
        self.after(100, self._drain_log_queue)

    # ----------------------------------------------------------------- style
    def _build_style(self):
        self.configure(bg="#252526")
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        bg, fg, acc = "#252526", "#e0e0e0", "#0e639c"
        style.configure(".", background=bg, foreground=fg, fieldbackground="#3c3c3c")
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("Header.TLabel", font=("Segoe UI Semibold", 11), foreground="#4ec9b0")
        style.configure("TCheckbutton", background=bg, foreground=fg)
        style.map("TCheckbutton", background=[("active", bg)])
        style.configure("TRadiobutton", background=bg, foreground=fg)
        style.map("TRadiobutton", background=[("active", bg)])
        style.configure("TButton", background="#3c3c3c", foreground=fg, padding=5)
        style.map("TButton", background=[("active", "#505050")])
        style.configure("Accent.TButton", background=acc, foreground="white",
                        font=("Segoe UI Semibold", 11), padding=8)
        style.map("Accent.TButton", background=[("active", "#1177bb"), ("disabled", "#3c3c3c")])
        style.configure("TEntry", foreground=fg)
        style.configure("Horizontal.TProgressbar", background=acc)

    # --------------------------------------------------------------- widgets
    def _build_widgets(self):
        pad = {"padx": 10, "pady": 4}
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)

        # --- Inputs -----------------------------------------------------
        ttk.Label(root, text="1.  Input files", style="Header.TLabel").grid(
            row=0, column=0, sticky="w", **pad)
        files = ttk.Frame(root)
        files.grid(row=1, column=0, sticky="ew", padx=10)
        files.columnconfigure(1, weight=1)

        self._file_row(files, 0, "Binary:", self.binary_var, self._browse_binary,
                       "The IL2CPP binary: GameAssembly.dll (PC) or libil2cpp.so (mobile).")
        self._file_row(files, 1, "Metadata:", self.metadata_var, self._browse_metadata,
                       "global-metadata.dat (usually in <game>_Data/il2cpp_data/Metadata/).")
        self._file_row(files, 2, "Output:", self.output_var, self._browse_output,
                       "Folder where dump.cs, il2cpp.h, script.json, DummyDll\\ are written.",
                       is_dir=True)

        auto = ttk.Button(files, text="\U0001F50D  Auto-detect from game folder…",
                          command=self._auto_detect)
        auto.grid(row=3, column=1, columnspan=2, sticky="w", pady=(6, 2))
        ToolTip(auto, "Pick a game folder and the binary + metadata are found automatically.")

        # --- Architecture ----------------------------------------------
        ttk.Label(root, text="2.  Dumper architecture", style="Header.TLabel").grid(
            row=2, column=0, sticky="w", **pad)
        arch = ttk.Frame(root)
        arch.grid(row=3, column=0, sticky="w", padx=10)
        ttk.Radiobutton(arch, text="x64  (Il2CppDumper.exe)", value="x64",
                        variable=self.arch_var).pack(side="left", padx=(0, 16))
        ttk.Radiobutton(arch, text="x86  (Il2CppDumper-x86.exe)", value="x86",
                        variable=self.arch_var).pack(side="left")

        # --- Options ----------------------------------------------------
        ttk.Label(root, text="3.  Dump options  (config.json)", style="Header.TLabel").grid(
            row=4, column=0, sticky="w", **pad)
        opts = ttk.Frame(root)
        opts.grid(row=5, column=0, sticky="ew", padx=10)
        for i in range(3):
            opts.columnconfigure(i, weight=1)
        for idx, (key, label, tip) in enumerate(BOOL_OPTIONS):
            cb = ttk.Checkbutton(opts, text=label, variable=self.bool_vars[key])
            cb.grid(row=idx // 3, column=idx % 3, sticky="w", padx=4, pady=2)
            ToolTip(cb, tip)

        forcerow = ttk.Frame(root)
        forcerow.grid(row=6, column=0, sticky="w", padx=10, pady=(2, 0))
        fc = ttk.Checkbutton(forcerow, text="Force IL2CPP version:",
                             variable=self.force_ver_enabled)
        fc.pack(side="left")
        ToolTip(fc, "Override auto-detection. Only needed for obfuscated / unusual builds.")
        ttk.Entry(forcerow, textvariable=self.force_ver_value, width=6).pack(side="left", padx=6)
        ttk.Button(forcerow, text="Reset options", command=self._reset_options).pack(
            side="left", padx=16)

        # --- Actions ----------------------------------------------------
        actions = ttk.Frame(root)
        actions.grid(row=7, column=0, sticky="ew", padx=10, pady=(12, 4))
        self.dump_btn = ttk.Button(actions, text="▶  DUMP", style="Accent.TButton",
                                   command=self._start_dump)
        self.dump_btn.pack(side="left")
        ttk.Button(actions, text="Generate Ghidra header",
                   command=self._generate_ghidra_header).pack(side="left", padx=8)
        ttk.Button(actions, text="Open output folder",
                   command=self._open_output).pack(side="left")

        self.progress = ttk.Progressbar(root, mode="indeterminate")
        self.progress.grid(row=8, column=0, sticky="ew", padx=10, pady=(4, 6))

        # --- Log --------------------------------------------------------
        ttk.Label(root, text="Output log", style="Header.TLabel").grid(
            row=9, column=0, sticky="w", padx=10)
        logframe = ttk.Frame(root)
        logframe.grid(row=10, column=0, sticky="nsew", padx=10, pady=(2, 4))
        root.rowconfigure(10, weight=1)
        logframe.columnconfigure(0, weight=1)
        logframe.rowconfigure(0, weight=1)
        self.log = tk.Text(logframe, height=10, bg="#1e1e1e", fg="#d4d4d4",
                           insertbackground="#d4d4d4", relief="flat", wrap="word",
                           font=("Consolas", 9))
        self.log.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(logframe, command=self.log.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scroll.set, state="disabled")
        self.log.tag_config("err", foreground="#f48771")
        self.log.tag_config("ok", foreground="#4ec9b0")
        self.log.tag_config("info", foreground="#569cd6")

        # --- Status bar -------------------------------------------------
        status = ttk.Frame(self)
        status.pack(fill="x", side="bottom")
        ttk.Label(status, textvariable=self.status_var, anchor="w",
                  background="#007acc", foreground="white", padding=(8, 3)).pack(fill="x")

    def _file_row(self, parent, row, label, var, command, tip, is_dir=False):
        ttk.Label(parent, text=label, width=10).grid(row=row, column=0, sticky="w", pady=3)
        entry = ttk.Entry(parent, textvariable=var)
        entry.grid(row=row, column=1, sticky="ew", padx=(0, 6))
        ToolTip(entry, tip)
        ttk.Button(parent, text="Browse…", command=command, width=10).grid(
            row=row, column=2)

    # ------------------------------------------------------------- browsing
    def _browse_binary(self):
        path = filedialog.askopenfilename(
            title="Select the IL2CPP binary",
            filetypes=[("IL2CPP binary", "GameAssembly.dll libil2cpp.so"),
                       ("Windows DLL", "*.dll"), ("Shared object", "*.so"),
                       ("All files", "*.*")])
        if path:
            self.binary_var.set(os.path.normpath(path))

    def _browse_metadata(self):
        path = filedialog.askopenfilename(
            title="Select global-metadata.dat",
            filetypes=[("Metadata", "global-metadata.dat"),
                       ("DAT file", "*.dat"), ("All files", "*.*")])
        if path:
            self.metadata_var.set(os.path.normpath(path))

    def _browse_output(self):
        path = filedialog.askdirectory(title="Select output folder")
        if path:
            self.output_var.set(os.path.normpath(path))

    def _auto_detect(self):
        folder = filedialog.askdirectory(title="Select the game folder")
        if not folder:
            return
        self._set_status("Scanning game folder…")
        binary = metadata = None
        bin_names = ("gameassembly.dll", "libil2cpp.so")
        for dirpath, _dirs, names in os.walk(folder):
            for name in names:
                low = name.lower()
                full = os.path.join(dirpath, name)
                if metadata is None and low == "global-metadata.dat":
                    metadata = full
                if low in bin_names:
                    # Prefer arm64 over older ABIs for .so files.
                    if binary is None or "arm64" in dirpath.lower():
                        binary = full
            if binary and metadata:
                break
        if binary:
            self.binary_var.set(os.path.normpath(binary))
            if binary.lower().endswith(".so"):
                self.arch_var.set("x64")
        if metadata:
            self.metadata_var.set(os.path.normpath(metadata))
        if binary and metadata:
            self._set_status("Found both files.")
            self._log("Auto-detect: found binary + metadata.\n", "ok")
        else:
            missing = ", ".join(x for x, ok in
                                (("binary", binary), ("global-metadata.dat", metadata)) if not ok)
            self._set_status(f"Auto-detect could not find: {missing}")
            messagebox.showwarning(
                "Auto-detect",
                f"Could not find: {missing}\n\nSelect the file(s) manually with Browse.")

    # ------------------------------------------------------------- config IO
    def _load_config(self):
        cfg = dict(DEFAULT_CONFIG)
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    cfg.update(json.load(f))
            except (OSError, ValueError) as exc:
                self._log(f"Could not read config.json ({exc}); using defaults.\n", "err")
        for key, var in self.bool_vars.items():
            var.set(bool(cfg.get(key, DEFAULT_CONFIG[key])))
        self.force_ver_enabled.set(bool(cfg.get("ForceIl2CppVersion", False)))
        self.force_ver_value.set(str(cfg.get("ForceVersion", 16)))

    def _collect_config(self):
        cfg = dict(DEFAULT_CONFIG)
        for key, var in self.bool_vars.items():
            cfg[key] = bool(var.get())
        cfg["ForceIl2CppVersion"] = bool(self.force_ver_enabled.get())
        try:
            cfg["ForceVersion"] = int(self.force_ver_value.get())
        except ValueError:
            cfg["ForceVersion"] = DEFAULT_CONFIG["ForceVersion"]
        # The GUI captures output itself, so never block waiting for a keypress.
        cfg["RequireAnyKey"] = False
        return cfg

    def _save_config(self):
        cfg = self._collect_config()
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        return cfg

    def _reset_options(self):
        for key, var in self.bool_vars.items():
            var.set(DEFAULT_CONFIG[key])
        self.force_ver_enabled.set(DEFAULT_CONFIG["ForceIl2CppVersion"])
        self.force_ver_value.set(str(DEFAULT_CONFIG["ForceVersion"]))
        self._set_status("Options reset to defaults.")

    # ------------------------------------------------------------- dump run
    def _start_dump(self):
        if self.worker and self.worker.is_alive():
            return
        binary = self.binary_var.get().strip()
        metadata = self.metadata_var.get().strip()
        output = self.output_var.get().strip() or DEFAULT_OUTPUT
        exe = EXE_X64 if self.arch_var.get() == "x64" else EXE_X86

        if not os.path.isfile(binary):
            messagebox.showerror("Missing binary", "Select a valid IL2CPP binary file.")
            return
        if not os.path.isfile(metadata):
            messagebox.showerror("Missing metadata", "Select a valid global-metadata.dat file.")
            return
        if not os.path.isfile(exe):
            messagebox.showerror("Missing dumper",
                                 f"{os.path.basename(exe)} was not found next to this GUI.")
            return
        try:
            os.makedirs(output, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Output folder", f"Cannot create output folder:\n{exc}")
            return

        try:
            self._save_config()
        except OSError as exc:
            messagebox.showerror("config.json", f"Cannot write config.json:\n{exc}")
            return

        self._clear_log()
        self._log(f"$ {os.path.basename(exe)}\n    \"{binary}\"\n    \"{metadata}\"\n"
                  f"    \"{output}\"\n\n", "info")
        self.dump_btn.config(state="disabled")
        self.progress.start(12)
        self._set_status("Dumping…")
        self.worker = threading.Thread(
            target=self._run_dumper, args=(exe, binary, metadata, output), daemon=True)
        self.worker.start()

    def _run_dumper(self, exe, binary, metadata, output):
        try:
            proc = subprocess.Popen(
                [exe, binary, metadata, output],
                cwd=BASE_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
                creationflags=CREATE_NO_WINDOW)
            for line in proc.stdout:
                self.log_queue.put(("line", line))
            code = proc.wait()
            self.log_queue.put(("done", code))
        except Exception as exc:  # noqa: BLE001 - surface any launch error to the UI
            self.log_queue.put(("line", f"\nERROR: {exc}\n"))
            self.log_queue.put(("done", -1))

    # ---------------------------------------------------------- log plumbing
    def _drain_log_queue(self):
        try:
            while True:
                kind, payload = self.log_queue.get_nowait()
                if kind == "line":
                    tag = "err" if ("error" in payload.lower() or "exception" in payload.lower()) else None
                    self._log(payload, tag)
                elif kind == "done":
                    self._finish_dump(payload)
        except queue.Empty:
            pass
        self.after(100, self._drain_log_queue)

    def _finish_dump(self, code):
        self.progress.stop()
        self.dump_btn.config(state="normal")
        if code == 0:
            self._log("\nDone!\n", "ok")
            self._log(NEXT_STEPS, "info")
            self._set_status("Dump complete.")
        else:
            self._log(f"\nDumper exited with code {code}.\n", "err")
            self._set_status(f"Failed (exit {code}). See log above.")

    def _log(self, text, tag=None):
        self.log.configure(state="normal")
        self.log.insert("end", text, tag or ())
        self.log.see("end")
        self.log.configure(state="disabled")

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _set_status(self, text):
        self.status_var.set(text)

    # ---------------------------------------------------- post-processing
    def _generate_ghidra_header(self):
        """Bake in il2cpp_header_to_ghidra.py: prepend typedefs + fix base classes."""
        out = self.output_var.get().strip() or DEFAULT_OUTPUT
        src = os.path.join(out, "il2cpp.h")
        if not os.path.isfile(src):
            messagebox.showerror(
                "il2cpp.h not found",
                f"Expected:\n{src}\n\nRun a dump first with 'Struct headers' enabled.")
            return
        header = (
            "typedef unsigned __int8 uint8_t;\n"
            "typedef unsigned __int16 uint16_t;\n"
            "typedef unsigned __int32 uint32_t;\n"
            "typedef unsigned __int64 uint64_t;\n"
            "typedef __int8 int8_t;\n"
            "typedef __int16 int16_t;\n"
            "typedef __int32 int32_t;\n"
            "typedef __int64 int64_t;\n"
            "typedef __int64 intptr_t;\n"
            "typedef __int64 uintptr_t;\n"
            "typedef unsigned __int64 size_t;\n"
            "typedef _Bool bool;\n"
        )
        try:
            with open(src, "r", encoding="utf-8") as f:
                data = f.read()
            fixed = re.sub(r": (\w+) {", r"{\n \1 super;", data)
            dst = os.path.join(out, "il2cpp_ghidra.h")
            with open(dst, "w", encoding="utf-8") as f:
                f.write(header)
                f.write(fixed)
        except OSError as exc:
            messagebox.showerror("Error", f"Could not write il2cpp_ghidra.h:\n{exc}")
            return
        self._log(f"Generated {dst}\n", "ok")
        self._set_status("il2cpp_ghidra.h generated.")
        messagebox.showinfo(
            "Ghidra header ready",
            "il2cpp_ghidra.h created in the output folder.\n\n"
            "In Ghidra: File -> Parse C Source, add this file, then run "
            "ghidra_with_struct.py and pick script.json.")

    def _open_output(self):
        out = self.output_var.get().strip() or DEFAULT_OUTPUT
        if not os.path.isdir(out):
            messagebox.showinfo("Output folder", "The output folder does not exist yet.")
            return
        try:
            if os.name == "nt":
                os.startfile(out)  # noqa: S606 - opening a user-chosen folder
            else:
                subprocess.Popen(["xdg-open", out])
        except OSError as exc:
            messagebox.showerror("Open folder", str(exc))


def main():
    app = Il2CppDumperGUI()
    app.mainloop()


if __name__ == "__main__":
    main()

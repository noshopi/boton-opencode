#!/usr/bin/env python3
"""Instalador del plugin Orphan-Fixer (boton opencode) para OpenCode.

Copia los archivos del plugin a los directorios de plugins de OpenCode:
  - ~/.opencode/plugins          (app de escritorio / esta instalacion)
  - ~/.config/opencode/plugins   (CLI en Windows)

Modo grafico:   BotonOpencode-Installer.exe
Modo CLI:       BotonOpencode-Installer.exe --install [--target <dir>]
"""
import os
import shutil
import sys

APP_NAME = "Orphan-Fixer (boton opencode) para OpenCode"
FILES = ["orphan-fixer.tsx", "fix_orphans.py", "fix_orphans.exe"]


def resource(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def candidate_dirs():
    home = os.path.expanduser("~")
    candidates = [
        ("Escritorio / app instalada", os.path.join(home, ".opencode", "plugins")),
        ("CLI (config global)", os.path.join(home, ".config", "opencode", "plugins")),
        ("AppData", os.path.join(os.environ.get("APPDATA", ""), "opencode", "plugins")),
    ]
    out = []
    for label, d in candidates:
        if d and d not in [x[1] for x in out]:
            out.append((label, d))
    return out


def is_installed(target):
    return all(os.path.isfile(os.path.join(target, f)) for f in FILES)


def install(targets, log):
    total = 0
    for label, target in targets:
        try:
            os.makedirs(target, exist_ok=True)
        except OSError as ex:
            log.append("ERROR creando %s: %s" % (target, ex))
            continue
        for f in FILES:
            src = resource(f)
            if not os.path.isfile(src):
                log.append("AVISO: recurso faltante: %s" % f)
                continue
            try:
                shutil.copy2(src, os.path.join(target, f))
                total += 1
            except OSError as ex:
                log.append("ERROR copiando %s a %s: %s" % (f, target, ex))
        log.append("Instalado en: %s" % target)
    return total


def cli_install(argv):
    targets = []
    target_override = None
    for i, a in enumerate(argv):
        if a == "--target" and i + 1 < len(argv):
            target_override = argv[i + 1]
    if target_override:
        targets.append(("Seleccionado", os.path.abspath(target_override)))
    else:
        targets = candidate_dirs()
    log = []
    n = install(targets, log)
    for line in log:
        print(line)
    ok = n > 0
    print("OK: %d archivos copiados" % n if ok else "SIN ARCHIVOS COPIADOS")
    return 0 if ok else 1


def gui():
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Instalador - " + APP_NAME)
    root.geometry("640x520")
    root.minsize(560, 460)
    root.configure(bg="#202020")

    fg, fg_dim, accent, panel = "#e8e8e8", "#9a9a9a", "#4c9aff", "#2b2b2b"

    def style_widget(w, bg=panel, fg_=fg):
        try:
            w.configure(bg=bg, fg=fg_)
        except tk.TclError:
            pass

    header = tk.Frame(root, bg="#202020")
    header.pack(fill="x", padx=18, pady=(16, 4))
    tk.Label(header, text="🔍 " + APP_NAME, bg="#202020", fg=fg,
             font=("Segoe UI", 15, "bold")).pack(anchor="w")
    tk.Label(header,
             text=("Instala el plugin que repara sesiones de OpenCode bloqueadas tras "
                   "mover o renombrar carpetas de proyecto."),
             bg="#202020", fg=fg_dim, font=("Segoe UI", 9), justify="left",
             wraplength=590).pack(anchor="w", pady=(6, 0))

    targets = candidate_dirs()
    vars_ = {}
    panel = tk.Frame(root, bg="#2b2b2b")
    panel.pack(fill="x", padx=18, pady=12)
    tk.Label(panel, text="Directorio(s) de plugins de OpenCode:", bg=panel["bg"],
             fg=fg, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
    for label, d in targets:
        var = tk.BooleanVar(value=True)
        vars_[d] = var
        row = tk.Frame(panel, bg=panel["bg"])
        row.pack(fill="x", anchor="w", padx=12, pady=2)
        tk.Checkbutton(row, text=label, variable=var, bg=panel["bg"], fg=fg,
                       selectcolor="#1b1b1b", activebackground=panel["bg"],
                       activeforeground=fg, font=("Segoe UI", 9),
                       command=lambda d=d, var=var: None).pack(side="left")
        tk.Label(row, text=d, bg=panel["bg"], fg=fg_dim, font=("Consolas", 8)).pack(side="left", padx=(8, 0))

    def append_log(msg, color=fg):
        log_txt.configure(state="normal")
        log_txt.insert("end", msg + "\n")
        log_txt.tag_add("c", "end-%dc" % (len(msg) + 1), "end-1c")
        log_txt.tag_configure("c", foreground=color)
        log_txt.configure(state="disabled")
        log_txt.see("end")

    log_frame = tk.Frame(root, bg="#202020")
    log_frame.pack(fill="both", expand=True, padx=18, pady=(0, 10))
    log_txt = tk.Text(log_frame, bg="#181818", fg=fg, insertbackground=fg,
                      relief="flat", font=("Consolas", 9), height=10, state="disabled",
                      highlightthickness=1, highlightbackground="#3a3a3a")
    log_txt.pack(fill="both", expand=True)

    footer = tk.Frame(root, bg="#202020")
    footer.pack(fill="x", padx=18, pady=(0, 16))

    status = tk.Label(footer, text="Listo para instalar.", bg="#202020", fg=fg_dim,
                      font=("Segoe UI", 9))
    status.pack(side="left")

    def do_install():
        chosen = [t for t in targets if vars_[t[1]].get()]
        if not chosen:
            append_log("Selecciona al menos un directorio.", fg="#ff8080")
            return
        for _, t in chosen:
            if vars_[t].get():
                pass
        append_log("Instalando…")
        root.update()
        log = []
        n = install(chosen, log)
        for line in log:
            append_log(line)
        if n:
            append_log("")
            append_log("Instalación completada (%d archivos)." % n, fg="#7ee787")
            append_log("Reinicia OpenCode: la lupa 🔍 aparecerá abajo a la derecha "
                       "y podrás usarla con clic o con Ctrl+L.", fg="#7ee787")
            status.configure(text="Instalación completada.", fg="#7ee787")
        else:
            append_log("No se copió ningún archivo.", fg="#ff8080")
            status.configure(text="Falló la instalación.", fg="#ff8080")

    tk.Button(footer, text="Instalar", command=do_install, bg=accent, fg="#ffffff",
              activebackground="#3a7bd5", activeforeground="#ffffff",
              relief="flat", font=("Segoe UI", 10, "bold"), padx=22, pady=6,
              cursor="hand2").pack(side="right")

    root.mainloop()


def main():
    argv = sys.argv[1:]
    if "--install" in argv:
        sys.exit(cli_install(argv))
    gui()


if __name__ == "__main__":
    main()

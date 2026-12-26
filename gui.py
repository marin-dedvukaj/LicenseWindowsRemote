import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import ttk, messagebox, simpledialog
from DataMeng import LicenseStorage, COLUMNS
from tkinter import filedialog
from pathlib import Path
import base64
import re
import win32crypt
import json
from activation import startup_keys, activate_windows

CONFIG_FILE = Path("config.json")
DEFAULT_DB = {"host": "localhost", "port": 3306, "database": "licenses", "user": "", "password": ""}


def load_config():
    if not CONFIG_FILE.exists():
        return {}
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))


def save_config(cfg):
    temp = CONFIG_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    temp.replace(CONFIG_FILE)


def protect(password):
    if not password:
        return ""
    blob = win32crypt.CryptProtectData(password.encode(), None, None, None, None, 1)
    return base64.b64encode(blob).decode()


def connection_options(config):
    options = {**DEFAULT_DB, **config.get("mysql", {})}
    if options["password"]:
        blob = base64.b64decode(options["password"])
        options["password"] = win32crypt.CryptUnprotectData(blob, None, None, None, 1)[1].decode()
    return options


def apply_app_style(root):
    # Use "clam" so ttk colors actually apply (vista ignores many custom colors)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    # ----- Palette (similar to screenshot) -----
    BG        = "#f3f5f7"   # app background
    PANEL_BG  = "#ffffff"   # left/right panels
    BORDER    = "#c9cdd3"
    HEADER_BG = "#e7eaee"
    NAVY      = "#1f3b64"
    NAVY_HOV  = "#274a7c"
    TEXT      = "#1b1f24"
    MUTED     = "#6b7280"

    root.configure(bg=BG)

    # ---- Base ----
    style.configure(".", font=("Segoe UI", 10), background=BG, foreground=TEXT)
    style.configure("App.TFrame", background=BG)

    style.configure("Card.TFrame", background=PANEL_BG, borderwidth=0, relief="flat")
    style.configure("Card.TLabelframe", background=PANEL_BG, borderwidth=1, relief="solid")
    style.configure("Card.TLabelframe.Label", background=PANEL_BG, foreground=TEXT, font=("Segoe UI", 10, "bold"))

    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 15, "bold"))
    style.configure("Section.TLabel", background=PANEL_BG, foreground=TEXT, font=("Segoe UI", 10, "bold"))
    style.configure("Muted.TLabel", background=PANEL_BG, foreground=MUTED, font=("Segoe UI", 9))

    # ---- Inputs ----
    style.configure("TEntry", padding=(8, 6), relief="solid", borderwidth=1)
    style.map("TEntry", fieldbackground=[("!disabled", "#ffffff"), ("disabled", "#f2f4f7")])

    style.configure("TCombobox", padding=(6, 4))
    style.map("TCombobox", fieldbackground=[("readonly", "#ffffff")])

    # ---- Buttons ----
    style.configure(
        "Primary.TButton",
        background=NAVY,
        foreground="white",
        padding=(14, 10),
        borderwidth=1,
        relief="solid",
        focusthickness=0,
        focuscolor=NAVY
    )
    style.map(
        "Primary.TButton",
        background=[("active", NAVY_HOV), ("pressed", NAVY_HOV), ("disabled", "#9aa7bd")],
        foreground=[("disabled", "#eef2f7")]
    )

    style.configure(
        "Secondary.TButton",
        background="#ffffff",
        foreground=TEXT,
        padding=(14, 10),
        borderwidth=1,
        relief="solid"
    )

    style.configure("Danger.Secondary.TButton", foreground="#ac3037")
    style.map("Danger.Secondary.TButton", background=[("active", "#fff1f0")])
    style.configure("PanelTitle.TLabel", background=PANEL_BG, foreground=NAVY,
                    font=("Segoe UI", 13, "bold"))
    style.map("Secondary.TButton", foreground=[("disabled", "#8893a3")],
              background=[("active", "#eef3fa")])

    # ---- Treeview ----
    style.configure(
        "App.Treeview",
        background="#ffffff",
        fieldbackground="#ffffff",
        foreground=TEXT,
        rowheight=32,
        bordercolor=BORDER,
        borderwidth=1,
        relief="solid"
    )
    style.configure(
        "App.Treeview.Heading",
        background=HEADER_BG,
        padding=(6, 8),
        foreground=TEXT,
        font=("Segoe UI", 10, "bold"),
        relief="solid",
        borderwidth=1
    )
    style.map("App.Treeview.Heading", background=[("active", "#dfe3ea")])

    # Save colors on root for use elsewhere (dialogs / tk.Text)
    root._app_colors = dict(BG=BG, PANEL_BG=PANEL_BG, BORDER=BORDER, HEADER_BG=HEADER_BG,
                            NAVY=NAVY, NAVY_HOV=NAVY_HOV, TEXT=TEXT, MUTED=MUTED)

class AddLicensesDialog(tk.Toplevel):
    def __init__(self, parent, on_submit):
        super().__init__(parent)
        self.title("Add Licenses")
        self.geometry("520x360")
        self.transient(parent)
        self.grab_set()

        # apply same ttk styles
        apply_app_style(parent.winfo_toplevel())
        colors = parent.winfo_toplevel()._app_colors

        self.configure(bg=colors["BG"])

        self.on_submit = on_submit

        container = ttk.Frame(self, style="Card.TFrame", padding=12)
        container.pack(fill="both", expand=True, padx=12, pady=12)

        ttk.Label(container, text="Paste licenses (one per line):", style="Section.TLabel").pack(anchor="w", pady=(0, 8))

        self.text = tk.Text(container, wrap="word", height=12, bg="#ffffff", fg=colors["TEXT"], relief="solid", bd=1)
        self.text.pack(fill="both", expand=True)

        row = ttk.Frame(container, style="Card.TFrame")
        row.pack(fill="x", pady=(10, 0))

        ttk.Button(row, text="Cancel", style="Secondary.TButton", command=self.destroy).pack(side="right")
        ttk.Button(row, text="Add", style="Primary.TButton", command=self._submit).pack(side="right", padx=(0, 10))

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.text.focus_set()


    def _submit(self):
        raw = self.text.get("1.0", "end").strip()
        licenses = [line.strip() for line in raw.splitlines() if line.strip()]
        if not licenses:
            messagebox.showwarning("Missing", "Please paste at least one license.")
            return
        if self.on_submit(licenses) is not False:
            self.destroy()


class LicenseLoggerGUI:
    def __init__(self, root, storage: LicenseStorage, config: dict):
        self.root = root
        self.storage = storage
        self.config = config
        self.visible_rows = []
        self.activation_worker = ThreadPoolExecutor(max_workers=1)
        self.busy = False
        self.startup = self.activation_worker.submit(startup_keys)

        self.root.title("License Logger")
        self.root.geometry("1300x720")
        self.root.minsize(960, 590)

        self.project_var = tk.StringVar(value="")
        self.next_license_var = tk.StringVar(value="")

        self._build_ui()
        self._show_projects([])
        self.root.after_idle(self.connect_saved)
        self.show_startup_keys()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def on_close(self):
        if self.busy:
            return
        self.activation_worker.shutdown(wait=False, cancel_futures=True)
        try:
            if self.storage:
                save_config(self.config)
        except OSError as exc:
            messagebox.showerror("Settings", str(exc))
        self.root.destroy()

    def connect_saved(self):
        if self.config.get("mysql", {}).get("user"):
            try:
                self.connect(connection_options(self.config), False)
                return
            except Exception as exc:
                messagebox.showerror("Database connection failed", str(exc))
        self.open_settings()

    def connect(self, options, persist, reuse_password=False):
        if reuse_password:
            saved = self.config["mysql"]
            if any(options[k] != saved[k] for k in ("host", "port", "user")):
                raise ValueError("Enter a password for the new server or username.")
            options = {**options, "password": connection_options(self.config)["password"]}
        storage = LicenseStorage(options)
        storage.initialize()
        projects = storage.listProjects()
        if persist:
            encrypted = saved["password"] if reuse_password else protect(options["password"])
            updated = {**self.config, "mysql": {**options, "password": encrypted}}
            save_config(updated)
            self.config = updated
        self.storage = storage
        self._show_projects(projects)
        self.refresh_table()

    def _build_ui(self):
        apply_app_style(self.root)

        header = ttk.Frame(self.root, style="App.TFrame", padding=(14, 10))
        header.pack(side="top", fill="x")

        ttk.Label(header, text="License Logger", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Settings", style="Secondary.TButton", command=self.open_settings).pack(side="right")
        self.activation_label = ttk.Label(header, text="", style="Muted.TLabel")
        self.activation_label.pack(side="right", padx=12)

        main = ttk.Frame(self.root, style="App.TFrame", padding=(16, 0, 16, 16))
        main.pack(fill="both", expand=True)

        # ---- LEFT CARD ----
        left = ttk.Frame(main, style="Card.TFrame", padding=18, width=330)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)

        # ---- RIGHT CARD (table area) ----
        right = ttk.Frame(main, style="Card.TFrame", padding=10)
        right.pack(side="right", fill="both", expand=True)

        # Project
        ttk.Label(left, text="Project", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        self.project_cb = ttk.Combobox(left, state="readonly", values=[], textvariable=self.project_var)
        self.project_cb.pack(fill="x")
        self.project_cb.bind("<<ComboboxSelected>>", lambda e: self._on_project_changed())

        self.editor_btn = ttk.Button(left, text="Project Editor", style="Secondary.TButton",
                                     command=self.open_project_editor)
        self.editor_btn.pack(fill="x", pady=(10, 0))
        ttk.Separator(left).pack(fill="x", pady=(24, 4))

        # Next unused license (readonly)
        ttk.Label(left, text="Next Unused License", style="Section.TLabel").pack(anchor="w", pady=(18, 6))
        self.next_license_entry = ttk.Entry(left, textvariable=self.next_license_var, state="readonly")
        self.next_license_entry.pack(fill="x")

        self.activate_btn = ttk.Button(left, text="Activate", style="Primary.TButton",
                                       command=self.activate)
        self.activate_btn.pack(fill="x", pady=(18, 0))

        ttk.Separator(left).pack(fill="x", pady=22)
        self.add_licenses_btn = ttk.Button(left, text="Add Licenses", style="Primary.TButton",
                                           command=self.add_licenses)
        self.add_licenses_btn.pack(fill="x")

        toolbar = ttk.Frame(right, style="Card.TFrame")
        toolbar.pack(fill="x", pady=(0, 10))
        self.table_title = ttk.Label(toolbar, text="Licenses", style="PanelTitle.TLabel")
        self.table_title.pack(side="left", padx=6)
        self.refresh_btn = ttk.Button(toolbar, text="Refresh", style="Secondary.TButton",
                                      command=self.refresh_table)
        self.edit_btn = ttk.Button(toolbar, text="Edit License", style="Secondary.TButton",
                                   command=self.edit_selection)
        self.delete_btn = ttk.Button(toolbar, text="Delete License", style="Danger.Secondary.TButton",
                                     command=self.delete_selected)
        for button in (self.delete_btn, self.edit_btn, self.refresh_btn):
            button.pack(side="right", padx=(6, 0))

        # ---- TABLE ----
        self.tree = ttk.Treeview(right, columns=COLUMNS, show="headings", selectmode="extended", style="App.Treeview")
        self.tree.tag_configure("expired", background="#ffd6d6")
        self.tree.tag_configure("unused", background="#dff5df")
        self.tree.tag_configure("used", background="#fff3c4")

        headings = {"SerialNumber": "Serial Number", "DateTime": "Date & Time"}
        for col, width in zip(COLUMNS, (56, 310, 180, 176, 100)):
            self.tree.heading(col, text=headings.get(col, col))
            self.tree.column(col, width=width, minwidth=width, stretch=col != "ID",
                             anchor="w" if col == "License" else "center")

        hsb = ttk.Scrollbar(right, orient="horizontal", command=self.tree.xview)
        self.tree.configure(xscrollcommand=hsb.set)
        hsb.pack(side="bottom", fill="x")
        vsb = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        vsb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)


    # ---------- Project loading / enabling ----------
    def _load_projects(self):
        try:
            self._show_projects(self.storage.listProjects())
        except Exception as exc:
            messagebox.showerror("Database error", str(exc))

    def _show_projects(self, projects):
        if not projects:
            self.project_cb["values"] = ["No projects"]
            self.project_var.set("No projects")
            self.project_cb.configure(state="disabled")


            self._set_project_actions_enabled(False)
            self._set_next_unused_display(None)
            return

        self.project_cb.configure(state="readonly")
        self.project_cb["values"] = projects


        last = (self.config.get("last_project") or "").strip()
        if last and last in projects:
            self.project_var.set(last)
        else:
            if self.project_var.get() not in projects:
                self.project_var.set(projects[0])

        self._set_project_actions_enabled(True)


    def _set_project_actions_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.add_licenses_btn.configure(state=state)
        self.activate_btn.configure(state=state)
        self.refresh_btn.configure(state=state)
        self.edit_btn.configure(state=state)
        self.delete_btn.configure(state=state)

    def _on_project_changed(self):
        if self.project_var.get() == "No projects":
            return

        self.config["last_project"] = self.project_var.get().strip()
        save_config(self.config)

        self.refresh_table()

    # ---------- Next unused ----------
    def _set_next_unused_display(self, text: str | None):
        self.activate_btn.configure(state="normal" if text and not self.busy else "disabled")
        self.next_license_var.set(text if text else "No unused licenses")

    def _get_next_unused_row(self, rows=None):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            return None
        if rows is None:
            rows = self.visible_rows
        for r in rows:
            if str(r.get("Status", "")).strip().lower() == "unused":
                return r
        return None

    def _update_next_unused_license(self, rows=None):
        row = self._get_next_unused_row(rows)
        if not row:
            self._set_next_unused_display(None)
        else:
            self._set_next_unused_display(str(row.get("License", "")).strip() or "(empty)")

    def show_startup_keys(self):
        if not self.startup.done():
            self.root.after(250, self.show_startup_keys)
            return
        try:
            keys = ", ".join(self.startup.result()) or "none"
        except RuntimeError:
            keys = "unavailable"
        self.activation_label.configure(text=f"Windows at startup: {keys}")

    def activate(self):
        row = self._get_next_unused_row()
        if self.busy or not row:
            return
        storage = self.storage
        project = self.project_var.get().strip()
        number, key = row["ID"], row["License"]
        self.busy = True
        self.activate_btn.configure(state="disabled", text="Activating...")
        self.root.attributes("-disabled", True)

        def run():
            try:
                serial = storage.getSerialNumber()
            except Exception as exc:
                raise RuntimeError("Could not read the BIOS serial. Activation was not started.") from exc
            if not serial:
                raise RuntimeError("Missing BIOS serial. Activation was not started.")
            return storage.activate_next(project, number, key, serial, activate_windows)

        future = self.activation_worker.submit(run)

        def finish():
            if not future.done():
                self.root.after(250, finish)
                return
            self.root.attributes("-disabled", False)
            self.busy = False
            self.activate_btn.configure(text="Activate")
            try:
                status = future.result()
            except Exception as exc:
                messagebox.showerror("Activation incomplete", f"{project} / ID {number}\n\n{exc}", parent=self.root)
            else:
                result = ("Windows activated. License marked Used." if status == "Used"
                          else "Windows blocked the key (0xC004C003). License marked Expired.")
                messagebox.showinfo("Activation result", f"{project} / ID {number}\n{result}", parent=self.root)
            self.refresh_table()

        finish()

    # ---------- Settings ----------
    def open_settings(self):
        top = tk.Toplevel(self.root)
        top.title("Settings")
        top.transient(self.root)
        top.grab_set()
        pane = ttk.Frame(top, padding=18)
        pane.pack(fill="both", expand=True)
        pane.columnconfigure(1, weight=1)
        ttk.Label(pane, text="MySQL / MariaDB", font=("Segoe UI", 13, "bold")).grid(
            row=0, columnspan=2, sticky="w", pady=(0, 12))
        options = {**DEFAULT_DB, **self.config.get("mysql", {})}
        has_password = bool(options["password"])
        replace_password = tk.BooleanVar(top, value=not has_password)
        entries = {}
        for index, (key, label) in enumerate([
            ("host", "Server address"), ("port", "Port"), ("database", "Database"),
            ("user", "Username"), ("password", "Password")
        ], 1):
            ttk.Label(pane, text=label).grid(row=index, column=0, sticky="w", padx=(0, 16))
            entry = ttk.Entry(pane, width=36, show="*" if key == "password" else "")
            if key != "password":
                entry.insert(0, str(options[key]))
            entry.grid(row=index, column=1, sticky="ew", pady=5)
            entries[key] = entry

        if has_password:
            def toggle_password():
                field = entries["password"]
                field.configure(state="normal")
                field.delete(0, "end")
                if replace_password.get():
                    field.focus_set()
                else:
                    field.insert(0, "********")
                    field.configure(state="disabled")

            toggle_password()
            ttk.Checkbutton(pane, text="Replace saved password", variable=replace_password,
                            command=toggle_password).grid(row=6, column=1, sticky="w")

        def apply():
            values = {k: e.get() if k == "password" else e.get().strip() for k, e in entries.items()}
            try:
                if not all(values[k] for k in ("host", "database", "user")):
                    raise ValueError("Enter a server address, database and username.")
                if not values["port"].isdecimal() or not 1 <= int(values["port"]) <= 65535:
                    raise ValueError("Use a port between 1 and 65535.")
                values["port"] = int(values["port"])
                self.connect(values, True, reuse_password=not replace_password.get())
            except Exception as exc:
                messagebox.showerror("Could not save connection", str(exc), parent=top)
                return
            top.destroy()

        ttk.Label(pane, text="Use an existing database. Missing tables will be created.").grid(
            row=7, columnspan=2, sticky="w", pady=10)
        buttons = ttk.Frame(pane)
        buttons.grid(row=8, columnspan=2, sticky="ew")
        ttk.Button(buttons, text="Save and connect", command=apply).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=top.destroy).pack(side="right", padx=6)

    def export_project(self):
        project = self.project_var.get()
        if not self.storage or not project or project == "No projects":
            return
        filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", project).rstrip(". ")
        if not filename or re.match(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", filename):
            filename = "Project_" + filename
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export Project", initialfile=filename + ".csv",
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")], confirmoverwrite=True)
        if not path:
            return
        if Path(path).suffix.lower() != ".csv":
            messagebox.showerror("Export Project", "Choose a filename ending in .csv.")
            return
        try:
            count = self.storage.export_csv(project, path)
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))
            return
        messagebox.showinfo("Export Project", f"Exported {count} licenses to\n{path}")

    def import_csv(self, parent):
        paths = filedialog.askopenfilenames(parent=parent, initialdir=self.config.get("folder_path", "Licenses"),
                                            filetypes=[("License projects", "*.csv")])
        if not paths:
            return
        count = 0
        errors = []
        for path in paths:
            try:
                count += self.storage.import_csv(path)
            except Exception as exc:
                errors.append(f"{Path(path).name}: {exc}")
        self._load_projects()
        self.refresh_table()
        report = messagebox.showwarning if errors else messagebox.showinfo
        report("CSV import", "\n".join([f"Imported {count} licenses.", *errors]), parent=parent)

    def open_project_editor(self):
        top = tk.Toplevel(self.root)
        top.withdraw()
        top.title("Project Editor")
        top.transient(self.root)
        top.resizable(False, False)
        pane = ttk.Frame(top, style="Card.TFrame", padding=22)
        pane.pack(fill="both", expand=True)
        pane.columnconfigure((0, 1), weight=1, uniform="actions")
        ttk.Label(pane, text="Project Editor", style="PanelTitle.TLabel").grid(
            row=0, columnspan=2, sticky="w", pady=(0, 16))
        prompt = "Selected project" if self.storage else "Connect to a database in Settings first."
        ttk.Label(pane, text=prompt, style="Section.TLabel").grid(
            row=1, columnspan=2, sticky="w", pady=(0, 6))
        has_project = bool(self.storage and self.project_var.get() not in ("", "No projects"))
        selector = ttk.Combobox(pane, values=self.project_cb["values"], textvariable=self.project_var,
                                state="readonly" if has_project else "disabled", width=42)
        selector.grid(row=2, columnspan=2, sticky="ew", pady=(0, 12))
        selector.bind("<<ComboboxSelected>>", lambda event: self._on_project_changed())

        def run(action):
            top.destroy()
            action()

        actions = [
            ("Create Project", self.create_project, bool(self.storage)),
            ("Edit Project", self.edit_project, has_project),
            ("Import Project", lambda: self.import_csv(self.root), bool(self.storage)),
            ("Export Project", self.export_project, has_project),
        ]
        for index, (label, action, enabled) in enumerate(actions):
            button = ttk.Button(pane, text=label, command=lambda fn=action: run(fn),
                                style="Primary.TButton" if index == 0 else "Secondary.TButton",
                                state="normal" if enabled else "disabled")
            button.grid(row=3 + index // 2, column=index % 2, sticky="ew",
                        padx=(6, 0) if index % 2 else (0, 6), pady=5)
        ttk.Separator(pane).grid(row=5, columnspan=2, sticky="ew", pady=16)
        ttk.Button(pane, text="Exit Application", style="Danger.Secondary.TButton",
                   command=self.on_close).grid(row=6, column=0, sticky="w")
        close = ttk.Button(pane, text="Close", command=top.destroy, style="Secondary.TButton")
        close.grid(row=6, column=1, sticky="e")
        top.bind("<Escape>", lambda event: top.destroy())
        top.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - top.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - top.winfo_reqheight()) // 2
        top.geometry(f"+{max(0, x)}+{max(0, y)}")
        top.deiconify()
        top.grab_set()
        close.focus_set()

    # ---------- Create Project ----------
    def create_project(self):
        name = simpledialog.askstring("Create Project", "Project name:", parent=self.root)
        if not name:
            return
        name = name.strip()

        try:
            self.storage.newProject(name)
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        self._load_projects()

        if name in list(self.project_cb["values"]):
            self.project_var.set(name)
            self.config["last_project"] = name
            save_config(self.config)

        self.refresh_table()


    def edit_project(self):
        project = self.project_var.get()
        if not project or project == "No projects":
            return
        top = tk.Toplevel(self.root)
        top.title("Edit Project")
        top.transient(self.root)
        top.grab_set()
        pane = ttk.Frame(top, padding=18)
        pane.pack(fill="both", expand=True)
        ttk.Label(pane, text="Project name").pack(anchor="w")
        entry = ttk.Entry(pane, width=48)
        entry.insert(0, project)
        entry.pack(fill="x", pady=(6, 18))
        entry.selection_range(0, "end")
        entry.focus_set()

        def apply_change(delete=False):
            name = entry.get().strip()
            if delete and not messagebox.askyesno(
                "Delete Project",
                f'Permanently delete "{project}" and all its licenses?\n\nThis cannot be undone.',
                parent=top, icon="warning", default="no"
            ):
                return
            try:
                if delete:
                    self.storage.deleteProject(project)
                else:
                    self.storage.renameProject(project, name)
            except Exception as exc:
                messagebox.showerror("Edit Project", str(exc), parent=top)
                return
            top.destroy()
            self.config["last_project"] = "" if delete else name
            self._show_projects([])
            self._load_projects()
            self.refresh_table()
            if self.project_var.get() != "No projects":
                self.config["last_project"] = self.project_var.get()
            try:
                save_config(self.config)
            except OSError as exc:
                messagebox.showwarning("Could not save project selection", str(exc))

        buttons = ttk.Frame(pane)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Delete Project", command=lambda: apply_change(True)).pack(side="left")
        ttk.Button(buttons, text="Save", command=apply_change).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=top.destroy).pack(side="right", padx=8)
        top.bind("<Escape>", lambda event: top.destroy())

    # ---------- Add Licenses ----------
    def add_licenses(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            messagebox.showwarning("Missing", "Please create/select a project first.")
            return

        def on_submit(licenses):
            try:
                added = self.storage.AddLicenses(project, licenses)
            except Exception as exc:
                messagebox.showerror("Import failed", str(exc))
                self.refresh_table()
                return False

            messagebox.showinfo("Done", f"Added {added} license(s).")
            self.refresh_table()

        AddLicensesDialog(self.root, on_submit)

    # ---------- Table ----------
    def refresh_table(self):
        self.visible_rows = []
        self.table_title.configure(text="Licenses")
        for item in self.tree.get_children():
            self.tree.delete(item)

        project = self.project_var.get().strip()
        if not project or project == "No projects":
            self._set_next_unused_display(None)
            return

        try:
            rows = self.storage.fetchAllLicenses(project) or []
        except Exception as exc:
            messagebox.showerror("Database error", str(exc))
            rows = []
        self.visible_rows = rows
        self.table_title.configure(text=f"Licenses ({len(rows)})")

        for r in rows:
            status = str(r.get("Status", "")).strip().lower()

            if status == "expired":
                tag = ("expired",)
            elif status == "unused":
                tag = ("unused",)
            elif status == "used":
                tag = ("used",)
            else:
                tag = ()

            self.tree.insert("", "end", values=[r.get(c, "") for c in COLUMNS], tags=tag)


        self._update_next_unused_license(rows)

    # ---------- Edit/Delete (optional) ----------
    def edit_selection(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            return

        selected = self.tree.selection()
        if len(selected) != 1:
            messagebox.showinfo("Edit License", "Please select exactly ONE row to edit.")
            return

        values = self.tree.item(selected[0], "values")
        license_id = values[0]

        old_license = values[1]
        old_serial = values[2]
        old_status = values[4]

        def on_submit(new_license, new_serial, new_status):
            try:
                self.storage.editLicense(project, license_id, {
                    "License": new_license,
                    "SerialNumber": new_serial,
                    "Status": new_status
                })
            except Exception as e:
                messagebox.showerror("Error", str(e))
                return
            self.refresh_table()

        EditLicenseDialog(
            self.root,
            init_license=old_license,
            init_serial=old_serial,
            init_status=old_status,
            on_submit=on_submit
        )

    def delete_selected(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            return

        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Delete License", "Select at least one row to delete.")
            return

        if not messagebox.askyesno("Delete License", "Delete selected row(s)?"):
            return

        for item in selected:
            license_id = self.tree.item(item, "values")[0]
            try:
                self.storage.deleteLicense(project, license_id)
            except Exception as e:
                messagebox.showerror("Error", str(e))
                return

        self.refresh_table()


class EditLicenseDialog(tk.Toplevel):
    def __init__(self, parent, init_license, init_serial, init_status, on_submit):
        super().__init__(parent)
        self.title("Edit License")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.on_submit = on_submit

        container = ttk.Frame(self, padding=12)
        container.pack(fill="both", expand=True)

        ttk.Label(container, text="Edit License", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )

        ttk.Label(container, text="License:").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=6)
        self.license_var = tk.StringVar(value=init_license)
        self.license_entry = ttk.Entry(container, textvariable=self.license_var, width=48)
        self.license_entry.grid(row=1, column=1, sticky="ew", pady=6)

        ttk.Label(container, text="Serial Number:").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=6)
        self.serial_var = tk.StringVar(value=init_serial)
        self.serial_entry = ttk.Entry(container, textvariable=self.serial_var, width=48)
        self.serial_entry.grid(row=2, column=1, sticky="ew", pady=6)

        ttk.Label(container, text="Status:").grid(row=3, column=0, sticky="w", padx=(0, 10), pady=6)
        self.status_var = tk.StringVar(value=init_status)
        self.status_cb = ttk.Combobox(
            container,
            textvariable=self.status_var,
            values=["Unused", "Used", "Expired"],
            state="readonly",
            width=46
        )
        self.status_cb.grid(row=3, column=1, sticky="ew", pady=6)

        btns = ttk.Frame(container)
        btns.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))

        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(btns, text="Save", command=self._submit).pack(side="right", padx=(0, 8))

        container.columnconfigure(1, weight=1)

        self.license_entry.focus_set()
        self.bind("<Return>", lambda e: self._submit())
        self.bind("<Escape>", lambda e: self.destroy())

    def _submit(self):
        lic = self.license_var.get().strip()
        ser = self.serial_var.get().strip()
        stat = self.status_var.get().strip()

        if not lic:
            messagebox.showwarning("Missing", "License cannot be empty.", parent=self)
            return
        if stat not in ("Unused", "Used", "Expired"):
            messagebox.showwarning("Invalid", "Status must be Unused, Used, or Expired.", parent=self)
            return

        self.on_submit(lic, ser, stat)
        self.destroy()


if __name__ == "__main__":
    root = tk.Tk()

    try:
        config = load_config()
    except (OSError, ValueError) as exc:
        messagebox.showerror("Cannot read config.json", str(exc))
        raise SystemExit(1)
    app = LicenseLoggerGUI(root, None, config)
    root.mainloop()

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from DataMeng import LicenseStorage
import json

COLUMNS = ['ID', 'License', 'SerialNumber', 'DateTime', 'Status']

CONFIG_FILE = "config.json"

def load_config():
    default = {"folder_path": "Projects", "last_project": ""}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # merge defaults (in case file is missing keys)
        return {**default, **(data or {})}
    except Exception:
        return default

def save_config(cfg: dict):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass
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

    style.configure("Card.TFrame", background=PANEL_BG, borderwidth=1, relief="solid")
    style.configure("Card.TLabelframe", background=PANEL_BG, borderwidth=1, relief="solid")
    style.configure("Card.TLabelframe.Label", background=PANEL_BG, foreground=TEXT, font=("Segoe UI", 10, "bold"))

    style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 12, "bold"))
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
    style.map("Secondary.TButton", background=[("active", "#f4f6f8")])

    # ---- Treeview ----
    style.configure(
        "App.Treeview",
        background="#ffffff",
        fieldbackground="#ffffff",
        foreground=TEXT,
        rowheight=28,
        bordercolor=BORDER,
        borderwidth=1,
        relief="solid"
    )
    style.configure(
        "App.Treeview.Heading",
        background=HEADER_BG,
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
        self.on_submit(licenses)
        self.destroy()


class LicenseLoggerGUI:
    def __init__(self, root, storage: LicenseStorage, config: dict):
        self.root = root
        self.storage = storage
        self.config = config

        self.root.title("License Logger")
        self.root.geometry("1300x600")

        self.project_var = tk.StringVar(value="")
        self.next_license_var = tk.StringVar(value="")

        self._build_ui()
        self._load_projects()
        self.refresh_table()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def on_close(self):
        # persist last selected project + folder path
        self.config["last_project"] = self.project_var.get().strip()
        self.config["folder_path"] = getattr(self.storage, "FolderPath", "Projects")
        save_config(self.config)
        self.root.destroy()

    def _build_ui(self):
        apply_app_style(self.root)

        header = ttk.Frame(self.root, style="App.TFrame", padding=(14, 10))
        header.pack(side="top", fill="x")

        ttk.Label(header, text="License Logger", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Settings", style="Secondary.TButton", command=self.open_settings).pack(side="right")

        main = ttk.Frame(self.root, style="App.TFrame", padding=12)
        main.pack(fill="both", expand=True)

        # ---- LEFT CARD ----
        left = ttk.Frame(main, style="Card.TFrame", padding=14, width=290)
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

        self.no_projects_label = ttk.Label(left, text="", style="Muted.TLabel")
        self.no_projects_label.pack(anchor="w", pady=(6, 0))

        # Buttons row (like screenshot: big/navy)
        proj_btns = ttk.Frame(left, style="Card.TFrame")
        proj_btns.pack(fill="x", pady=(12, 0))

        self.create_project_btn = ttk.Button(proj_btns, text="Create Project", style="Primary.TButton", command=self.create_project)
        self.create_project_btn.pack(fill="x", pady=(0, 10))

        self.add_licenses_btn = ttk.Button(proj_btns, text="Add Licenses", style="Primary.TButton", command=self.add_licenses)
        self.add_licenses_btn.pack(fill="x")

        # Next unused license (readonly)
        ttk.Label(left, text="Next Unused License", style="Section.TLabel").pack(anchor="w", pady=(18, 6))
        self.next_license_entry = ttk.Entry(left, textvariable=self.next_license_var, state="readonly")
        self.next_license_entry.pack(fill="x")

        # Worked / Didn't Work
        btn_row = ttk.Frame(left, style="Card.TFrame")
        btn_row.pack(fill="x", pady=(18, 0))

        self.worked_btn = ttk.Button(btn_row, text="Worked", style="Primary.TButton", command=self.mark_worked)
        self.worked_btn.pack(side="left", expand=True, fill="x", padx=(0, 8))

        self.didnt_work_btn = ttk.Button(btn_row, text="Didnt Work", style="Primary.TButton", command=self.mark_expired)
        self.didnt_work_btn.pack(side="left", expand=True, fill="x", padx=(8, 0))

        ttk.Separator(left, orient="horizontal").pack(fill="x", pady=(18, 14))

        # Optional controls
        self.refresh_btn = ttk.Button(left, text="Refresh Table", style="Secondary.TButton", command=self.refresh_table)
        self.refresh_btn.pack(fill="x", pady=(0, 10))

        self.edit_btn = ttk.Button(left, text="Edit License", style="Secondary.TButton", command=self.edit_selection)
        self.edit_btn.pack(fill="x", pady=(0, 10))

        self.delete_btn = ttk.Button(left, text="Delete License", style="Secondary.TButton", command=self.delete_selected)
        self.delete_btn.pack(fill="x")

        # ---- TABLE ----
        self.tree = ttk.Treeview(right, columns=COLUMNS, show="headings", selectmode="extended", style="App.Treeview")
        self.tree.tag_configure("expired", background="#ffd6d6")  # soft red
        self.tree.tag_configure("unused",  background="#dff5df")  # soft green
        self.tree.tag_configure("used",    background="#fff3c4")  # soft yellow

        for col in COLUMNS:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=150, anchor="center")

        self.tree.column("License", width=360, anchor="w")

        vsb = ttk.Scrollbar(right, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")


    # ---------- Project loading / enabling ----------
    def _load_projects(self):
        projects = self.storage.listProjects() or []
        if not projects:
            self.project_cb["values"] = ["No projects"]
            self.project_var.set("No projects")
            self.project_cb.configure(state="disabled")
            self.no_projects_label.config(text="No projects")

            self._set_project_actions_enabled(False)
            self._set_next_unused_display(None)
            return

        self.project_cb.configure(state="readonly")
        self.project_cb["values"] = projects
        self.no_projects_label.config(text="")

        last = (self.config.get("last_project") or "").strip()
        if last and last in projects:
            self.project_var.set(last)
        else:
            if self.project_var.get() not in projects:
                self.project_var.set(projects[0])

        self._set_project_actions_enabled(True)
        self._update_next_unused_license()


    def _set_project_actions_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.add_licenses_btn.configure(state=state)
        self.worked_btn.configure(state=state)
        self.didnt_work_btn.configure(state=state)
        self.refresh_btn.configure(state=state)
        self.edit_btn.configure(state=state)
        self.delete_btn.configure(state=state)

    def _on_project_changed(self):
        if self.project_var.get() == "No projects":
            return

        self.config["last_project"] = self.project_var.get().strip()
        save_config(self.config)

        self.refresh_table()
        self._update_next_unused_license()

    # ---------- Next unused ----------
    def _set_next_unused_display(self, text: str | None):
        self.next_license_var.set(text if text else "No unused licenses")

    def _get_next_unused_row(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            return None
        rows = self.storage.fetchAllLicenses(project) or []
        for r in rows:
            if str(r.get("Status", "")).strip().lower() == "unused":
                return r
        return None

    def _update_next_unused_license(self):
        row = self._get_next_unused_row()
        if not row:
            self._set_next_unused_display(None)
        else:
            self._set_next_unused_display(str(row.get("License", "")).strip() or "(empty)")

    # ---------- Settings ----------
    def open_settings(self):
        top = tk.Toplevel(self.root)
        top.title("Settings")
        top.geometry("360x200")
        top.transient(self.root)
        top.grab_set()

        ttk.Label(top, text="Settings", font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=(12, 6))
        ttk.Label(top, text="(Add settings fields here later)", foreground="gray").pack(anchor="w", padx=12)
        ttk.Button(top, text="Close", command=top.destroy).pack(pady=14)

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


    # ---------- Add Licenses ----------
    def add_licenses(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            messagebox.showwarning("Missing", "Please create/select a project first.")
            return

        def on_submit(licenses):
            added = 0
            for lic in licenses:
                try:
                    # Add as Unused, then clear serial number because your storage writes a serial by default
                    self.storage.AddSingleLicense(project, lic, status="Unused")

                    # Find the last added row (highest ID) and clear SerialNumber
                    rows = self.storage.fetchAllLicenses(project) or []
                    max_id = max(int(r["ID"]) for r in rows if str(r.get("ID", "")).isdigit())
                    self.storage.editLicense(project, max_id, {"SerialNumber": ""})

                    added += 1
                except Exception:
                    continue

            messagebox.showinfo("Done", f"Added {added} license(s).")
            self.refresh_table()

        AddLicensesDialog(self.root, on_submit)

    # ---------- Worked / Didn't Work ----------
    def mark_worked(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            messagebox.showwarning("Missing", "Please create/select a project first.")
            return

        row = self._get_next_unused_row()
        if not row:
            messagebox.showinfo("No Unused", "There are no unused licenses to mark as Used.")
            return

        # Use machine serial (matches your backend logic)
        serial = self.storage.getSerialNumber()

        try:
            self.storage.editLicense(project, row["ID"], {"Status": "Used", "SerialNumber": serial})
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        self.refresh_table()

    def mark_expired(self):
        project = self.project_var.get().strip()
        if not project or project == "No projects":
            messagebox.showwarning("Missing", "Please create/select a project first.")
            return

        row = self._get_next_unused_row()
        if not row:
            messagebox.showinfo("No Unused", "There are no unused licenses to mark as Expired.")
            return

        if not messagebox.askyesno("Confirm", "Mark the next unused license as Expired?"):
            return

        try:
            self.storage.editLicense(project, row["ID"], {"Status": "Expired"})
        except Exception as e:
            messagebox.showerror("Error", str(e))
            return

        self.refresh_table()

    # ---------- Table ----------
    def refresh_table(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        project = self.project_var.get().strip()
        if not project or project == "No projects":
            self._set_next_unused_display(None)
            return

        try:
            rows = self.storage.fetchAllLicenses(project) or []
        except Exception:
            rows = []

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


        self._update_next_unused_license()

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

    config = load_config()
    storage = LicenseStorage(config.get("folder_path", "Projects"))

    app = LicenseLoggerGUI(root, storage, config)
    root.mainloop()
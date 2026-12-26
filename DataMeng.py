from contextlib import contextmanager
import csv
import datetime
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

import pymysql

COLUMNS = ["ID", "License", "SerialNumber", "DateTime", "Status"]


class LicenseStorage:
    def __init__(self, settings):
        self.settings = settings

    @contextmanager
    def transaction(self):
        with pymysql.connect(**self.settings, charset="utf8mb4", connect_timeout=5,
                             read_timeout=20, write_timeout=20,
                             cursorclass=pymysql.cursors.DictCursor) as db:
            with db.cursor() as cursor:
                yield cursor
            db.commit()

    def initialize(self):
        with self.transaction() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS license_projects (
                name VARCHAR(180) PRIMARY KEY, next_id BIGINT NOT NULL DEFAULT 1
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin""")
            cur.execute("""CREATE TABLE IF NOT EXISTS license_entries (
                project VARCHAR(180) NOT NULL, ID BIGINT NOT NULL,
                License TEXT NOT NULL, SerialNumber TEXT NOT NULL,
                DateTime VARCHAR(64) NOT NULL, Status VARCHAR(32) NOT NULL,
                PRIMARY KEY(project, ID),
                FOREIGN KEY(project) REFERENCES license_projects(name)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin""")
            cur.execute("SELECT project, ID, License, SerialNumber, DateTime, Status FROM license_entries LIMIT 0")

    @staticmethod
    def getSerialNumber():
        return subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_BIOS | Select-Object -ExpandProperty SerialNumber"],
            capture_output=True, text=True, check=True, timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW
        ).stdout.strip()

    @staticmethod
    def _validate_name(name):
        if not name or name != name.strip() or name == "No projects" or len(name) > 180:
            raise ValueError("Choose a valid project name of up to 180 characters.")

    def newProject(self, name):
        self._validate_name(name)
        with self.transaction() as cur:
            cur.execute("INSERT INTO license_projects (name) VALUES (%s)", (name,))

    @staticmethod
    def _lock_project(cur, name):
        cur.execute("SELECT next_id FROM license_projects WHERE name=%s FOR UPDATE", (name,))
        project = cur.fetchone()
        if not project:
            raise ValueError("Project not found.")
        return project["next_id"]

    def renameProject(self, name, new_name):
        self._validate_name(new_name)
        if name == new_name:
            return
        with self.transaction() as cur:
            next_id = self._lock_project(cur, name)
            # The existing foreign key requires the destination to exist first.
            try:
                cur.execute("INSERT INTO license_projects (name, next_id) VALUES (%s, %s)",
                            (new_name, next_id))
            except pymysql.err.IntegrityError as exc:
                if exc.args[0] == 1062:
                    raise ValueError("A project with that name already exists.") from exc
                raise
            cur.execute("UPDATE license_entries SET project=%s WHERE project=%s", (new_name, name))
            cur.execute("DELETE FROM license_projects WHERE name=%s", (name,))

    def deleteProject(self, name):
        with self.transaction() as cur:
            self._lock_project(cur, name)
            cur.execute("DELETE FROM license_entries WHERE project=%s", (name,))
            cur.execute("DELETE FROM license_projects WHERE name=%s", (name,))

    def listProjects(self):
        with self.transaction() as cur:
            cur.execute("SELECT name FROM license_projects ORDER BY name")
            return [row["name"] for row in cur.fetchall()]

    def AddSingleLicense(self, ProjectName, License, status="Unused"):
        return self.AddLicenses(ProjectName, [License], status)

    INSERT = """INSERT INTO license_entries (project, ID, License, SerialNumber, DateTime, Status)
                VALUES (%s, %s, %s, %s, %s, %s)"""

    def AddLicenses(self, ProjectName, License, status="Unused"):
        lines = License.splitlines() if isinstance(License, str) else License
        keys = [line.strip() for line in lines if line.strip()]
        if not keys:
            return 0
        serial = "" if status == "Unused" else self.getSerialNumber()
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.transaction() as cur:
            first = self._lock_project(cur, ProjectName)
            cur.executemany(self.INSERT, [(ProjectName, i, key, serial, timestamp, status)
                                         for i, key in enumerate(keys, first)])
            cur.execute("UPDATE license_projects SET next_id=%s WHERE name=%s",
                        (first + len(keys), ProjectName))
        return len(keys)

    def fetchAllLicenses(self, project):
        with self.transaction() as cur:
            cur.execute("SELECT ID, License, SerialNumber, DateTime, Status FROM license_entries WHERE project=%s ORDER BY ID", (project,))
            return cur.fetchall()

    def activate_next(self, project, license_id, key, serial, activate):
        # Keep the first unused row locked until Windows returns a result.
        with self.transaction() as cur:
            cur.execute("""SELECT ID, License FROM license_entries
                           WHERE project=%s AND Status='Unused'
                           ORDER BY ID LIMIT 1 FOR UPDATE""", (project,))
            row = cur.fetchone()
            if not row or (row["ID"], row["License"]) != (license_id, key):
                raise ValueError("The next key changed. Refresh the project before activating.")
            status = activate(key)
            if status not in ("Used", "Expired"):
                raise ValueError("Unknown activation result.")
            try:
                cur.execute("""UPDATE license_entries SET Status=%s, SerialNumber=%s
                               WHERE project=%s AND ID=%s""",
                            (status, serial if status == "Used" else "", project, license_id))
            except Exception as exc:
                raise RuntimeError(f"Windows result: {status}. Database update failed. Reconcile this key manually.") from exc
        return status

    def editLicense(self, project, license_id, changes, expected_key=None):
        if not changes or not changes.keys() <= {"License", "SerialNumber", "Status"}:
            raise ValueError("Invalid license fields.")
        fields = ", ".join(f"{field}=%s" for field in changes)
        sql = f"UPDATE license_entries SET {fields} WHERE project=%s AND ID=%s"
        args = [*changes.values(), project, license_id]
        if expected_key is not None:
            sql += " AND Status='Unused' AND License=%s"
            args.append(expected_key)
        with self.transaction() as cur:
            cur.execute(sql, args)
            if expected_key is not None and not cur.rowcount:
                raise ValueError("This license changed. Refresh the table and try again.")

    def deleteLicense(self, project, license_id):
        with self.transaction() as cur:
            cur.execute("DELETE FROM license_entries WHERE project=%s AND ID=%s", (project, license_id))

    def export_csv(self, project, filename):
        rows = self.fetchAllLicenses(project)
        target = Path(filename)
        # Complete the export before replacing an existing file.
        temp = NamedTemporaryFile(mode="w", dir=target.parent, delete=False,
                                  encoding="utf-8-sig", newline="")
        try:
            with temp:
                # Excel uses this directive even when the PC uses a different list separator.
                temp.write("sep=,\r\n")
                writer = csv.DictWriter(temp, fieldnames=COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            Path(temp.name).replace(target)
        finally:
            Path(temp.name).unlink(missing_ok=True)
        return len(rows)

    def import_csv(self, filename):
        path = Path(filename)
        name = path.stem
        if name != name.strip() or name == "No projects" or len(name) > 180:
            raise ValueError("Rename the CSV to a valid project name.")
        with path.open(encoding="utf-8-sig", newline="") as source:
            first = source.readline().rstrip("\r\n")
            if first.lower() in ("sep=,", "sep=;"):
                delimiter = first[-1]
            else:
                source.seek(0)
                delimiter = ";" if next(csv.reader([first], delimiter=";")) == COLUMNS else ","
            reader = csv.DictReader(source, delimiter=delimiter)
            if reader.fieldnames != COLUMNS:
                raise ValueError("Unexpected CSV header.")
            rows = [(name, int(r["ID"]), r["License"], r["SerialNumber"], r["DateTime"], r["Status"])
                    for r in reader]
        with self.transaction() as cur:
            cur.execute("INSERT INTO license_projects (name, next_id) VALUES (%s, %s)",
                        (name, max((r[1] for r in rows), default=0) + 1))
            if rows:
                cur.executemany(self.INSERT, rows)
        return len(rows)

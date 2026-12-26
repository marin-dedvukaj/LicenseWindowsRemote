# LicenseWindowsRemote

Windows desktop app for managing license projects in MySQL or MariaDB.

## Run from source

Use Windows Python 3.10+ with Tkinter. From the project directory run

```powershell
python -m pip install -r requirements.txt
python gui.py
```

Create a database on your server first. The account needs CREATE, REFERENCES,
SELECT, INSERT, UPDATE and DELETE privileges on that database. Use a trusted
network or a secure tunnel. The client does not configure verified TLS.

On first launch, enter the server address, port (default 3306), database,
username and password in Settings. Save and connect creates license_projects
and license_entries if missing. The application saves the connection after
checking the schema. Settings can switch databases later.

Settings keeps the saved password unless you select **Replace saved password**.
Changing the server, port or username requires entering credentials again.
If the connection fails, the previous saved credentials remain in place.

## Activate Windows on this PC

Run the application as administrator. The header shows the installed Windows
key suffixes read once at startup. There are no periodic licensing checks.

**Activate** installs the displayed next unused key on this computer, replacing
the installed key. PowerShell requests activation and verifies the matching
Windows product. The app locks the database row during the attempt.

- Verified activation records Used and the local BIOS serial number.
- A blocked key (0xC004C003) records Expired.
- Other errors or uncertain results require review. Check Windows Settings
  and the database before retrying. A database rollback cannot undo a key
  installation on Windows.

## Saved credentials

The working directory's config.json stores the password encrypted with Windows
DPAPI for the current user. Re-enter it when moving to another account or PC.
Keep config.json private. If already tracked by Git, ignore rules alone do
not prevent committing changes.

## Project Editor

Use Create Project to start a project or Edit Project to rename or delete it.
After connecting, choose Project Editor → Import Project. Select one or more
UTF-8 files with the original ID,License,SerialNumber,DateTime,Status header.
Each filename becomes a project. Existing project names are rejected.
Each file is imported in its own transaction. Source files are unchanged.

Use Project Editor → Export Project to save the selected project as a CSV.
The file contains license keys in plain text. Store it in a private location.
Close returns to the license table. Exit Application saves the current settings
and closes License Logger.

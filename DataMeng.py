import subprocess
import os
import csv 
import datetime

class LicenseStorage:

    def __init__(self, FolderPath):
        self.FolderPath = FolderPath
        if not os.path.exists(FolderPath):
            os.makedirs(FolderPath)


    # get the serial number of the machine
    def getSerialNumber(self):
        serialNumber = subprocess.run(
            ["powershell", "-Command", "get-CimInstance -Class Win32_BIOS | Select-Object -ExpandProperty SerialNumber"],
            capture_output=True, text=True
        ).stdout.strip()
        return serialNumber
    
    # create a new project with the name ProjectName
    def newProject(self, ProjectName):
        ProjectPath = os.path.join(self.FolderPath, ProjectName + ".csv")
        if os.path.exists(ProjectPath):
            raise FileExistsError(f"Project {ProjectName} already exists.")
        with open(ProjectPath, mode='w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=['ID','License', 'SerialNumber', 'DateTime', 'Status'])
            writer.writeheader()
        return None
    
    # list all existing projects
    def listProjects(self):
        projects = []
        for file in os.listdir(self.FolderPath):
            if file.endswith(".csv"):
                projects.append(file[:-4])
        return projects


    # add a single license to the project ProjectName
    def AddSingleLicense(self, ProjectName, License, status="Unused"):
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ProjectPath = os.path.join(self.FolderPath, ProjectName + ".csv")
        if not os.path.exists(ProjectPath):
            raise FileNotFoundError(f"Project {ProjectName} does not exist.")

        # read existing ids
        ids = []
        with open(ProjectPath, mode='r', newline='') as rf:
            reader = csv.DictReader(rf)
            for row in reader:
                if row.get('ID', '').isdigit():
                    ids.append(int(row['ID']))

        next_id = (max(ids) + 1) if ids else 1
        serial = self.getSerialNumber()

        with open(ProjectPath, mode='a', newline='') as wf:
            writer = csv.DictWriter(wf, fieldnames=['ID','License', 'SerialNumber', 'DateTime', 'Status'])
            writer.writerow({
                'ID': next_id,
                'License': License,
                'SerialNumber': serial,
                'DateTime': timestamp,
                'Status': status
            })

    
    # add multiple licenses to the project ProjectName from a set of strings separated by new lines
    def AddLicenses(self, ProjectName, License):
        licenses = License.split('\n')
        for lic in licenses:
            self.AddSingleLicense(ProjectName, lic.strip())
    
    def fetchAllLicenses(self, ProjectName):
        ProjectPath = os.path.join(self.FolderPath, ProjectName + ".csv")
        if not os.path.exists(ProjectPath):
            raise FileNotFoundError(f"Project {ProjectName} does not exist.")
        
        with open(ProjectPath, mode='r', newline='') as file:
            reader = csv.DictReader(file)
            licenses = [row for row in reader]
        return licenses
    
    def editLicense(self, ProjectName, LicenseID, newData):
        ProjectPath = os.path.join(self.FolderPath, ProjectName + ".csv")
        if not os.path.exists(ProjectPath):
            raise FileNotFoundError(f"Project {ProjectName} does not exist.")
        
        updatedRows = []
        with open(ProjectPath, mode='r', newline='') as file:
            reader = csv.DictReader(file)
            for row in reader:
                if row['ID'] == str(LicenseID):
                    row.update(newData)
                updatedRows.append(row)

        with open(ProjectPath, mode='w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=['ID','License', 'SerialNumber', 'DateTime', 'Status'])
            writer.writeheader()
            writer.writerows(updatedRows)
        return None
    
    def deleteLicense(self, ProjectName, LicenseID):
        ProjectPath = os.path.join(self.FolderPath, ProjectName + ".csv")
        if not os.path.exists(ProjectPath):
            raise FileNotFoundError(f"Project {ProjectName} does not exist.")
        
        remainingRows = []
        with open(ProjectPath, mode='r', newline='') as file:
            reader = csv.DictReader(file)
            for row in reader:
                if row['ID'] != str(LicenseID):
                    remainingRows.append(row)

        with open(ProjectPath, mode='w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=['ID','License', 'SerialNumber', 'DateTime', 'Status'])
            writer.writeheader()
            writer.writerows(remainingRows)
        return None
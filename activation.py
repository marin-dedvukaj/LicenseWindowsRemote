import ctypes
import re
import subprocess


QUERY = """
$ErrorActionPreference = 'Stop'
function Get-WindowsKeys {
    Get-CimInstance SoftwareLicensingProduct -Filter "Name like 'Windows%' and PartialProductKey is not null"
}
"""

# The product key travels via stdin, never in the process command line.
ACTIVATE = QUERY + """
$key = [Console]::ReadLine()
$suffix = $key.Substring(24)
$stage = 'Reading the Windows licensing service'
try {
    $service = Get-CimInstance SoftwareLicensingService
    $stage = 'Installing the product key'
    $install = Invoke-CimMethod -InputObject $service -MethodName InstallProductKey -Arguments @{ProductKey=$key}
    # A CIM method can finish without returning a numeric value. Verify the
    # actual licensing state below unless Windows explicitly reports an error.
    if ($null -ne $install.ReturnValue -and $install.ReturnValue -ne 0) {
        throw ('0x{0:X8}' -f $install.ReturnValue)
    }
    $stage = 'Finding the installed key'
    for ($i = 0; $i -lt 3; $i++) {
        $null = Invoke-CimMethod -InputObject $service -MethodName RefreshLicenseStatus
        $products = @(Get-WindowsKeys | Where-Object { $_.PartialProductKey -eq $suffix })
        if ($products.Count -gt 0) { break }
        if ($i -lt 2) { Start-Sleep -Seconds 2 }
    }
    if ($products.Count -eq 0) { 'NO_MATCH'; exit 0 }
    if ($products.Count -gt 1) { 'AMBIGUOUS'; exit 0 }
    $product = $products[0]
    if ($product.LicenseStatus -ne 1) {
        $stage = 'Activating Windows'
        $result = Invoke-CimMethod -InputObject $product -MethodName Activate
        if ($null -ne $result.ReturnValue -and $result.ReturnValue -ne 0) {
            throw ('0x{0:X8}' -f $result.ReturnValue)
        }
    }
    $stage = 'Verifying activation'
    for ($i = 0; $i -lt 3; $i++) {
        $null = Invoke-CimMethod -InputObject $service -MethodName RefreshLicenseStatus
        $verified = Get-WindowsKeys | Where-Object {
            $_.ID -eq $product.ID -and $_.PartialProductKey -eq $suffix
        }
        if ($verified -and $verified.LicenseStatus -eq 1) { 'ACTIVE'; exit 0 }
        if ($i -lt 2) { Start-Sleep -Seconds 2 }
    }
    if (!$verified) { 'NO_MATCH'; exit 0 }
    'STATUS {0} 0x{1:X8}' -f $verified.LicenseStatus, $verified.LicenseStatusReason
} catch {
    $detail = "$($_.Exception.Message) $($_.FullyQualifiedErrorId)"
    $code = '0x{0:X8}' -f $_.Exception.HResult
    if ($detail -match '0x[0-9a-f]{8}') { $code = $Matches[0] }
    if ($code -eq '0xC004C003') { $code }
    else { 'FAILED|{0}|{1}|{2}' -f $stage, $code, $_.Exception.GetType().Name }
    exit 0
}
"""


def powershell(script, key=None):
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            input=key, capture_output=True, text=True, check=True, timeout=120,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise RuntimeError("PowerShell did not finish successfully. Check Windows activation before retrying.") from exc
    return result.stdout.strip()


def startup_keys():
    output = powershell(QUERY + "Get-WindowsKeys | Select-Object -ExpandProperty PartialProductKey")
    return sorted({s.upper() for s in output.splitlines() if re.fullmatch("[A-Za-z0-9]{5}", s)})


def activate_windows(key):
    compact = key.strip().upper().replace("-", "")
    if not re.fullmatch("[A-Z0-9]{25}", compact):
        raise ValueError("The next license must contain 25 letters or digits.")
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError("Run License Logger as administrator to activate Windows.")
    formatted = "-".join(compact[i:i+5] for i in range(0, 25, 5))
    result = powershell(ACTIVATE, formatted + "\n")
    if result == "ACTIVE":
        return "Used"
    if result.upper() == "0XC004C003":
        return "Expired"
    if result == "NO_MATCH":
        raise RuntimeError("Windows did not report the installed key. Check the key and Windows edition.")
    if result == "AMBIGUOUS":
        raise RuntimeError("Multiple Windows products match the last five characters. Cannot select one safely.")
    if result.startswith("FAILED|") and result.count("|") == 3:
        _, stage, code, error = result.split("|")
        raise RuntimeError(f"{stage} failed ({error}, {code}).")
    if re.fullmatch(r"STATUS [0-9]+ 0x[0-9A-F]{8}", result):
        _, status, reason = result.split()
        raise RuntimeError(f"The key matches but Windows is not reporting activation. Status {status}, reason {reason}.")
    raise RuntimeError("Windows returned no recognized activation result.")

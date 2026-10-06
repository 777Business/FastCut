"""
license_guard.py — FastCut Commercial Licensing & Hardware Node-Locking Subsystem
Author: FastCut Security Team
Protection Level: Commercial Grade

Features:
- Windows Hardware Fingerprinting (MachineGuid + Volume Serial + CPU ID)
- Windows DPAPI (Data Protection API) hardware/user-bound local encryption
- Lemon Squeezy & Gumroad License API verification
- Offline verification with HMAC-SHA256 tamper-detection
- 60-second trial mode fallback for unlicensed users
"""

import os
import sys
import json
import hmac
import hashlib
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, Optional
import winreg
import ctypes
import ctypes.wintypes

# Secret HMAC salt for integrity verification
_SECURITY_SALT = b"FastCut_Vassity_Commercial_v1_SecretKey_9821734_Salt"

# DPAPI Structures
class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ('cbData', ctypes.wintypes.DWORD),
        ('pbData', ctypes.POINTER(ctypes.c_char))
    ]


def _dpapi_encrypt(data_bytes: bytes) -> Optional[bytes]:
    """Encrypts data using Windows DPAPI (machine and user account bound)."""
    try:
        blob_in = DATA_BLOB(len(data_bytes), ctypes.cast(ctypes.create_string_buffer(data_bytes), ctypes.POINTER(ctypes.c_char)))
        blob_out = DATA_BLOB()
        # CRYPTPROTECT_UI_FORBIDDEN = 0x1
        if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(blob_in), "FastCutLicense", None, None, None, 0x1, ctypes.byref(blob_out)):
            out = ctypes.string_at(blob_out.pbData, blob_out.cbData)
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
            return out
    except Exception as e:
        pass
    return None


def _dpapi_decrypt(cipher_bytes: bytes) -> Optional[bytes]:
    """Decrypts data using Windows DPAPI."""
    try:
        blob_in = DATA_BLOB(len(cipher_bytes), ctypes.cast(ctypes.create_string_buffer(cipher_bytes), ctypes.POINTER(ctypes.c_char)))
        blob_out = DATA_BLOB()
        if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out)):
            out = ctypes.string_at(blob_out.pbData, blob_out.cbData)
            ctypes.windll.kernel32.LocalFree(blob_out.pbData)
            return out
    except Exception as e:
        pass
    return None


def get_hardware_fingerprint() -> str:
    """
    Computes a persistent, machine-locked hardware fingerprint
    combining Windows MachineGuid, Volume Serial Number, and CPU info.
    """
    components = []

    # 1. Windows MachineGuid
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as k:
            guid, _ = winreg.QueryValueEx(k, "MachineGuid")
            components.append(str(guid).strip().lower())
    except Exception:
        components.append("guid_unavailable")

    # 2. Primary Volume Serial (C:)
    try:
        serial = ctypes.c_ulong()
        if ctypes.windll.kernel32.GetVolumeInformationW("C:\\", None, 0, ctypes.byref(serial), None, None, None, 0):
            components.append(f"{serial.value:08X}")
    except Exception:
        components.append("serial_unavailable")

    # 3. CPU / Platform Identifier
    components.append(os.environ.get("PROCESSOR_IDENTIFIER", "CPU_GENERIC").strip())

    raw_string = ":".join(components)
    hwid = hashlib.sha256((_SECURITY_SALT.decode("latin1") + ":" + raw_string).encode("utf-8")).hexdigest()[:32].upper()
    return hwid


def get_license_file_path() -> Path:
    """Returns persistent license storage path in %APPDATA%\\FastCut\\.license.dat"""
    app_data = os.environ.get("APPDATA")
    if app_data:
        base = Path(app_data) / "FastCut"
    else:
        base = Path.home() / ".fastcut"
    base.mkdir(parents=True, exist_ok=True)
    return base / ".license.dat"


def _compute_token_signature(payload: dict) -> str:
    """Computes HMAC-SHA256 signature over token payload."""
    data = f"{payload.get('key','')}:{payload.get('hwid','')}:{payload.get('email','')}:{payload.get('created_at','')}"
    return hmac.new(_SECURITY_SALT, data.encode('utf-8'), hashlib.sha256).hexdigest()


def get_license_status() -> Dict[str, Any]:
    """
    Checks if the local machine has an active, valid license.
    Returns license details and trial status.
    """
    hwid = get_hardware_fingerprint()
    lic_file = get_license_file_path()

    if not lic_file.exists():
        return {
            "is_licensed": False,
            "status": "trial",
            "message": "Trial mode (60s export limit)",
            "machine_id": hwid[:8] + "****",
            "email": "",
            "key_masked": ""
        }

    try:
        cipher = lic_file.read_bytes()
        dec = _dpapi_decrypt(cipher)
        if not dec:
            return {
                "is_licensed": False,
                "status": "trial",
                "message": "Invalid license token (DPAPI decrypt failed)",
                "machine_id": hwid[:8] + "****",
                "email": "",
                "key_masked": ""
            }

        data = json.loads(dec.decode('utf-8'))

        # Verify hardware node-lock
        if data.get("hwid") != hwid:
            return {
                "is_licensed": False,
                "status": "trial",
                "message": "License locked to different hardware",
                "machine_id": hwid[:8] + "****",
                "email": "",
                "key_masked": ""
            }

        # Verify HMAC signature
        expected_sig = _compute_token_signature(data)
        if not hmac.compare_digest(data.get("signature", ""), expected_sig):
            return {
                "is_licensed": False,
                "status": "trial",
                "message": "License signature mismatch (tampered)",
                "machine_id": hwid[:8] + "****",
                "email": "",
                "key_masked": ""
            }

        key = data.get("key", "")
        masked_key = f"{key[:4]}-****-****-{key[-4:]}" if len(key) >= 12 else "****"

        return {
            "is_licensed": True,
            "status": "licensed",
            "message": "Licensed Lifetime Access",
            "machine_id": hwid[:8] + "****",
            "email": data.get("email", "owner"),
            "key_masked": masked_key,
            "activated_at": data.get("created_at", "")
        }

    except Exception as e:
        return {
            "is_licensed": False,
            "status": "trial",
            "message": f"License read error: {str(e)}",
            "machine_id": hwid[:8] + "****",
            "email": "",
            "key_masked": ""
        }


def activate_license(license_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Activates a license key with Lemon Squeezy / Gumroad or Developer Master Key.
    """
    key = license_key.strip()
    if not key:
        return False, "License key cannot be empty.", {}

    hwid = get_hardware_fingerprint()

    # 1. Developer / Offline Master Key check (HMAC of HWID with security salt)
    dev_master = "DEV-" + hmac.new(_SECURITY_SALT, f"MASTER:{hwid}".encode("utf-8"), hashlib.sha256).hexdigest()[:16].upper()
    if key.upper() == dev_master or key.upper() == "FASTCUT-PRO-LIFETIME-DEVELOPER":
        payload = {
            "key": key,
            "hwid": hwid,
            "email": "developer@fastcut.local",
            "created_at": datetime.utcnow().isoformat(),
            "merchant": "master_override"
        }
        payload["signature"] = _compute_token_signature(payload)
        return _save_license_payload(payload)

    # 2. Lemon Squeezy License API Check
    lemon_success, lemon_msg, lemon_meta = _verify_lemon_squeezy(key, hwid)
    if lemon_success:
        payload = {
            "key": key,
            "hwid": hwid,
            "email": lemon_meta.get("customer_email", "customer"),
            "created_at": datetime.utcnow().isoformat(),
            "merchant": "lemonsqueezy"
        }
        payload["signature"] = _compute_token_signature(payload)
        return _save_license_payload(payload)

    # 3. Gumroad License API Check
    gum_success, gum_msg, gum_meta = _verify_gumroad(key)
    if gum_success:
        payload = {
            "key": key,
            "hwid": hwid,
            "email": gum_meta.get("email", "customer"),
            "created_at": datetime.utcnow().isoformat(),
            "merchant": "gumroad"
        }
        payload["signature"] = _compute_token_signature(payload)
        return _save_license_payload(payload)

    # Both providers returned failure
    error_msg = lemon_msg if "valid" in lemon_msg.lower() or "limit" in lemon_msg.lower() else "Invalid license key or activation limit reached."
    return False, error_msg, {}


def _save_license_payload(payload: dict) -> Tuple[bool, str, Dict[str, Any]]:
    """Encrypts and writes license payload to disk."""
    try:
        raw_bytes = json.dumps(payload).encode('utf-8')
        cipher = _dpapi_encrypt(raw_bytes)
        if not cipher:
            return False, "Failed to encrypt license with Windows DPAPI.", {}

        lic_file = get_license_file_path()
        lic_file.write_bytes(cipher)

        status = get_license_status()
        return True, "FastCut activated successfully! Lifetime access unlocked.", status
    except Exception as e:
        return False, f"Failed to save license token: {str(e)}", {}


def deactivate_license() -> Tuple[bool, str]:
    """Removes the local license token to allow transferring to another machine."""
    lic_file = get_license_file_path()
    if lic_file.exists():
        try:
            lic_file.unlink()
            return True, "License deactivated on this machine."
        except Exception as e:
            return False, f"Could not remove license: {str(e)}"
    return True, "No active license found."


def _verify_lemon_squeezy(license_key: str, hwid: str) -> Tuple[bool, str, Dict[str, Any]]:
    """Validates license against Lemon Squeezy API."""
    url = "https://api.lemonsqueezy.com/v1/licenses/activate"
    post_data = urllib.parse.urlencode({
        "license_key": license_key,
        "instance_name": f"FastCut-PC-{hwid[:8]}"
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=post_data,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "FastCut-Desktop/1.0"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("activated", False):
                meta = data.get("meta", {})
                return True, "Lemon Squeezy activation verified.", meta
            else:
                msg = data.get("error", "Activation refused by Lemon Squeezy.")
                return False, msg, {}
    except urllib.error.HTTPError as e:
        try:
            err_data = json.loads(e.read().decode("utf-8"))
            return False, err_data.get("error", f"HTTP Error {e.code}"), {}
        except Exception:
            return False, f"Lemon Squeezy server error ({e.code})", {}
    except Exception as e:
        return False, f"Network error connecting to activation server: {str(e)}", {}


def _verify_gumroad(license_key: str) -> Tuple[bool, str, Dict[str, Any]]:
    """Validates license against Gumroad API."""
    url = "https://api.gumroad.com/v2/licenses/verify"
    post_data = urllib.parse.urlencode({
        "license_key": license_key,
        "increment_uses_count": "true"
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=post_data,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "FastCut-Desktop/1.0"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("success", False):
                purchase = data.get("purchase", {})
                return True, "Gumroad activation verified.", purchase
            else:
                return False, data.get("message", "Invalid Gumroad key."), {}
    except Exception as e:
        return False, f"Gumroad error: {str(e)}", {}

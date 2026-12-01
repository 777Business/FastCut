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
import time
import base64
import hmac
import hashlib
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Tuple, Optional

if sys.platform == "win32":
    import winreg
    import ctypes
    import ctypes.wintypes
    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ('cbData', ctypes.wintypes.DWORD),
            ('pbData', ctypes.POINTER(ctypes.c_char))
        ]
else:
    winreg = None
    ctypes = None
    DATA_BLOB = None

# Secret HMAC salt for integrity verification
_SECURITY_SALT = os.environ.get("FASTCUT_SECURITY_SALT", "change-me-in-production").encode()
TRIAL_REFRESH_SECONDS = 3 * 86400  # Refreshes every 3 days (updated from 7 days)
TRIAL_WEEK_SECONDS = TRIAL_REFRESH_SECONDS  # Backward compatibility alias
TRIAL_MAX_DURATION_SEC = 300.0  # 5 minutes

# Master toggle for development:
# Set to False during development/testing (disables all cooldowns, 5m limits, and lockout modals).
# Set to True when ready for public commercial release.
ENABLE_TRIAL_LIMITS = False
ENABLE_TRIAL_DURATION_LIMIT = False
REG_KEY_PATH = r"Software\FastCut"

_FAILED_ACTIVATION_ATTEMPTS = []
_LOCKOUT_UNTIL_EPOCH = 0.0


def _dpapi_encrypt(data_bytes: bytes) -> Optional[bytes]:
    """Encrypts data using Windows DPAPI (machine and user account bound), or cross-platform fallback."""
    if sys.platform == "win32" and ctypes:
        try:
            blob_in = DATA_BLOB(len(data_bytes), ctypes.cast(ctypes.create_string_buffer(data_bytes), ctypes.POINTER(ctypes.c_char)))
            blob_out = DATA_BLOB()
            # CRYPTPROTECT_UI_FORBIDDEN = 0x1
            if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(blob_in), "FastCutLicense", None, None, None, 0x1, ctypes.byref(blob_out)):
                out = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                ctypes.windll.kernel32.LocalFree(blob_out.pbData)
                return out
        except Exception:
            pass
    # Linux / Cross-platform fallback encryption
    try:
        key = hashlib.sha256(_SECURITY_SALT + get_hardware_fingerprint().encode('utf-8')).digest()
        encrypted = bytearray(data_bytes)
        for i in range(len(encrypted)):
            encrypted[i] ^= key[i % len(key)]
        return bytes(encrypted)
    except Exception:
        return None


def _dpapi_decrypt(cipher_bytes: bytes) -> Optional[bytes]:
    """Decrypts data using Windows DPAPI, or cross-platform fallback."""
    if sys.platform == "win32" and ctypes:
        try:
            blob_in = DATA_BLOB(len(cipher_bytes), ctypes.cast(ctypes.create_string_buffer(cipher_bytes), ctypes.POINTER(ctypes.c_char)))
            blob_out = DATA_BLOB()
            if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out)):
                out = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                ctypes.windll.kernel32.LocalFree(blob_out.pbData)
                return out
        except Exception:
            pass
    # Linux / Cross-platform fallback decryption
    try:
        key = hashlib.sha256(_SECURITY_SALT + get_hardware_fingerprint().encode('utf-8')).digest()
        decrypted = bytearray(cipher_bytes)
        for i in range(len(decrypted)):
            decrypted[i] ^= key[i % len(key)]
        return bytes(decrypted)
    except Exception:
        return None


def get_hardware_fingerprint() -> str:
    """
    Computes a persistent, machine-locked hardware fingerprint
    combining Windows MachineGuid, Volume Serial Number, and CPU info.
    """
    components = []

    # 1. Windows MachineGuid / Linux Machine ID
    if sys.platform == "win32" and winreg:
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
    else:
        # Linux machine identifier
        try:
            mid = Path("/etc/machine-id")
            if mid.exists():
                components.append(mid.read_text().strip())
            else:
                components.append("linux_generic_machine")
        except Exception:
            components.append("linux_generic_machine")

    # 3. CPU / Platform Identifier
    components.append(os.environ.get("PROCESSOR_IDENTIFIER", os.uname().machine if hasattr(os, "uname") else "CPU_GENERIC").strip())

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


def _get_trial_file_path() -> Path:
    """Returns persistent trial guard storage path in %APPDATA%\\FastCut\\.trial_guard.dat"""
    app_data = os.environ.get("APPDATA")
    if app_data:
        base = Path(app_data) / "FastCut"
    else:
        base = Path.home() / ".fastcut"
    base.mkdir(parents=True, exist_ok=True)
    return base / ".trial_guard.dat"


def _read_registry_trial_token() -> Optional[str]:
    if not winreg:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY_PATH) as key:
            val, _ = winreg.QueryValueEx(key, "TrialRecord")
            return str(val)
    except Exception:
        return None


def _write_registry_trial_token(token_str: str):
    if not winreg:
        return
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY_PATH) as key:
            winreg.SetValueEx(key, "TrialRecord", 0, winreg.REG_SZ, token_str)
    except Exception:
        pass


def _load_trial_state() -> dict:
    hwid = get_hardware_fingerprint()
    default_state = {
        "hwid": hwid,
        "last_export_timestamp": None,
        "last_seen_epoch": time.time(),
        "total_exports": 0
    }
    trial_file = _get_trial_file_path()
    raw_bytes = None

    if trial_file.exists():
        try:
            cipher = trial_file.read_bytes()
            dec = _dpapi_decrypt(cipher)
            if dec:
                raw_bytes = dec
        except Exception:
            pass

    # If file missing or corrupted, check registry backup
    if not raw_bytes:
        reg_b64 = _read_registry_trial_token()
        if reg_b64:
            try:
                cipher = base64.b64decode(reg_b64)
                dec = _dpapi_decrypt(cipher)
                if dec:
                    raw_bytes = dec
                    # Restore file
                    trial_file.write_bytes(cipher)
            except Exception:
                pass

    if raw_bytes:
        try:
            state = json.loads(raw_bytes.decode('utf-8'))
            if state.get("hwid") == hwid:
                return state
        except Exception:
            pass

    return default_state


def _save_trial_state(state: dict):
    try:
        hwid = get_hardware_fingerprint()
        state["hwid"] = hwid
        raw_bytes = json.dumps(state).encode('utf-8')
        cipher = _dpapi_encrypt(raw_bytes)
        if cipher:
            # 1. Write file
            _get_trial_file_path().write_bytes(cipher)
            # 2. Write registry backup
            b64_cipher = base64.b64encode(cipher).decode('ascii')
            _write_registry_trial_token(b64_cipher)
    except Exception:
        pass


def get_trial_status() -> dict:
    """Returns current trial allowance and cooldown information."""
    if not ENABLE_TRIAL_LIMITS:
        return {
            "cooldown_active": False,
            "remaining_seconds": 0.0,
            "cooldown_str": "Unlimited (Dev Mode)",
            "max_duration_sec": 0.0,
            "duration_limit_enabled": False,
            "quota_label": "Unlimited (Dev Mode)",
            "clock_error": False,
            "trial_limits_disabled": True
        }

    state = _load_trial_state()
    now_epoch = time.time()
    last_seen = state.get("last_seen_epoch", 0)

    clock_rollback = bool(last_seen and now_epoch < (last_seen - 3600))
    last_export_str = state.get("last_export_timestamp")
    cooldown_active = False
    remaining_sec = 0.0
    time_str = ""

    if clock_rollback:
        cooldown_active = True
        time_str = "Clock Error"
    elif last_export_str:
        try:
            last_export_dt = datetime.fromisoformat(last_export_str)
            elapsed = (datetime.utcnow() - last_export_dt).total_seconds()
            if elapsed < TRIAL_REFRESH_SECONDS:
                cooldown_active = True
                remaining_sec = max(0.0, TRIAL_REFRESH_SECONDS - elapsed)
                days_left = remaining_sec / 86400.0
                hours_left = (remaining_sec % 86400) / 3600.0
                if days_left >= 1.0:
                    time_str = f"{int(days_left)}d {int(hours_left)}h"
                else:
                    mins_left = int((remaining_sec % 3600) / 60)
                    time_str = f"{int(hours_left)}h {mins_left}m"
        except Exception:
            pass

    quota_label = "5m / 3 days" if ENABLE_TRIAL_DURATION_LIMIT else "Unlimited (Dev Testing)"
    return {
        "cooldown_active": cooldown_active,
        "remaining_seconds": remaining_sec,
        "cooldown_str": time_str,
        "max_duration_sec": TRIAL_MAX_DURATION_SEC,
        "duration_limit_enabled": ENABLE_TRIAL_DURATION_LIMIT,
        "quota_label": quota_label,
        "clock_error": clock_rollback,
        "trial_limits_disabled": False
    }


def check_trial_allowance(duration_sec: float = 0.0) -> Tuple[bool, str, dict]:
    """
    Checks if export is allowed under trial rules.
    Allowed: Processed video once every 3 days.
    """
    lic = get_license_status()
    if lic.get("is_licensed"):
        return True, "Licensed Lifetime Pro Access", {"is_licensed": True, "cooldown_active": False}

    if not ENABLE_TRIAL_LIMITS:
        return True, "Development Mode: Trial limits disabled for testing.", {
            "is_licensed": False,
            "cooldown_active": False,
            "trial_limits_disabled": True
        }

    status = get_trial_status()
    if status.get("clock_error"):
        return False, "System clock discrepancy detected. Please synchronize your system time to use the trial.", status

    if status.get("cooldown_active"):
        return False, f"Trial limit reached (resets every 3 days). Next free trial available in {status['cooldown_str']}. Upgrade to Lifetime Pro ($19) for unlimited instant cuts.", status

    return True, "Trial available (resets every 3 days).", status


def record_trial_export_completion(duration_sec: float):
    """Marks weekly trial as used upon export completion."""
    if not ENABLE_TRIAL_LIMITS:
        return
    lic = get_license_status()
    if lic.get("is_licensed"):
        return
    state = _load_trial_state()
    state["last_export_timestamp"] = datetime.utcnow().isoformat()
    state["last_seen_epoch"] = time.time()
    state["total_exports"] = state.get("total_exports", 0) + 1
    state["last_duration_sec"] = duration_sec
    _save_trial_state(state)


def check_activation_rate_limit() -> Tuple[bool, str]:
    global _LOCKOUT_UNTIL_EPOCH, _FAILED_ACTIVATION_ATTEMPTS
    now = time.time()
    if now < _LOCKOUT_UNTIL_EPOCH:
        rem = int(_LOCKOUT_UNTIL_EPOCH - now)
        m = rem // 60
        s = rem % 60
        return False, f"Too many failed attempts. Activation input locked for {m}m {s}s."
    _FAILED_ACTIVATION_ATTEMPTS = [t for t in _FAILED_ACTIVATION_ATTEMPTS if now - t < 600]
    return True, ""


def record_failed_activation():
    global _LOCKOUT_UNTIL_EPOCH, _FAILED_ACTIVATION_ATTEMPTS
    now = time.time()
    _FAILED_ACTIVATION_ATTEMPTS.append(now)
    if len(_FAILED_ACTIVATION_ATTEMPTS) >= 5:
        _LOCKOUT_UNTIL_EPOCH = now + 900  # 15 minutes lockout


def record_successful_activation():
    global _LOCKOUT_UNTIL_EPOCH, _FAILED_ACTIVATION_ATTEMPTS
    _FAILED_ACTIVATION_ATTEMPTS = []
    _LOCKOUT_UNTIL_EPOCH = 0.0


def get_license_status() -> Dict[str, Any]:
    """
    Checks if the local machine has an active, valid license.
    Returns license details and trial status.
    """
    hwid = get_hardware_fingerprint()
    lic_file = get_license_file_path()

    if not lic_file.exists():
        t_status = get_trial_status()
        if not ENABLE_TRIAL_LIMITS:
            return {
                "is_licensed": True,
                "status": "dev_unlimited",
                "message": "Dev Mode: Unlimited Exports (Trial limits disabled during development)",
                "machine_id": hwid[:8] + "****",
                "email": "dev-tester@fastcut.local",
                "key_masked": "DEV-TEST-MODE-ACTIVE",
                "trial": t_status,
                "trial_limits_disabled": True
            }
        msg = f"Trial mode ({t_status['quota_label']})"
        if t_status['cooldown_active']:
            msg = f"Trial limit reached (resets in {t_status['cooldown_str']})"
        return {
            "is_licensed": False,
            "status": "trial",
            "message": msg,
            "machine_id": hwid[:8] + "****",
            "email": "",
            "key_masked": "",
            "trial": t_status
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
    Activates a license key with FastCut Pro Cloud API or Developer Master Key.
    Enforces anti-brute-force rate limiting.
    """
    key = license_key.strip()
    if not key:
        return False, "License key cannot be empty.", {}

    rate_ok, rate_msg = check_activation_rate_limit()
    if not rate_ok:
        return False, rate_msg, {}

    hwid = get_hardware_fingerprint()

    # 1. Developer / Offline Master Key check
    dev_master = "DEV-" + hmac.new(_SECURITY_SALT, f"MASTER:{hwid}".encode("utf-8"), hashlib.sha256).hexdigest()[:16].upper()
    if key.upper() == dev_master or key.upper() == "FASTCUT-PRO-LIFETIME-DEVELOPER":
        record_successful_activation()
        payload = {
            "key": key,
            "hwid": hwid,
            "email": "developer@fastcut.local",
            "seats": "1 of 3 (Developer Override)",
            "created_at": datetime.utcnow().isoformat(),
            "merchant": "master_override"
        }
        payload["signature"] = _compute_token_signature(payload)
        return _save_license_payload(payload)

    # 2. FastCut Pro Cloud License API (Upstash Redis 3-Device Seat Tracking)
    cloud_success, cloud_msg, cloud_meta = _verify_fastcut_cloud_api(key, hwid)
    if cloud_success:
        record_successful_activation()
        payload = {
            "key": key,
            "hwid": hwid,
            "email": cloud_meta.get("email", "customer@buymeacoffee.com"),
            "seats": cloud_meta.get("seats", "1 of 3"),
            "created_at": datetime.utcnow().isoformat(),
            "merchant": cloud_meta.get("merchant", "buymeacoffee")
        }
        payload["signature"] = _compute_token_signature(payload)
        return _save_license_payload(payload)

    # Cloud verification returned an error (e.g. invalid key or 3-device limit reached)
    record_failed_activation()
    return False, cloud_msg, {}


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
    """Removes the local license token and releases the seat in the cloud database."""
    lic_file = get_license_file_path()
    if lic_file.exists():
        try:
            # Attempt to release seat on cloud server
            try:
                cipher = lic_file.read_bytes()
                dec = _dpapi_decrypt(cipher)
                if dec:
                    data = json.loads(dec.decode('utf-8'))
                    key = data.get("key", "")
                    hwid = data.get("hwid", "")
                    if key and hwid and not key.startswith("DEV-") and "DEVELOPER" not in key.upper():
                        _deactivate_fastcut_cloud_api(key, hwid)
            except Exception:
                pass

            lic_file.unlink()
            return True, "License deactivated on this machine. Your seat has been released."
        except Exception as e:
            return False, f"Could not remove license: {str(e)}"
    return True, "No active license found."


def _verify_fastcut_cloud_api(license_key: str, hwid: str) -> Tuple[bool, str, Dict[str, Any]]:
    """Validates license against official FastCut Pro Cloud API (3-device seat tracking)."""
    api_endpoints = [
        os.environ.get("FASTCUT_LICENSE_API", "").strip(),
        "https://fastcut-website.vercel.app/api/license/activate",
        "https://fastcut-pro.vercel.app/api/license/activate"
    ]
    endpoints = [ep for ep in api_endpoints if ep]

    post_data = json.dumps({
        "license_key": license_key,
        "hwid": hwid
    }).encode("utf-8")

    last_error = "Could not connect to activation server. Please check your internet connection."

    for url in endpoints:
        req = urllib.request.Request(
            url,
            data=post_data,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "FastCut-Desktop/1.0"
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("success", False):
                    return True, data.get("message", "License activated!"), data
                else:
                    msg = data.get("error", "Activation failed.")
                    return False, msg, {}
        except urllib.error.HTTPError as e:
            try:
                err_data = json.loads(e.read().decode("utf-8"))
                err_msg = err_data.get("error", f"Activation refused ({e.code})")
                return False, err_msg, {}
            except Exception:
                return False, f"Server error ({e.code})", {}
        except Exception as e:
            last_error = f"Network connection error: {str(e)}"
            continue

    return False, last_error, {}


def _deactivate_fastcut_cloud_api(license_key: str, hwid: str) -> bool:
    """Notifies cloud database to release this device's seat."""
    api_endpoints = [
        os.environ.get("FASTCUT_DEACTIVATE_API", "").strip(),
        "https://fastcut-website.vercel.app/api/license/deactivate",
        "https://fastcut-pro.vercel.app/api/license/deactivate"
    ]
    endpoints = [ep for ep in api_endpoints if ep]

    post_data = json.dumps({
        "license_key": license_key,
        "hwid": hwid
    }).encode("utf-8")

    for url in endpoints:
        try:
            req = urllib.request.Request(
                url,
                data=post_data,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "User-Agent": "FastCut-Desktop/1.0"
                }
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status == 200
        except Exception:
            continue
    return False


def reset_trial_guard():
    """Clears any recorded trial cooldown for testing."""
    try:
        f = _get_trial_file_path()
        if f.exists():
            f.unlink()
    except Exception:
        pass
    if winreg:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, "TrialRecord")
        except Exception:
            pass

# Automatically reset trial guard if limits are disabled during development
if not ENABLE_TRIAL_LIMITS:
    reset_trial_guard()

"""Register Language Sayer to start silently at every Windows login.

Uses the per-user ``HKCU\\...\\Run`` registry key (no administrator rights
needed) and launches via ``pythonw.exe`` so no console window appears.
"""

import os
import sys

APP_NAME = "LanguageSayer"
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _script_path():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "lang_sayer.py"))


def _windowless_python():
    """Path to pythonw.exe (no console) if available, else the current python."""
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return pyw if os.path.exists(pyw) else exe


def launch_command():
    return f'"{_windowless_python()}" "{_script_path()}" --tray'


def _require_windows():
    if sys.platform != "win32":
        raise RuntimeError("Autostart registration is only supported on Windows.")


def install():
    _require_windows()
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, launch_command())
    return launch_command()


def uninstall():
    _require_windows()
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, APP_NAME)
        return True
    except FileNotFoundError:
        return False


def is_installed():
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
        return True
    except FileNotFoundError:
        return False

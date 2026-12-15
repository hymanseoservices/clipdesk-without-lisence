"""Create Windows Desktop shortcut and Startup background launcher safely."""
import os
import subprocess
import tempfile


def main() -> None:
    app_dir = os.path.abspath(os.path.dirname(__file__)).rstrip("\\/")
    pyw = os.path.join(app_dir, ".venv", "Scripts", "pythonw.exe")
    if not os.path.isfile(pyw):
        pyw = os.path.join(app_dir, ".venv", "Scripts", "python.exe")
    main_py = os.path.join(app_dir, "main.py")
    ico = os.path.join(app_dir, "clipdesk.ico")

    # 1. Background auto-start on login
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        startup_dir = os.path.join(
            appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup"
        )
        os.makedirs(startup_dir, exist_ok=True)
        startup_vbs = os.path.join(startup_dir, "ClipDeskBackground.vbs")
        vbs_bg = (
            'Set WshShell = CreateObject("WScript.Shell")\r\n'
            f'WshShell.CurrentDirectory = "{app_dir}"\r\n'
            f'WshShell.Run """{pyw}"" ""{main_py}"" --minimized", 0, False\r\n'
        )
        with open(startup_vbs, "w", encoding="utf-8") as f:
            f.write(vbs_bg)

    # 2. Desktop shortcut via Windows Shell SpecialFolders("Desktop")
    if os.name == "nt":
        mk_vbs = os.path.join(tempfile.gettempdir(), "clipdesk_mkshortcut.vbs")
        icon_line = f'sc.IconLocation = "{ico}"\r\n' if os.path.isfile(ico) else ""
        vbs_sc = (
            'Set sh = CreateObject("WScript.Shell")\r\n'
            'desk = sh.SpecialFolders("Desktop")\r\n'
            'Set sc = sh.CreateShortcut(desk & "\\ClipDesk Pro.lnk")\r\n'
            f'sc.TargetPath = "{pyw}"\r\n'
            f'sc.Arguments = Chr(34) & "{main_py}" & Chr(34)\r\n'
            f'sc.WorkingDirectory = "{app_dir}"\r\n'
            f"{icon_line}"
            "sc.Save\r\n"
        )
        with open(mk_vbs, "w", encoding="utf-8") as f:
            f.write(vbs_sc)
        try:
            subprocess.run(
                ["cscript", "//nologo", mk_vbs],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        finally:
            try:
                os.remove(mk_vbs)
            except OSError:
                pass


if __name__ == "__main__":
    main()

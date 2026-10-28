"""
Windows Controller - Real Windows Automation
متحكم ويندوز الحقيقي
"""

import os
import subprocess
import time
import ctypes
import shlex
import webbrowser
import shutil
from typing import Optional, List, Dict
from pathlib import Path

import pyautogui
import pygetwindow as gw
import psutil

from ..utils.logger import get_logger

logger = get_logger("windows_controller")

class WindowsController:
    """متحكم ويندوز الرئيسي"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.1

        self._initialized = True
        logger.info("Windows Controller initialized")

    # ===== فتح التطبيقات =====
    def open_application(self, app_name: str) -> bool:
        """فتح تطبيق"""
        try:
            logger.info(f"Opening application: {app_name}")

            # افتح الروابط באמצעות Windows' default browser, or the system browser.
            if app_name.lower().startswith(("https://", "http://")):
                if os.name == "nt":
                    os.startfile(app_name)
                    return True
                return bool(webbrowser.open(app_name, new=2))

            if os.name != "nt":
                logger.error("Windows application control requires Windows")
                return False

            # Windows URI handlers (Settings, Camera, Photos) use the shell
            # association API; never pass user text to a shell command.
            if app_name.startswith(("ms-", "microsoft.windows.")):
                os.startfile(app_name)
                return True

            # Launch one resolved executable only. Arguments are disallowed so
            # Telegram text cannot become PowerShell/cmd instructions.
            args = shlex.split(app_name, posix=False)
            if len(args) != 1:
                return False
            requested = args[0].strip('"')
            executable = self._resolve_executable(requested)
            if not executable or Path(executable).suffix.lower() != ".exe":
                logger.warning("Application is not a resolvable Windows executable")
                return False
            process = subprocess.Popen([executable], shell=False)
            time.sleep(0.2)
            exit_code = process.poll()
            if exit_code not in (None, 0):
                logger.error("Application process exited immediately: %s", args[0])
                return False

            logger.info("Application process started")
            return True

        except Exception as e:
            logger.error(f"Failed to open {app_name}: {e}")
            return False

    @staticmethod
    def _resolve_executable(requested: str) -> Optional[str]:
        """Resolve an executable by path, PATH, or the Windows App Paths registry."""
        candidate = Path(requested)
        if candidate.is_file():
            return str(candidate.resolve())
        found = shutil.which(requested)
        if found:
            return found
        if os.name != "nt":
            return None
        try:
            import winreg

            executable_name = requested if requested.lower().endswith(".exe") else requested + ".exe"
            registry_keys = (
                rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{executable_name}",
                rf"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\{executable_name}",
            )
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                for key_path in registry_keys:
                    try:
                        with winreg.OpenKey(hive, key_path) as key:
                            registered = winreg.QueryValue(key, None).strip('"')
                        if Path(registered).is_file():
                            return registered
                    except OSError:
                        continue
        except (ImportError, OSError):
            return None
        return None

    def close_application(self, app_name: str) -> bool:
        """Request a normal window close; never force-terminate unsaved work."""
        try:
            if os.name != "nt" or not app_name:
                return False
            logger.info("Requesting application close")
            process_ids = set()
            for proc in psutil.process_iter(['pid', 'name']):
                try:
                    process_name = Path(proc.info.get("name") or "").stem.lower()
                    target_name = Path(app_name).stem.lower()
                    if process_name == target_name or target_name in process_name:
                        process_ids.add(proc.info["pid"])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            sent_close = False
            for window in gw.getAllWindows():
                title = (window.title or "").strip().lower()
                if not title or title in {"program manager", "desktop"}:
                    continue
                process_id = ctypes.c_ulong()
                ctypes.windll.user32.GetWindowThreadProcessId(
                    int(window._hWnd), ctypes.byref(process_id)
                )
                if process_id.value in process_ids:
                    window.close()
                    sent_close = True
                    break
            return sent_close

        except Exception as e:
            logger.error(f"Failed to close {app_name}: {e}")
            return False

    # ===== إدارة النوافذ =====
    def minimize_window(self) -> bool:
        """تصغير النافذة النشطة"""
        try:
            window = gw.getActiveWindow()
            if window:
                window.minimize()
                return True
            return False
        except Exception as e:
            logger.error(f"Minimize error: {e}")
            return False

    def maximize_window(self) -> bool:
        """تكبير النافذة النشطة"""
        try:
            window = gw.getActiveWindow()
            if window:
                window.maximize()
                return True
            return False
        except Exception as e:
            logger.error(f"Maximize error: {e}")
            return False

    def close_window(self) -> bool:
        """إغلاق النافذة النشطة"""
        try:
            window = gw.getActiveWindow()
            if window:
                window.close()
                return True
            return False
        except Exception as e:
            logger.error(f"Close window error: {e}")
            return False

    def get_active_window_title(self) -> str:
        """الحصول على عنوان النافذة النشطة"""
        try:
            window = gw.getActiveWindow()
            return window.title if window else "Unknown"
        except:
            return "Unknown"

    def list_windows(self) -> List[Dict]:
        """قائمة النوافذ المفتوحة"""
        try:
            windows = []
            for window in gw.getAllWindows():
                if window.title:
                    windows.append({
                        "title": window.title,
                        "handle": window._hWnd,
                        "is_active": window.isActive
                    })
            return windows
        except Exception as e:
            logger.error(f"List windows error: {e}")
            return []

    # ===== التحكم بالصوت =====
    def volume_up(self):
        """رفع الصوت"""
        try:
            for _ in range(5):
                pyautogui.press("volumeup")
            return True
        except Exception as e:
            logger.error(f"Volume up error: {e}")
            return False

    def volume_down(self):
        """خفض الصوت"""
        try:
            for _ in range(5):
                pyautogui.press("volumedown")
            return True
        except Exception as e:
            logger.error(f"Volume down error: {e}")
            return False

    def volume_mute(self):
        """كتم الصوت"""
        try:
            pyautogui.press("volumemute")
            return True
        except Exception as e:
            logger.error(f"Mute error: {e}")
            return False

    def stop_media(self) -> bool:
        """Send the standard media pause/stop key on Windows."""
        try:
            if os.name != "nt":
                return False
            pyautogui.press("playpause")
            return True
        except Exception as e:
            logger.error(f"Stop media error: {e}")
            return False

    # ===== لقطات الشاشة =====
    def take_screenshot(self, save_path: Optional[str] = None) -> str:
        """التقاط لقطة شاشة"""
        try:
            if not save_path:
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                save_path = str(Path(__file__).parent.parent / "screenshots" / f"screenshot_{timestamp}.png")

            screenshot = pyautogui.screenshot()
            screenshot.save(save_path)

            logger.info(f"Screenshot saved: {save_path}")
            return save_path

        except Exception as e:
            logger.error(f"Screenshot error: {e}")
            return ""

    # ===== التحكم بالنظام =====
    def lock_computer(self) -> bool:
        """قفل الكمبيوتر"""
        try:
            if os.name != "nt":
                return False
            ctypes.windll.user32.LockWorkStation()
            return True
        except Exception as e:
            logger.error(f"Lock error: {e}")
            return False

    def shutdown(self, delay: int = 30) -> bool:
        """إيقاف التشغيل"""
        try:
            if os.name != "nt":
                return False
            result = subprocess.run(
                ["shutdown", "/s", "/t", str(max(0, int(delay)))],
                check=False,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                logger.error("Shutdown command failed: %s", result.stderr.strip())
                return False
            return True
        except Exception as e:
            logger.error(f"Shutdown error: {e}")
            return False

    def restart(self, delay: int = 30) -> bool:
        """إعادة التشغيل"""
        try:
            if os.name != "nt":
                return False
            result = subprocess.run(
                ["shutdown", "/r", "/t", str(max(0, int(delay)))],
                check=False,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                logger.error("Restart command failed: %s", result.stderr.strip())
                return False
            return True
        except Exception as e:
            logger.error(f"Restart error: {e}")
            return False

    def cancel_shutdown(self) -> bool:
        """إلغاء إيقاف التشغيل"""
        try:
            if os.name != "nt":
                return False
            result = subprocess.run(["shutdown", "/a"], check=False, capture_output=True, text=True)
            if result.returncode != 0:
                logger.error("Cancel shutdown failed: %s", result.stderr.strip())
                return False
            return True
        except Exception as e:
            logger.error(f"Cancel shutdown error: {e}")
            return False

    # ===== الملفات والمجلدات =====
    def open_folder(self, path: str) -> bool:
        """فتح مجلد"""
        try:
            if os.name == "nt" and os.path.exists(path):
                os.startfile(path)
                return True
            else:
                logger.warning(f"Path does not exist: {path}")
                return False
        except Exception as e:
            logger.error(f"Open folder error: {e}")
            return False

    def copy_file(self, source: str, destination: str) -> bool:
        """Copy one file without overwriting an existing destination."""
        try:
            source_path = Path(source).expanduser()
            destination_path = Path(destination).expanduser()
            if not source_path.is_file() or destination_path.exists():
                return False
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, destination_path)
            return destination_path.is_file()
        except Exception as e:
            logger.error(f"Copy file error: {e}")
            return False

    def delete_file(self, path: str) -> bool:
        """Delete a regular file only; directory removal is intentionally unsupported."""
        try:
            target = Path(path).expanduser()
            if not target.is_file() or target.is_symlink():
                return False
            target.unlink()
            return not target.exists()
        except Exception as e:
            logger.error(f"Delete file error: {e}")
            return False

    def open_file(self, path: str) -> bool:
        """فتح ملف"""
        try:
            if os.name == "nt" and os.path.exists(path):
                os.startfile(path)
                return True
            else:
                logger.warning(f"File does not exist: {path}")
                return False
        except Exception as e:
            logger.error(f"Open file error: {e}")
            return False

    def search_files(self, query: str, search_path: str = "C:\\") -> List[str]:
        """البحث عن ملفات"""
        results = []
        if os.name != "nt":
            logger.error("Windows file search requires Windows")
            return results
        try:
            for root, dirs, files in os.walk(search_path):
                # تجنب مجلدات النظام
                dirs[:] = [d for d in dirs if not d.startswith('$') and d not in ['Windows', 'Program Files', 'Program Files (x86)', 'AppData']]

                for file in files:
                    if query.lower() in file.lower():
                        results.append(os.path.join(root, file))
                        if len(results) >= 20:  # حد أقصى
                            return results
        except Exception as e:
            logger.error(f"Search error: {e}")

        return results

    def create_file(self, path: str, content: str = "") -> bool:
        """إنشاء ملف"""
        try:
            target = Path(path).expanduser()
            if target.exists():
                return False
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, 'x', encoding='utf-8') as f:
                f.write(content)
            return target.is_file()
        except Exception as e:
            logger.error(f"Create file error: {e}")
            return False

    def get_system_info(self) -> Dict:
        """معلومات النظام"""
        try:
            return {
                "cpu_percent": psutil.cpu_percent(),
                "memory_percent": psutil.virtual_memory().percent,
                "disk_percent": psutil.disk_usage(
                    f"{os.getenv('SystemDrive', 'C:')}\\"
                    if os.name == "nt" else str(Path.home().anchor or "/")
                ).percent,
                "active_window": self.get_active_window_title(),
                "running_processes": len(psutil.pids())
            }
        except Exception as e:
            logger.error(f"System info error: {e}")
            return {}

# Singleton
windows_controller = WindowsController()

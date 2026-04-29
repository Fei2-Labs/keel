"""Code execution helpers."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import time


def _smart_format(text: str, max_len: int = 600, sep: str = "\n[omitted]\n") -> str:
    if len(text) < max_len + len(sep) * 2:
        return text
    return f"{text[: max_len // 2]}{sep}{text[-max_len // 2:]}"


def run(code: str, code_type: str = "python", timeout: int = 60, cwd: str | None = None, stop_signal: list | None = None):
    stop_signal = stop_signal if stop_signal is not None else []
    cwd = cwd or os.getcwd()
    preview = (code[:60].replace("\n", " ") + "...") if len(code) > 60 else code.strip()
    yield f"[Action] Running {code_type} in {os.path.basename(cwd)}: {preview}\n"

    temp_path = None
    if code_type in ("python", "py"):
        with tempfile.NamedTemporaryFile(suffix=".ai.py", delete=False, mode="w", encoding="utf-8") as handle:
            handle.write(code)
            temp_path = handle.name
        command = [sys.executable, "-X", "utf8", "-u", temp_path]
    elif code_type in ("powershell", "ps1", "pwsh"):
        command = ["powershell", "-NoProfile", "-NonInteractive", "-Command", code]
    elif code_type in ("bash", "sh", "shell"):
        command = ["bash", "-c", code]
    else:
        return {"status": "error", "msg": f"Unsupported type: {code_type}"}

    full_stdout: list[str] = []

    def reader(proc):
        try:
            for line_bytes in iter(proc.stdout.readline, b""):
                try:
                    line = line_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    line = line_bytes.decode("utf-8", errors="ignore")
                full_stdout.append(line)
                try:
                    print(line, end="")
                except Exception:
                    pass
        except Exception:
            pass

    try:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0, cwd=cwd)
        start = time.time()
        thread = threading.Thread(target=reader, args=(proc,), daemon=True)
        thread.start()
        while thread.is_alive():
            if time.time() - start > timeout or stop_signal:
                proc.kill()
                full_stdout.append("\n[killed: timeout or stop]" if not stop_signal else "\n[killed: stopped]")
                break
            time.sleep(1)
        thread.join(timeout=1)
        rc = proc.poll()
        stdout = "".join(full_stdout)
        status = "success" if rc == 0 else "error"
        icon = "OK" if rc == 0 else "FAIL"
        snippet = _smart_format(stdout, 600)
        yield f"[Status] {icon} exit={rc}\n[Stdout]\n{snippet}\n"
        return {"status": status, "stdout": _smart_format(stdout, 10000), "exit_code": rc}
    except Exception as exc:
        try:
            proc.kill()
        except Exception:
            pass
        return {"status": "error", "msg": str(exc)}
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass

import shutil
import subprocess
from ..errors import MediaError

class CommandRunner:
    def __init__(self, timeout: float = 300):
        self.timeout = timeout

    def run(self, tool: str, *args: str, capture_stderr: bool = False) -> str:
        executable = shutil.which(tool)
        if not executable:
            raise MediaError(f"{tool} not found on PATH")
        try:
            result = subprocess.run([executable, *args], capture_output=True,
                                    text=True, encoding="utf-8", errors="replace",
                                    timeout=self.timeout, check=True, stdin=subprocess.DEVNULL)
            return result.stderr if capture_stderr else result.stdout
        except subprocess.TimeoutExpired as exc:
            raise MediaError(f"{tool} timed out") from exc
        except subprocess.CalledProcessError as exc:
            raise MediaError(f"{tool} failed: {exc.stderr[-1000:]}") from exc
        except OSError as exc:
            raise MediaError(f"Could not launch {tool}") from exc

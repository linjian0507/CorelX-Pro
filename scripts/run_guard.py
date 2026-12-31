"""Auto-restart watchdog daemon for CorelX-Pro MCP HTTP server (restarts within 5s on crash)."""
import subprocess
import sys
import time


def main():
    extra = sys.argv[1:]
    cmd = [sys.executable, "-m", "corelx.mcp_http", *extra]
    print(f"[guard] Starting CorelX-Pro watchdog: {' '.join(cmd)}", flush=True)
    while True:
        try:
            proc = subprocess.Popen(cmd)
            code = proc.wait()
            print(f"[guard] Server exited with code {code}; restarting in 5s...", flush=True)
        except KeyboardInterrupt:
            print("[guard] Stopping watchdog.", flush=True)
            try:
                proc.terminate()
                proc.wait(timeout=10)
            except Exception:
                pass
            return 0
        time.sleep(5)


if __name__ == "__main__":
    raise SystemExit(main())

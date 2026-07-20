import os
import signal
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
BACKEND_VENV_DIR = BACKEND_DIR / ".venv"
BACKEND_PORT = 8011
FRONTEND_PORT = 5176
FRONTEND_URL = f"http://127.0.0.1:{FRONTEND_PORT}/"
BACKEND_HEALTH_URL = f"http://127.0.0.1:{BACKEND_PORT}/health"
STARTUP_ERROR_LOG = ROOT_DIR / "autolab_startup_error.log"


def is_windows() -> bool:
    return os.name == "nt"


def venv_python() -> Path:
    if is_windows():
        return BACKEND_VENV_DIR / "Scripts" / "python.exe"
    return BACKEND_VENV_DIR / "bin" / "python"


def npm_command() -> str:
    return "npm.cmd" if is_windows() else "npm"


def run_checked(command, cwd: Path, env=None) -> None:
    print(f"[setup] {' '.join(map(str, command))}")
    subprocess.check_call(command, cwd=str(cwd), env=env)


def pip_install_env():
    env = os.environ.copy()
    for key in [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
        "PIP_PROXY",
        "pip_proxy",
    ]:
        env.pop(key, None)
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    return env


def install_backend_requirements(python_path: Path) -> None:
    attempts = [
        [
            str(python_path),
            "-m",
            "pip",
            "--isolated",
            "install",
            "-r",
            "requirements.txt",
            "--proxy=",
        ],
        [
            str(python_path),
            "-m",
            "pip",
            "--isolated",
            "install",
            "-r",
            "requirements.txt",
            "--proxy=",
            "-i",
            "https://pypi.tuna.tsinghua.edu.cn/simple",
            "--trusted-host",
            "pypi.tuna.tsinghua.edu.cn",
        ],
        [
            str(python_path),
            "-m",
            "pip",
            "--isolated",
            "install",
            "-r",
            "requirements.txt",
            "--proxy=",
            "-i",
            "https://mirrors.aliyun.com/pypi/simple",
            "--trusted-host",
            "mirrors.aliyun.com",
        ],
        [
            str(python_path),
            "-m",
            "pip",
            "--isolated",
            "install",
            "-r",
            "requirements.txt",
            "--proxy=",
            "--trusted-host",
            "pypi.org",
            "--trusted-host",
            "files.pythonhosted.org",
        ],
    ]

    last_error = None
    install_env = pip_install_env()
    for index, command in enumerate(attempts, start=1):
        try:
            print(f"[setup] installing backend requirements, attempt {index}/{len(attempts)}")
            run_checked(command, BACKEND_DIR, env=install_env)
            return
        except subprocess.CalledProcessError as exc:
            last_error = exc
            print(f"[setup] pip install attempt {index} failed with code {exc.returncode}")

    raise RuntimeError(
        "failed to install backend requirements in backend/.venv. "
        "This is usually a network, SSL, or package-index access problem."
    ) from last_error


def backend_requirements_available(python_path: Path) -> bool:
    command = [
        str(python_path),
        "-c",
        "import fastapi, uvicorn, pydantic, multipart, pandas, sklearn, openpyxl, yaml",
    ]
    try:
        subprocess.check_call(command, cwd=str(BACKEND_DIR))
        return True
    except subprocess.CalledProcessError:
        return False


def ensure_backend_env() -> None:
    if not BACKEND_VENV_DIR.exists():
        print("[setup] creating backend virtual environment")
        run_checked([sys.executable, "-m", "venv", str(BACKEND_VENV_DIR)], BACKEND_DIR)

    python_path = venv_python()
    if not python_path.exists():
        raise RuntimeError(f"backend venv python not found: {python_path}")

    print(f"[setup] using backend venv python: {python_path}")
    if backend_requirements_available(python_path):
        print("[setup] backend requirements already available")
    else:
        install_backend_requirements(python_path)


def ensure_frontend_env() -> None:
    if not (FRONTEND_DIR / "node_modules").exists():
        print("[setup] installing frontend dependencies")
        run_checked([npm_command(), "install"], FRONTEND_DIR)
    else:
        print("[setup] frontend node_modules already exists")


def process_creation_kwargs():
    if is_windows():
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def start_backend() -> subprocess.Popen:
    python_path = venv_python()
    command = [
        str(python_path),
        "-m",
        "uvicorn",
        "app.main:app",
        "--port",
        str(BACKEND_PORT),
    ]
    print(f"[run] backend using {python_path}")
    print(f"[run] backend on http://127.0.0.1:{BACKEND_PORT}")
    return subprocess.Popen(command, cwd=str(BACKEND_DIR), **process_creation_kwargs())


def start_frontend() -> subprocess.Popen:
    command = [
        npm_command(),
        "run",
        "dev",
        "--",
        "--host",
        "127.0.0.1",
        "--port",
        str(FRONTEND_PORT),
    ]
    print(f"[run] frontend on {FRONTEND_URL}")
    return subprocess.Popen(command, cwd=str(FRONTEND_DIR), **process_creation_kwargs())


def wait_for_url(url: str, timeout_seconds: int = 60) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if 200 <= response.status < 300:
                    return True
        except Exception:
            time.sleep(1)
    return False


def url_is_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return 200 <= response.status < 300
    except Exception:
        return False


def port_is_listening(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex((host, port)) == 0


def stop_process(process: subprocess.Popen, name: str) -> None:
    if process.poll() is not None:
        return

    print(f"[stop] stopping {name}")
    try:
        if is_windows():
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
    except Exception:
        process.terminate()

    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        print(f"[stop] killing {name}")
        process.kill()


def main() -> int:
    backend_process = None
    frontend_process = None

    try:
        ensure_backend_env()
        ensure_frontend_env()
        if url_is_ready(BACKEND_HEALTH_URL):
            print(f"[run] backend already available at {BACKEND_HEALTH_URL}; reusing it")
        elif port_is_listening("127.0.0.1", BACKEND_PORT):
            raise RuntimeError(
                f"port {BACKEND_PORT} is already in use, but {BACKEND_HEALTH_URL} did not return 2xx. "
                "Stop the process occupying this port or change BACKEND_PORT in run_autolab.py."
            )
        else:
            backend_process = start_backend()
            if not wait_for_url(BACKEND_HEALTH_URL):
                raise RuntimeError(f"backend did not become ready: {BACKEND_HEALTH_URL}")

        if url_is_ready(FRONTEND_URL):
            print(f"[run] frontend already available at {FRONTEND_URL}; reusing it")
        elif port_is_listening("127.0.0.1", FRONTEND_PORT):
            raise RuntimeError(
                f"port {FRONTEND_PORT} is already in use, but {FRONTEND_URL} did not return 2xx. "
                "Stop the process occupying this port or change FRONTEND_PORT in run_autolab.py."
            )
        else:
            frontend_process = start_frontend()
            if not wait_for_url(FRONTEND_URL):
                raise RuntimeError(f"frontend did not become ready: {FRONTEND_URL}")

        print(f"[ready] opening {FRONTEND_URL}")
        webbrowser.open(FRONTEND_URL)

        if backend_process is None and frontend_process is None:
            print("[ready] AutoLab is already running; opened the existing workspace.")
            return 0

        print("[ready] AutoLab P0 is running. Stop this Python script to shut down child processes.")
        while True:
            if backend_process is not None and backend_process.poll() is not None:
                raise RuntimeError(f"backend exited with code {backend_process.returncode}")
            if frontend_process is not None and frontend_process.poll() is not None:
                raise RuntimeError(f"frontend exited with code {frontend_process.returncode}")
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n[stop] received keyboard interrupt")
        return 0
    except Exception as exc:
        details = traceback.format_exc()
        print(f"[error] {exc}", flush=True)
        print(details, flush=True)
        try:
            STARTUP_ERROR_LOG.write_text(details, encoding="utf-8")
            print(f"[error] details saved to {STARTUP_ERROR_LOG}", flush=True)
        except OSError:
            pass
        return 1
    finally:
        if frontend_process is not None:
            stop_process(frontend_process, "frontend")
        if backend_process is not None:
            stop_process(backend_process, "backend")


if __name__ == "__main__":
    raise SystemExit(main())






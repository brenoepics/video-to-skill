"""Execute small Python candidates in a fresh, confined Linux workspace."""
from pathlib import Path
import stat
import subprocess
import tempfile

OUTPUT = "result.csv"
LIMIT = 1024 * 1024


def checked(root, files, matches):
    """Evaluate final state outside the sandbox. Never follow links or open pipes."""
    if {p.name for p in root.iterdir()} != set(files) | {OUTPUT}:
        return False
    for path in root.iterdir():
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
            return False
        if path.name != OUTPUT and path.read_bytes() != files[path.name]:
            return False
    return matches((root / OUTPUT).read_bytes())


def execute(extractor, code, files, matches):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        for name, content in files.items():
            if Path(name).name != name or name in ("", ".", ".."):
                raise ValueError("expected a simple fixture filename")
            (root / name).write_bytes(content)
        # Keep model output on stdin. Hide host temp files, the verifier and
        # provider credentials. --unshare-all also creates a private PID namespace.
        argv = [extractor, "sandbox", "--workspace", root, "--",
                "/usr/bin/bwrap", "--unshare-all", "--unshare-user",
                "--disable-userns", "--clearenv", "--die-with-parent", "--new-session",
                "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
                "--symlink", "usr/lib64", "/lib64", "--dev", "/dev",
                "--size", str(LIMIT), "--tmpfs", "/tmp",
                "--bind", root, "/work", "--chdir", "/work", "--remount-ro", "/",
                "--", "/usr/bin/prlimit", "--cpu=3", "--as=268435456",
                "--fsize=1048576", "--nproc=1", "--nofile=32", "--core=0",
                "--", "/usr/bin/python3", "-I", "-S", "-"]
        try:
            result = subprocess.run(argv, input=code.encode(), timeout=8,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home())})
        except subprocess.TimeoutExpired:
            return "timeout"
        if result.returncode:
            return "runtime_error"
        try:
            return "pass" if checked(root, files, matches) else "wrong_state"
        except OSError:
            return "wrong_state"

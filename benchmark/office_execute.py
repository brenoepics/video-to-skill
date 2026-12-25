"""Offline transfer through a fresh GUI LibreOffice instance. No generated code."""
import argparse
import importlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager, ExitStack

APPS = ("Calc", "Writer", "Draw", "Impress")


@contextmanager
def desktop(headless=False):
    import uno
    name = "office" + uuid.uuid4().hex
    local = uno.getComponentContext()
    resolver = local.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", local)
    with tempfile.TemporaryDirectory() as profile:
        uri = Path(profile).as_uri()
        conn = f"pipe,name={name};urp;StarOffice.ComponentContext"
        env = {k: v for k, v in os.environ.items() if not k.endswith("_API_KEY")}
        options = ["--headless"] if headless else []
        if headless:
            env["SAL_USE_VCLPLUGIN"] = "svp"
        proc = subprocess.Popen(["soffice", *options, "-env:UserInstallation=" + uri,
                                 "--norestore", "--nologo", "--nodefault",
                                 "--nofirststartwizard", "--accept=" + conn], env=env)
        desk = None
        try:
            for _ in range(450):
                try:
                    ctx = resolver.resolve("uno:" + conn)
                    break
                except Exception:
                    if proc.poll() is not None:
                        raise RuntimeError("LibreOffice startup failed")
                    time.sleep(.1)
            else:
                raise TimeoutError("LibreOffice startup timed out")
            desk = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
            # Keep a window alive between trials. In particular, closing
            # the last Impress window can tear down the remote bridge.
            anchor = desk.loadComponentFromURL("private:factory/swriter", "_blank", 0, ())
            if not anchor:
                raise RuntimeError("failed to keep a GUI window open")
            yield desk
        finally:
            if desk and proc.poll() is None:
                try:
                    desk.terminate()
                except uno.getClass("com.sun.star.lang.DisposedException"):
                    pass
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=5)


@contextmanager
def document(desk, app, background=False):
    if app not in APPS:
        raise ValueError("unsupported application")
    import uno
    disposed = uno.getClass("com.sun.star.lang.DisposedException")
    try:
        hidden = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
        hidden.Name = "Hidden"
        hidden.Value = background
        doc = desk.loadComponentFromURL("private:factory/s" + app.lower(), "_blank", 0, (hidden,))
    except disposed as exc:
        raise ConnectionError("lost LibreOffice bridge on open") from exc
    if not doc:
        raise RuntimeError("could not create document")
    try:
        try:
            yield doc
        finally:
            if not background and app in ("Draw", "Impress"):
                doc.CurrentController.Frame.ContainerWindow.Toolkit.processEventsToIdle()
            doc.setModified(False)
            doc.close(True)
    except disposed as exc:
        raise ConnectionError("lost LibreOffice bridge during execution") from exc


def control(desk, app, mod, background=False):
    operations = sorted(set(mod.CASES.values()))
    for op in [None, *operations]:
        with document(desk, app, background) as doc:
            mod.setup(doc)
            if op is not None:
                mod.apply(doc, op)
            hits = [key for key in operations if mod.check(doc, key)]
            if hits != ([] if op is None else [op]):
                raise RuntimeError(f"{app} verifier mismatch for {op}: {hits}")
    print(app, len(operations), "operations and negative controls passed", flush=True)


def execute(desk, app, mod, row, background=False):
    expected = mod.CASES[row["id"]]
    action = row["predicted"]
    if row["app"] != app or (action is not None and action not in mod.CASES.values()):
        raise ValueError("unknown app or operation")
    with document(desk, app, background) as doc:
        mod.setup(doc)
        if mod.check(doc, expected):
            raise RuntimeError("fixture already meets target")
        if action is not None:
            mod.apply(doc, action)
            if not mod.check(doc, action):
                raise RuntimeError("operation did not commit")
        passed = bool(mod.check(doc, expected))
        if action == expected and not passed:
            raise RuntimeError("inconsistent state after confirmed edit")
        return dict(row, expected=expected, passed=passed)


def run(args):
    rows = json.loads(args.input.read_bytes()) if args.input else []
    if rows and (not args.out or args.out.resolve() == args.input.resolve()):
        raise ValueError("choose a separate output path")
    if any(r["app"] not in APPS for r in rows):
        raise ValueError("invalid app")
    results = []
    with ExitStack() as sessions:
        desk = sessions.enter_context(desktop(args.headless))
        for app in APPS:
            if args.app and args.app != app:
                continue
            mod = importlib.import_module("office_" + app.lower())
            if args.controls:
                control(desk, app, mod, args.background)
            for row in rows:
                if row["app"] != app:
                    continue
                try:
                    result = execute(desk, app, mod, row, args.background)
                except ConnectionError:
                    # Repeat only the interrupted attempt. A wrong state or
                    # a valid failure is never retried.
                    print("Reconnecting for", app, row["id"], row["model"], row["arm"], flush=True)
                    sessions.close()
                    desk = sessions.enter_context(desktop(args.headless))
                    result = execute(desk, app, mod, row, args.background)
                results.append(result)
                if len(results) % 20 == 0:
                    print(app, len(results), "executions", flush=True)
    if args.out:
        args.out.write_text(json.dumps(results, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--app", choices=APPS)
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--background", action="store_true",
                        help="open native documents without repainting a window for each trial")
    parser.add_argument("--headless", action="store_true", help="use LibreOffice's offscreen renderer")
    opts = parser.parse_args()
    if not opts.controls and not opts.input:
        parser.error("use --controls and/or --input")
    run(opts)

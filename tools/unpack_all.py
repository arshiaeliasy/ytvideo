"""Install edge-tts + deps into a fresh directory by unpacking wheels by hand.

pkg_resources-free: we only need importable modules, not entry-point metadata.
"""
import os
import shutil
import zipfile

WHEELS = r"~\Desktop\ytvideo\wheels"
DEST = r"~\Desktop\ytvideo\libs"

shutil.rmtree(DEST, ignore_errors=True)
os.makedirs(DEST, exist_ok=True)

wheels = sorted(f for f in os.listdir(WHEELS) if f.endswith(".whl"))
print("wheels found:", len(wheels))

total = 0
failed = []
for name in wheels:
    path = os.path.join(WHEELS, name)
    try:
        z = zipfile.ZipFile(path)
    except Exception as exc:  # noqa: BLE001
        failed.append(f"{name}: cannot open: {exc}")
        continue
    n = 0
    for info in z.infolist():
        if info.is_dir():
            continue
        # keep only importable payloads; drop dist-info metadata
        if ".dist-info/" in info.filename or info.filename.endswith("/"):
            continue
        target = os.path.join(DEST, info.filename)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        try:
            with z.open(info) as src, open(target, "wb") as out:
                out.write(src.read())
            n += 1
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{info.filename}: {type(exc).__name__}: {exc}")
    total += n
    print(f"  {name}: {n} files")

print("total files:", total)
print("failures:", len(failed))
for f in failed[:20]:
    print("  ", f)

"""Extract edge-tts wheel by hand: pip's extractor left the package dir empty."""
import zipfile
import os

WHEEL = r"~\Desktop\ytvideo\wheels\edge_tts-7.3.1-py3-none-any.whl"
DEST = r"~\Desktop\ytvideo\pylibs"

z = zipfile.ZipFile(WHEEL)
extracted = 0
failed = []
for info in z.infolist():
    target = os.path.join(DEST, info.filename)
    if info.is_dir():
        os.makedirs(target, exist_ok=True)
        continue
    os.makedirs(os.path.dirname(target), exist_ok=True)
    try:
        with z.open(info) as src, open(target, "wb") as out:
            out.write(src.read())
        extracted += 1
    except Exception as exc:  # noqa: BLE001
        failed.append(f"{info.filename}: {type(exc).__name__}: {exc}")

print("extracted:", extracted)
print("failed:", len(failed))
for f in failed:
    print("  ", f)

import zipfile

WHEEL = r"~\Desktop\ytvideo\wheels\edge_tts-7.3.1-py3-none-any.whl"

z = zipfile.ZipFile(WHEEL)
names = z.namelist()
print("entries:", len(names))
for n in names:
    print("  ", n, z.getinfo(n).file_size)

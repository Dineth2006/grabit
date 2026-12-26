"""Bundle a checked RPM and the minimum information a tester needs."""
from pathlib import Path
import hashlib
import sys
from zipfile import ZipFile

source = Path(__file__).resolve().parent
rpm = Path(sys.argv[1]).resolve()
checksum = rpm.with_name(rpm.name + ".sha256")
with rpm.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
if checksum.read_text().strip() != f"{digest}  {rpm.name}":
    raise SystemExit("RPM checksum mismatch")

kit = rpm.parent.parent / f"{rpm.stem}-tester.zip"
with ZipFile(kit, "w") as archive:
    for item in [rpm, checksum, source / "TESTING.md", source / "diagnostics.sh", source / "sample.py"]:
        archive.write(item, item.name)
with ZipFile(kit) as archive:
    if archive.testzip():
        raise SystemExit("Tester archive failed validation")
    with archive.open(rpm.name) as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise SystemExit("Packaged RPM checksum mismatch")
print(kit)
print("RPM SHA-256", digest)

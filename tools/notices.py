"""Stage installed dependency notices alongside the Windows application."""
from importlib.metadata import distribution
from pathlib import Path
import sys

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def collect(dest):
    dest.mkdir(parents=True, exist_ok=True)
    pending = [Requirement(line) for line in Path("requirements.txt").read_text().splitlines()
               if line.strip() and not line.startswith("#")]
    pending.append(Requirement("pyinstaller"))
    inventory = set()
    notices = {}
    seen = set()
    while pending:
        req = pending.pop()
        name = canonicalize_name(req.name)
        key = name, frozenset(req.extras)
        if key in seen:
            continue
        seen.add(key)
        package = distribution(name)
        inventory.add(f"{name}=={package.version}")
        for raw in package.requires or []:
            child = Requirement(raw)
            if not child.marker or any(child.marker.evaluate({"extra": extra})
                                       for extra in {"", *req.extras}):
                pending.append(child)
        for item in package.files or []:
            # Only node.exe is bundled. npm and its dependencies stay behind.
            if "node_modules" in item.parts or item.suffix.lower() in (".js", ".py"):
                continue
            if not item.name.lower().startswith(("license", "licence", "copying", "notice", "authors")):
                continue
            source = Path(package.locate_file(item))
            if ".." in item.parts or item.is_absolute() or not source.is_file():
                continue
            notices[f"{name} / {item}"] = source.read_text(encoding="utf-8-sig")
    with (dest / "dependency-notices.txt").open("w", encoding="utf8") as out:
        for title, body in sorted(notices.items()):
            out.write(f"===== {title} =====\n\n{body}\n\n")
    (dest / "versions.txt").write_text("\n".join(sorted(inventory)) + "\n", encoding="utf8")
    (dest / "Python-LICENSE.txt").write_bytes((Path(sys.base_prefix) / "LICENSE.txt").read_bytes())


if __name__ == "__main__":
    collect(Path("build/release/licenses"))

"""Create a reviewable source bundle, excluding runtime/models and private planning notes."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parents[1]
output = root / "dist" / "horizon-agent-demo.zip"
output.parent.mkdir(exist_ok=True)
directories = ["horizon", "tests", "docs", "eval", "scripts", ".github"]
files = [
    "README.md",
    "report.md",
    "pyproject.toml",
    "uv.lock",
    "Dockerfile",
    ".dockerignore",
    ".gitignore",
    ".gitattributes",
    "Start Demo.cmd",
    "Start Replay.cmd",
]
paths = [root / name for name in files]
for directory in directories:
    paths.extend(p for p in (root / directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
    for path in sorted(paths):
        archive.write(path, Path("horizon-agent-demo") / path.relative_to(root))
with ZipFile(output) as archive:
    assert archive.testzip() is None
print(f"Created {output} ({output.stat().st_size:,} bytes)")

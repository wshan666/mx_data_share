import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FILES_TO_SCAN = [
    ROOT / "build_page_v2.py",
    ROOT / "panel.html",
]


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def check_no_mojibake_markers() -> None:
    bad = []
    for path in FILES_TO_SCAN:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if "??" in line and "?? " not in line and "?? -" not in line:
                bad.append(f"{path.name}:{lineno}: {line.strip()[:160]}")
    if bad:
        fail("mojibake marker found:\n" + "\n".join(bad[:20]))


def extract_inline_scripts(html: str) -> str:
    scripts = []
    pos = 0
    while True:
        start = html.find("<script", pos)
        if start < 0:
            break
        tag_end = html.find(">", start)
        if tag_end < 0:
            break
        tag = html[start : tag_end + 1]
        end = html.find("</script>", tag_end + 1)
        if end < 0:
            break
        if "src=" not in tag:
            scripts.append(html[tag_end + 1 : end])
        pos = end + len("</script>")
    return "\n".join(scripts)


def check_inline_script_syntax() -> None:
    node = shutil.which("node")
    if not node:
        print("WARN: node not found; skipped inline script syntax check")
        return
    panel = ROOT / "panel.html"
    if not panel.exists():
        return
    script = extract_inline_scripts(panel.read_text(encoding="utf-8"))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
        tmp.write(script)
        tmp_path = Path(tmp.name)
    try:
        result = subprocess.run([node, "--check", str(tmp_path)], text=True, capture_output=True)
        if result.returncode != 0:
            fail(result.stderr.strip() or "inline script syntax check failed")
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> None:
    check_no_mojibake_markers()
    check_inline_script_syntax()
    print("panel integrity ok")


if __name__ == "__main__":
    main()



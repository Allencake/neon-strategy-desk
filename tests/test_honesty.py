from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "venv", "runs", "__pycache__", ".pytest_cache", ".mypy_cache", "roh16"}
TEXT_SUFFIXES = {".py", ".md", ".html", ".css", ".js", ".yml", ".yaml", ".toml", ".txt"}
EXTRA_NAMES = {".gitignore", ".env.example"}

# Built by concatenation so this file does not itself contain the banned phrases.
BANNED = [
    "timo" + "joy",
    "Predi" + "cat_",
    "100" + ",000",
    "100" + "000",
    "$100" + "k",
    "38" + ".4%",
    "12" + ",480",
    "12" + "480",
    "稳" + "赚",
    "月入" + "十万",
    "保证" + "盈利",
]


def _files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in EXTRA_NAMES:
            yield path


def test_repo_does_not_invent_a_track_record():
    offenders = []
    for path in _files():
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for phrase in BANNED:
            if phrase.lower() in text:
                offenders.append(f"{path.relative_to(ROOT)} contains {phrase}")
    assert offenders == []


def test_readme_says_what_this_is_and_what_it_is_not():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for phrase in ("不是投资建议", "不会自动下单", "不承诺收益", "合成", "pytest", ".env.example"):
        assert phrase in readme
    assert "@" not in readme

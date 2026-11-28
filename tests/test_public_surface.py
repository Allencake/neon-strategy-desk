from pathlib import Path

from neon_desk.data import load_csv

ROOT = Path(__file__).resolve().parents[1]

DOC_NAMES = ("README.md", "how-it-works.md", "agents.md", "gates.md", "limitations.md")


def test_sample_csv_meets_the_bar_minimum():
    market = load_csv(ROOT / "examples" / "sample_bars.csv", "SAMPLE")
    assert market.source == "csv"
    assert market.symbol == "SAMPLE"
    assert len(market.close) >= 252
    assert market.dates[0] < market.dates[-1]
    assert market.close.min() > 0


def test_landing_files_are_present_and_linked():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    english = (ROOT / "README.en.md").read_text(encoding="utf-8")
    assert "docs/images/desk-desktop.png" in readme
    assert "docs/images/desk-desktop.png" in english
    for name in ("desk-desktop.png", "desk-empty.png", "desk-mobile.png"):
        image = ROOT / "docs" / "images" / name
        assert image.is_file()
        assert image.stat().st_size > 10_000
    script = ROOT / "scripts" / "demo.sh"
    assert "neon_desk run --demo" in script.read_text(encoding="utf-8")
    assert script.stat().st_mode & 0o111
    assert not (ROOT / "docs" / "how-it-works.md").exists()


def test_chinese_and_english_homepages_match():
    chinese = (ROOT / "README.md").read_text(encoding="utf-8")
    english = (ROOT / "README.en.md").read_text(encoding="utf-8")
    assert chinese.startswith("[中文](README.md)")
    assert english.startswith("[中文](README.md)")
    assert "README.en.md" in chinese
    assert "## English" not in chinese
    for phrase in (
        "Neon Strategy Desk + Gemini 4 Neon",
        "docs/images/desk-desktop.png",
        "七个智能体",
        "七道关卡",
        "docs/zh/agents.md",
        "docs/zh/gates.md",
        "docs/zh/limitations.md",
        "pytest",
        ".env.example",
    ):
        assert phrase in chinese
    for phrase in (
        "Neon Strategy Desk + Gemini 4 Neon",
        "docs/images/desk-desktop.png",
        "not financial advice",
        "does not place orders",
        "synthetic",
        "Seven agents",
        "Seven gates",
        "docs/en/agents.md",
        "docs/en/gates.md",
        "docs/en/limitations.md",
        "pytest",
        ".env.example",
        "demo",
    ):
        assert phrase in english
    assert len(english) > 4_000
    assert len(english) > len(chinese) * 0.7


def test_docs_and_examples_exist_in_both_languages():
    for name in DOC_NAMES:
        chinese = (ROOT / "docs" / "zh" / name).read_text(encoding="utf-8")
        english = (ROOT / "docs" / "en" / name).read_text(encoding="utf-8")
        assert len(chinese) > 500
        assert len(english) > 500
        assert len(english) > len(chinese) * 0.6
        assert "../en/" in chinese or name == "README.md" and "../en/README.md" in chinese
        assert "../zh/" in english or name == "README.md" and "../zh/README.md" in english
    zh_agents = (ROOT / "docs" / "zh" / "agents.md").read_text(encoding="utf-8")
    en_agents = (ROOT / "docs" / "en" / "agents.md").read_text(encoding="utf-8")
    assert "momentum_hunter" in zh_agents and "momentum_hunter" in en_agents
    zh_gates = (ROOT / "docs" / "zh" / "gates.md").read_text(encoding="utf-8")
    en_gates = (ROOT / "docs" / "en" / "gates.md").read_text(encoding="utf-8")
    for needle in ("0.50", "0.20", "0.95"):
        assert needle in zh_gates and needle in en_gates
    zh_example = (ROOT / "examples" / "README.md").read_text(encoding="utf-8")
    en_example = (ROOT / "examples" / "README.en.md").read_text(encoding="utf-8")
    assert "sample_bars.csv" in zh_example and "sample_bars.csv" in en_example
    assert "合成" in zh_example
    assert "synthetic" in en_example
    assert len(en_example) > len(zh_example) * 0.6

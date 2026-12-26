"""Static checks of the report's LaTeX source against the generated numbers, tables and figures."""
import re

from amm.setup import OVERLEAF

NUMBERS = dict(re.findall(r"\\defval\{([^}]+)\}\{(.*)\}\n", (OVERLEAF / "generated/numbers.tex").read_text()))
BIB = re.findall(r"^@\w+\{([^,]+),", (OVERLEAF / "references.bib").read_text(), re.M)


def source(name):
    """The file with comments removed and every \\input expanded."""
    text = re.sub(r"(?<!\\)%.*", "", (OVERLEAF / name).read_text())
    return re.sub(r"\\input\{([^}]+)\}", lambda m: source(m[1] + ".tex"), text)


TEX = source("R15922176_report.tex")
CAPTIONS = re.findall(r"\\caption\{((?:[^{}]|\{[^{}]*\})*)\}", TEX)
PARTS = r"(Requirement [123]|Bonus [1234])"


# --- the structure that the reader should see at a glance ------------------------------------------

def test_title_and_first_sentence():
    assert re.search(r"\\newcommand\{\\papertitle\}\{[^{}@]+@DeFi 2026: [^{}]+\}", TEX)
    assert "\n\\textbf{This report covers Topic A, " in TEX


def test_a_gray_box_opens_each_part():
    boxes = re.findall(r"\\task\{(Requirement \d|Bonus)\}", TEX)
    assert boxes == ["Requirement 1", "Requirement 2", "Requirement 3", "Bonus"]


def test_sections_and_captions_name_their_part():
    sections = re.findall(r"\\section\{([^}]*)\}", TEX)
    assert [s for s in sections if re.match(r"Requirement [123]: |Bonus: ", s)] == sections[1:5]
    bonus = re.findall(r"\\subsection\{(Bonus \d): ", TEX)
    assert bonus == ["Bonus 1", "Bonus 2", "Bonus 3", "Bonus 4"]
    assert CAPTIONS and all(re.match(PARTS, c) for c in CAPTIONS if "Each Part of the Assignment" not in c)


def test_floats_sit_in_the_part_they_name():
    here = None
    for section, sub, caption in re.findall(
            r"\\section\{([^}]*)\}|\\subsection\{([^}]*)\}|\\caption\{((?:[^{}]|\{[^{}]*\})*)\}", TEX):
        here = re.match(PARTS, section or sub)[0] if re.match(PARTS, section or sub) else here
        if re.match(PARTS, caption):
            assert re.match(PARTS, caption)[0] == here, caption


# --- what would break the build --------------------------------------------------------------------

def test_plain_ascii():
    assert not sorted({c for c in TEX if ord(c) > 126})


def test_values_exist_and_none_is_left_over():
    used = set(re.findall(r"\\val\{([^}#]+)\}", TEX))
    assert used and not used - set(NUMBERS)
    families = {k.rsplit("-", 1)[0] for k in used if k.rsplit("-", 1)[-1] in ("v2", "curve", "bal80", "bal20")}
    assert not [k for k in NUMBERS if k not in used and k.rsplit("-", 1)[0] not in families]


def test_figures_exist_and_all_are_used():
    figures = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", TEX)
    assert figures and all((OVERLEAF / f"{f}.pdf").stat().st_size > 1000 for f in figures)
    assert {f"figures/{p.stem}" for p in (OVERLEAF / "figures").iterdir()} == set(figures)


def test_generated_files_are_all_used():
    inputs = re.findall(r"\\input\{([^}]+)\}", (OVERLEAF / "R15922176_report.tex").read_text())
    assert {f"generated/{p.stem}" for p in (OVERLEAF / "generated").iterdir()} == set(inputs)


def test_labels_and_citations_resolve():
    labels = re.findall(r"\\label\{([^}]+)\}", TEX)
    assert len(labels) == len(set(labels))
    referred = set(re.findall(r"\\(?:eq)?ref\{([^}]+)\}", TEX))
    assert not referred - set(labels)
    assert not {k for k in labels if k.startswith(("fig:", "tab:"))} - referred
    cited = {k.strip() for group in re.findall(r"\\cite\{([^}]+)\}", TEX) for k in group.split(",")}
    assert cited == set(BIB) and len(BIB) == len(set(BIB))


def test_braces_and_environments_balance():
    depth = 0
    for c in re.sub(r"\\[\\{}]", "", TEX):
        depth += (c == "{") - (c == "}")
        assert depth >= 0
    assert depth == 0
    stack = []
    for kind, name in re.findall(r"\\(begin|end)\{([^}]+)\}", TEX):
        if kind == "begin":
            stack.append(name)
        else:
            assert stack.pop() == name
    assert not stack


def test_math_delimiters_pair_up():
    for paragraph in re.split(r"\n\s*\n", TEX):
        assert len(re.findall(r"(?<!\\)\$", paragraph)) % 2 == 0, paragraph[:200]


def columns(spec):
    spec = re.sub(r"@\{(?:[^{}]|\{[^{}]*\})*\}", "", spec)
    return len(re.sub(r"p\{[^{}]*(?:\{[^{}]*\})?[^{}]*\}", "p", spec))


def test_table_rows_have_the_right_number_of_cells():
    group = r"\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}"
    tables = re.findall(r"\\begin\{tabular\*?\}(?:\{[^{}]*\})?" + group + r"(.*?)\\end\{tabular\*?\}", TEX, re.S)
    assert len(tables) == len(re.findall(r"\\begin\{table\}", TEX))
    for spec, body in tables:
        body = re.sub(r"\\(?:toprule|midrule|bottomrule|addlinespace|cmidrule(?:\([^)]*\))?\{[^}]*\})", "", body)
        for row in filter(str.strip, re.split(r"\\\\", body)):
            spans = [int(n) for n in re.findall(r"\\multicolumn\{(\d+)\}", row)]
            cells = len(re.findall(r"(?<!\\)&", row)) + 1 + sum(spans) - len(spans)
            assert cells == columns(spec), (spec, row.strip())
            assert not re.search(r"\\multicolumn\{\d+\}\{[^&]*p\{", row), "a wide note in a row stretches the last column"

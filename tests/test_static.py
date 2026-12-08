#!/usr/bin/env python3
"""Unit tests that need no Manim: the verifier's own checks, the doc-block extractor,
the LaTeX string lint, scripts/tex_doctor.py on real log excerpts, and the launcher's
runner resolution (with stub `uvx` / `manim` executables).

Run directly (`python3 tests/test_static.py`) or through `python3 tests/verify_skill.py`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import doc_snippets  # noqa: E402
import qa_frames  # noqa: E402
import tex_doctor  # noqa: E402
import verify_skill  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None

FENCE = "`" * 3


def make_skill_tree(tmp: Path, skill_body: str = "", reference_body: str = "") -> Path:
    """A minimal skill tree the verifier can run its checks on."""
    (tmp / "references").mkdir()
    (tmp / "lib").mkdir()
    (tmp / "scripts").mkdir()
    (tmp / "SKILL.md").write_text(
        "---\nname: demo\ndescription: demo\nversion: 9.9.9\nlicense: MIT\n---\n\n"
        "See `references/guide.md`.\n\n" + skill_body,
        encoding="utf-8",
    )
    (tmp / "README.md").write_text("# demo\n", encoding="utf-8")
    (tmp / "CHANGELOG.md").write_text("# Changelog\n\n## 9.9.9 — today\n", encoding="utf-8")
    (tmp / "lib" / "manim_kit.py").write_text('__version__ = "9.9.9"\n', encoding="utf-8")
    (tmp / "references" / "guide.md").write_text("# Guide\n\n" + reference_body, encoding="utf-8")
    return tmp


class TreeCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="skill_static_test_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def banned(self, reference_body: str):
        root = make_skill_tree(self.tmp, reference_body=reference_body)
        errors = []
        verify_skill.check_banned_patterns(root, errors)
        return errors

    def blocks(self, reference_body: str):
        root = make_skill_tree(self.tmp, reference_body=reference_body)
        errors = []
        count, skipped = verify_skill.check_doc_blocks(root, errors)
        return errors, count, skipped


class BannedPatternTests(TreeCase):
    def test_banned_call_in_code_is_flagged(self):
        errors = self.banned(f"{FENCE}python\nsector = Sector(outer_radius=2)\n{FENCE}\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("Sector(outer_radius=)", errors[0])
        self.assertIn("references/guide.md:4", errors[0])

    def test_trailing_comment_cannot_hide_banned_code(self):
        # The old filter skipped every line containing "NOT ", "ERROR", "BAD" ... — including real code.
        for comment in ("# NOT recommended", "# BAD idea", "# raises an ERROR", "# NEVER do this", "# WRONG"):
            with self.subTest(comment=comment):
                errors = self.banned(f"{FENCE}python\nsector = Sector(outer_radius=2)  {comment}\n{FENCE}\n")
                self.assertEqual(len(errors), 1, errors)
            self.tearDown()
            self.setUp()

    def test_anti_pattern_inside_a_comment_is_allowed(self):
        errors = self.banned(
            f"{FENCE}python\n# WRONG: always_redraw(Brace, square, UP) -> TypeError!\n"
            f"brace = always_redraw(lambda: Brace(square, UP))\n{FENCE}\n"
        )
        self.assertEqual(errors, [])

    def test_hash_inside_a_string_is_not_a_comment(self):
        errors = self.banned(f'{FENCE}python\nlabel = Text("#1"); s = Sector(outer_radius=2)\n{FENCE}\n')
        self.assertEqual(len(errors), 1)

    def test_multiline_call_is_flagged(self):
        errors = self.banned(f"{FENCE}python\nd = DecimalNumber(\n    0,\n    font=\"Menlo\",\n)\n{FENCE}\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("DecimalNumber font=", errors[0])

    def test_non_python_block_is_checked_raw(self):
        errors = self.banned(f"{FENCE}ini\n[renderer]\nquality = low\n{FENCE}\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("[renderer]", errors[0])

    def test_prose_inline_code_needs_an_explicit_marker(self):
        self.assertEqual(len(self.banned("Use `Sector(outer_radius=2)` for pie slices.\n")), 1)

    def test_prose_words_that_merely_contain_a_marker_do_not_excuse(self):
        # "NOTE", "cannot", "error-free" contain NOT / not / error as substrings only.
        for sentence in (
            "NOTE: use `Sector(outer_radius=2)` here.",
            "You cannot go wrong with `Sector(outer_radius=2)`.",
            "An error-free way is `Sector(outer_radius=2)`.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(len(self.banned(sentence + "\n")), 1)
            self.tearDown()
            self.setUp()

    def test_prose_with_explicit_marker_is_allowed(self):
        for sentence in (
            "Do not write `Sector(outer_radius=2)`; use `Sector(radius=2)`.",
            "`Sector(radius=2)` (NOT `Sector(outer_radius=2)`).",
            "Old `Sector(outer_radius=2)` was replaced.",
            "`eq.get_parts_by_tex(sym)` was removed in CE v0.20.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual(self.banned(sentence + "\n"), [])
            self.tearDown()
            self.setUp()

    def test_table_cause_column_is_allowed_but_fix_column_is_checked(self):
        table = (
            "| Error Message | Cause | Fix |\n|---|---|---|\n"
            "| `TypeError` | `Sector(outer_radius=2)` | `Sector(radius=2)` |\n"
        )
        self.assertEqual(self.banned(table), [])
        self.tearDown()
        self.setUp()
        bad_fix = (
            "| Error Message | Cause | Fix |\n|---|---|---|\n"
            "| `TypeError` | `Sector(radius=2)` | `Sector(outer_radius=2)` |\n"
        )
        self.assertEqual(len(self.banned(bad_fix)), 1)

    def test_legacy_kit_import_is_banned_in_code(self):
        errors = self.banned(f"{FENCE}python\nfrom lib.manim_kit import caption_card\n{FENCE}\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("lib.manim_kit", errors[0])

    def test_removed_api_is_banned_in_code(self):
        errors = self.banned(f"{FENCE}python\npart = eq.get_parts_by_tex(sym)\n{FENCE}\n")
        self.assertEqual(len(errors), 1)


class DocBlockTests(TreeCase):
    def test_python_block_must_parse(self):
        errors, count, _ = self.blocks(f"{FENCE}python\ndef broken(:\n    pass\n{FENCE}\n")
        self.assertEqual(count, 1)
        self.assertTrue(any("does not parse" in e for e in errors), errors)

    def test_indented_block_inside_a_list_parses(self):
        errors, count, _ = self.blocks(f"1. Step\n   {FENCE}python\n   x = 1\n   if x:\n       y = 2\n   {FENCE}\n")
        self.assertEqual((errors, count), ([], 1))

    def test_bash_block_syntax_is_checked(self):
        errors, _, _ = self.blocks(f"{FENCE}bash\nif true; then echo hi\n{FENCE}\n")
        self.assertTrue(any("bash -n" in e for e in errors), errors)

    def test_unsplit_double_brace_is_flagged(self):
        for tex in (r"{{E}} = {{m}}{{c^2}}", r"({{C}} + {{B}})", r"\frac{{{b}}}{{{a}}}"):
            with self.subTest(tex=tex):
                errors, _, _ = self.blocks(f'{FENCE}python\neq = MathTex(r"{tex}")\n{FENCE}\n')
                self.assertTrue(errors and all("does not open a group" in e for e in errors), errors)
            self.tearDown()
            self.setUp()

    def test_properly_spaced_double_braces_pass(self):
        code = "\n".join(
            [
                'a = MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")',
                'b = MathTex(r"{{E}} = {{m}} {{c^2}}")',
                'c = MathTex(r"x^2 + \\frac{ {{b}} }{ {{a}} } x")',
                'd = MathTex(r"m = \\frac{", r"2", r"}{", r"4", r"}")',
                'e = MathTex(r"\\{ a \\} \\\\ b")',
            ]
        )
        errors, _, _ = self.blocks(f"{FENCE}python\n{code}\n{FENCE}\n")
        self.assertEqual(errors, [])

    def test_non_raw_latex_string_is_flagged(self):
        errors, _, _ = self.blocks(f'{FENCE}python\neq = MathTex("\\\\frac{{1}}{{2}}")\nok = MathTex("a^2")\n{FENCE}\n')
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("not a raw string", errors[0])

    def test_non_raw_latex_is_flagged_in_keywords_fstrings_and_tex_methods(self):
        # Review #9: the lint used to look at positional string constants of MathTex(...) only.
        bad_lines = [
            'a = MathTex(r"\\alpha x", tex_to_color_map={"\\alpha": RED})',
            'b = MathTex(r"\\beta x", substrings_to_isolate=["\\beta"])',
            'c = MathTex(f"\\frac{{{n}}}{{2}}")',
            'eq.set_color_by_tex("\\theta", RED)',
            'eq.set_opacity_by_tex("\\theta", 0.5)',
            'eq.set_color_by_tex_to_color_map({"\\nu": RED})',
            'self.play(TransformMatchingTex(a, b, key_map={"\\pi": "\\tau"}))',
        ]
        for line in bad_lines:
            with self.subTest(line=line):
                errors, _, _ = self.blocks(f"{FENCE}python\n{line}\n{FENCE}\n")
                self.assertTrue(errors and all("not a raw string" in e for e in errors), (line, errors))
            self.tearDown()
            self.setUp()
        good = "\n".join(
            [
                'a = MathTex(r"\\alpha x", tex_to_color_map={r"\\alpha": RED}, substrings_to_isolate=[r"\\beta", "x"])',
                'c = MathTex(rf"\\frac{{{n}}}{{2}}", tex_environment="gather*")',
                'eq.set_color_by_tex(r"\\theta", RED)',
                'eq.set_color_by_tex_to_color_map({r"\\nu": RED, "x": BLUE})',
                'self.play(TransformMatchingTex(a, b, key_map={r"\\pi": r"\\tau", "+": "-"}))',
                'code = Code(code_string="def f():\\n    return 1", language="python")',
            ]
        )
        errors, _, _ = self.blocks(f"{FENCE}python\n{good}\n{FENCE}\n")
        self.assertEqual(errors, [])

    def test_inline_mathtex_in_prose_is_linted_unless_marked(self):
        errors, _, _ = self.blocks('Write `MathTex(r"{{y}} = {{m}}{{x}} + {{b}}")` to isolate terms.\n')
        self.assertEqual(len(errors), 1, errors)
        self.tearDown()
        self.setUp()
        errors, _, _ = self.blocks('`MathTex(r"{{y}} = {{m}}{{x}} + {{b}}")` stays unsplit.\n')
        self.assertEqual(errors, [])

    def test_skip_marker_requires_a_reason(self):
        errors, _, skipped = self.blocks(f"<!-- snippet: skip -->\n{FENCE}python\nx = 1\n{FENCE}\n")
        self.assertTrue(any("skip needs a reason" in e for e in errors), errors)
        self.assertEqual(skipped, [])

    def test_skip_marker_with_reason_is_reported(self):
        errors, count, skipped = self.blocks(
            f'<!-- snippet: skip="needs an external plugin" -->\n{FENCE}python\nimport plugin\n{FENCE}\n'
        )
        self.assertEqual((errors, count), ([], 1))
        self.assertEqual([b.skip_reason for b in skipped], ["needs an external plugin"])

    def test_unknown_or_stray_markers_are_errors(self):
        errors, _, _ = self.blocks(f"<!-- snippet: fragment -->\n{FENCE}python\nx = 1\n{FENCE}\n")
        self.assertTrue(any("unknown snippet directive" in e for e in errors), errors)
        self.tearDown()
        self.setUp()
        errors, _, _ = self.blocks(f'<!-- snippet: skip="x" -->\n\n{FENCE}python\nx = 1\n{FENCE}\n')
        self.assertTrue(any("not directly above a code fence" in e for e in errors), errors)

    def test_requires_marker_is_validated(self):
        errors, _, _ = self.blocks(f"<!-- snippet: requires=typst -->\n{FENCE}python\nx = 1\n{FENCE}\n")
        self.assertEqual(errors, [])
        self.tearDown()
        self.setUp()
        errors, _, _ = self.blocks(f"<!-- snippet: requires -->\n{FENCE}python\nx = 1\n{FENCE}\n")
        self.assertTrue(any("requires needs an importable module name" in e for e in errors), errors)

    def test_scene_marker_is_validated(self):
        errors, _, _ = self.blocks(f"<!-- snippet: scene=ThreeDScene -->\n{FENCE}python\nx = 1\n{FENCE}\n")
        self.assertEqual(errors, [])
        self.tearDown()
        self.setUp()
        errors, _, _ = self.blocks(f"<!-- snippet: scene=NoSuchScene -->\n{FENCE}python\nx = 1\n{FENCE}\n")
        self.assertTrue(any("scene must be one of" in e for e in errors), errors)


class ExtractionTests(unittest.TestCase):
    def test_extract_blocks_reports_language_line_and_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.md"
            path.write_text(
                f"# T\n\n{FENCE}python\na = 1\n{FENCE}\n\ntext\n\n<!-- snippet: korean-tex -->\n{FENCE}python\nb = 2\n{FENCE}\n"
                f"{FENCE}bash\necho hi\n{FENCE}\n{FENCE}\nplain\n{FENCE}\n",
                encoding="utf-8",
            )
            blocks = doc_snippets.extract_blocks(path)
        self.assertEqual([(b.lang, b.line, b.code) for b in blocks],
                         [("python", 4, "a = 1"), ("python", 11, "b = 2"), ("bash", 14, "echo hi"), ("", 17, "plain")])
        self.assertEqual(blocks[1].directives, {"korean-tex": None})
        self.assertEqual(blocks[0].directives, {})

    def test_unopened_double_braces(self):
        cases = {
            r"{{a}} + {{b}}": [],
            r"{{E}} = {{m}}{{c^2}}": [13],
            r"\frac{{{b}}}{{{a}}}": [5, 12],
            r"({{C}} + {{B}})": [1],
            r"{{ a^{b^{c}} }} + {{d}}": [],
            r"\{{a}} x": [],  # "\{" is an escaped brace, so no "{{" follows
            "x\n{{a}}": [],
            r"a^{{2}}": [2],
        }
        for tex, expected in cases.items():
            with self.subTest(tex=tex):
                self.assertEqual(doc_snippets.unopened_double_braces(tex), expected)

    def test_strip_python_comments_keeps_strings(self):
        code = 'x = "# not a comment"  # real comment\ny = 1  # another\n'
        self.assertEqual(verify_skill.strip_python_comments(code), 'x = "# not a comment"\ny = 1\n')


class RepoConsistencyTests(unittest.TestCase):
    def test_version_mismatch_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill_tree(Path(tmp))
            (root / "lib" / "manim_kit.py").write_text('__version__ = "1.0.0"\n', encoding="utf-8")
            errors = []
            verify_skill.check_frontmatter_and_version(root, errors)
        self.assertTrue(any("Version mismatch" in e and "manim_kit" in e for e in errors), errors)

    def test_reference_index_must_match_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill_tree(Path(tmp))
            (root / "references" / "extra.md").write_text("# extra\n", encoding="utf-8")
            errors = []
            count = verify_skill.check_reference_index(root, errors)
            self.assertEqual(count, 2)
            self.assertEqual(errors, ["SKILL.md does not list references/extra.md in its Reference Library"])
            (root / "references" / "extra.md").unlink()
            (root / "references" / "guide.md").unlink()
            errors = []
            verify_skill.check_reference_index(root, errors)
        self.assertTrue(any("which does not exist" in e for e in errors), errors)

    def test_missing_referenced_path_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_skill_tree(Path(tmp), skill_body="Run `scripts/nope.sh`.\n")
            errors = []
            verify_skill.check_referenced_paths(root, errors)
        self.assertEqual(errors, ["SKILL.md references missing path: scripts/nope.sh"])


class ReviewedRepoFactsTests(unittest.TestCase):
    """Facts about the shipped files that the c34d731 review found wrong."""

    def test_platform_claims_match_the_posix_only_launcher(self):
        # Review #5: scripts/run_manim.sh is a POSIX shell script; native Windows is not supported.
        skill = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = verify_skill.frontmatter(REPO_ROOT / "SKILL.md")
        self.assertIn("platforms: [macos, linux]", frontmatter)
        self.assertNotIn("windows", frontmatter.lower())
        for doc in ("README.md", "references/rendering.md"):
            text = (REPO_ROOT / doc).read_text(encoding="utf-8")
            self.assertIn("WSL2", text, doc)
            self.assertIn("Git Bash", text, doc)
        self.assertIn("WSL2", skill)

    def test_scripts_that_create_temp_dirs_clean_them_up(self):
        # Review #9: mkdtemp() without cleanup left media/ and TeX output behind on every run.
        for rel in ("tests/doc_snippets.py", "tests/test_kit.py", "tests/probe_mathtex_versions.py"):
            source = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("mkdtemp(", source, rel)
            self.assertRegex(source, r"atexit\.register\(shutil\.rmtree", rel)


class E2EFindingsTests(TreeCase):
    """Findings of the end-to-end trial on 7fafecb (a video made from the docs alone)."""

    def read(self, rel: str) -> str:
        return (REPO_ROOT / rel).read_text(encoding="utf-8")

    def test_isolation_key_that_cuts_a_command_is_flagged_before_latex_runs(self):
        # E2E #1: keys are plain substrings; "a" also matches inside \frac even when the parts are already separate.
        bad = [
            'eq = MathTex(r"\\frac{a}{b}", substrings_to_isolate=["a"])',
            'eq = split_mathtex("x", "=", r"\\frac{", "b", "}{", "a", "}", tex_to_color_map={"a": RED, "b": BLUE})',
            'eq = MathTex(r"\\left( g \\right)", tex_to_color_map={"g": RED})',
            'eq = MathTex(r"\\text{if } t > 0", substrings_to_isolate=["t"])',
            'eq = MathTex(r"x \\in A, n \\to \\infty", tex_to_color_map={r"\\in": RED})',
            'eq = MathTex(r"a \\, b, c", substrings_to_isolate=[","])',
        ]
        for line in bad:
            with self.subTest(line=line):
                errors, _, _ = self.blocks(f"{FENCE}python\n{line}\n{FENCE}\n")
                self.assertTrue(errors and all("cuts the command" in e for e in errors), (line, errors))
            self.tearDown()
            self.setUp()
        good = "\n".join(
            [
                'a = MathTex(r"\\mathcal{L} = \\bar{\\psi} D_\\mu \\psi", substrings_to_isolate=[r"D_\\mu"], tex_to_color_map={r"\\psi": BLUE})',
                'b = MathTex(r"\\nabla L = -\\frac{\\partial L}{\\partial w}", substrings_to_isolate=[r"\\nabla", r"\\partial"])',
                'c = split_mathtex("A", "=", r"\\sqrt{", "C", "}", tex_to_color_map={"A": RED, "C": GREEN})',
                'd = MathTex(r"\\frac{Q K^T}{\\sqrt{d_k}}", substrings_to_isolate=["Q", "K"])',
                'e = MathTex(r"a^2 + b^2 = c^2", substrings_to_isolate=["a", "b", "c"])',
                'f = MathTex(r"x \\\\ frac", substrings_to_isolate=["a"])',
            ]
        )
        errors, _, _ = self.blocks(f"{FENCE}python\n{good}\n{FENCE}\n")
        self.assertEqual(errors, [])

    def test_isolation_cuts_function(self):
        cuts = doc_snippets.isolation_cuts
        self.assertEqual(cuts(r"\frac{a}{b}", ["a"]), [("a", r"\frac")])
        self.assertEqual(cuts(r"\frac{", ["a", "b", "c"]), [("a", r"\frac"), ("c", r"\frac")])  # every occurrence, in order
        self.assertEqual(cuts(r"\left( g \right)", ["g"]), [("g", r"\right")])
        self.assertEqual(cuts(r"\psi + \psix", [r"\psi"]), [(r"\psi", r"\psix")])  # a prefix of a longer command
        self.assertEqual(cuts(r"\bar{\psi} D_\mu", [r"\psi", r"D_\mu"]), [])
        self.assertEqual(cuts(r"a^2 + b^2", ["a", "b"]), [])
        self.assertEqual(cuts(r"x \in A, n \to \infty", [r"\in"]), [(r"\in", r"\infty")])  # compiles, draws "∈fty"
        self.assertEqual(cuts(r"a \, b, c", [","]), [(",", r"\,")])  # control symbols are commands too
        self.assertEqual(cuts(r"50\% + \%", [r"\%"]), [])
        self.assertEqual(cuts(r"x \\ frac", ["a"]), [])  # a TeX line break followed by the plain letters "frac"
        self.assertEqual(cuts(r"\frac{a}{b}", [r"\frac{a}", "a"]), [])  # a longer key that starts earlier covers the command
        self.assertEqual(cuts(r"\frac{a}{b}", []), [])

    def test_korean_sentence_swaps_are_cross_fades(self):
        # E2E #3: ReplacementTransform between two different Korean sentences smears the strokes mid-way.
        typography = self.read("references/korean-and-typography.md")
        self.assertNotIn("ReplacementTransform(old_cap, new_cap)", typography)
        self.assertIn("FadeTransform(old_cap, new_cap)", typography)
        quality = self.read("references/production-quality.md")
        self.assertNotIn("ReplacementTransform(cap1, cap2)", quality)
        self.assertIn("FadeTransform(cap1, cap2)", quality)
        example = self.read("examples/smoke_korean_math.py")
        self.assertNotRegex(example, r"ReplacementTransform\((cap|card)")
        self.assertRegex(example, r"FadeTransform\(cap")
        self.assertRegex(example, r"FadeTransform\(card")
        for rel in ("SKILL.md", "references/animations.md", "references/animation-design-thinking.md"):
            text = self.read(rel)
            for line in text.splitlines():
                if "ReplacementTransform" in line and ("Korean" in line or "Hangul" in line):
                    self.assertIn("FadeTransform", line, f"{rel}: {line[:120]}")

    def test_check_layout_contract_is_documented(self):
        # E2E #4: default margin, LayoutIssue fields, and that a group is judged by its whole bounding box.
        quality = self.read("references/production-quality.md")
        for needle in ("margin=0.25", "`kind`", "`message`", "`mobjects`", "unpack_groups", "coordinate_labels"):
            self.assertIn(needle, quality)
        self.assertIn("unpack_groups", self.read("SKILL.md"))

    def test_tex_font_size_and_ko_mathtex_keys_are_documented(self):
        # E2E #5
        self.assertIn("tex_font_size", self.read("SKILL.md"))
        typography_blocks = [b.code for b in doc_snippets.extract_blocks(REPO_ROOT / "references" / "korean-and-typography.md") if b.lang == "python"]
        self.assertTrue(any(re.search(r"from manim_kit import[^\n]*tex_font_size", code) and "tex_font_size(" in code for code in typography_blocks))
        equations = self.read("references/equations.md")
        self.assertIn("wrap_hangul_in_text", equations)

    def test_duplicate_key_matching_is_documented_as_measured(self):
        # E2E #2: the rule must say what Manim does (pair in order, nothing goes to the mismatch path).
        equations = self.read("references/equations.md")
        self.assertIn("in order of appearance", equations)
        self.assertIn("repeated", equations)


class TexDoctorTests(unittest.TestCase):
    """Real log excerpts captured from Manim CE 0.22.1 + TeX Live 2026 (see tests/test_kit.py for the live run)."""

    FIXTURES = TESTS_DIR / "fixtures" / "tex_logs"

    def test_every_fixture_maps_to_its_rule(self):
        expected = json.loads((self.FIXTURES / "expected.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(expected), 20)
        for name, spec in expected.items():
            with self.subTest(case=name):
                diagnosis = tex_doctor.diagnose_path(self.FIXTURES / f"{name}.log")
                self.assertEqual(diagnosis.rules, spec["rules"])
                for finding in diagnosis.findings:
                    self.assertTrue(finding.cause and finding.fix)

    def test_missing_kotex_gets_the_install_hint(self):
        # kotex is installed on the machine the fixtures were captured on, so this one case is derived:
        # the real "File `...sty' not found" log with the file name replaced by kotex.sty.
        text = (self.FIXTURES / "missing_sty.log").read_text(encoding="utf-8").replace("nosuchpackagexyz.sty", "kotex.sty")
        diagnosis = tex_doctor.diagnose(text)
        self.assertEqual(diagnosis.rules, ["missing-kotex"])
        self.assertIn("collection-langkorean", diagnosis.findings[0].fix)

    def test_engine_detection(self):
        self.assertEqual(tex_doctor.diagnose_path(self.FIXTURES / "unicode_pdflatex.log").engine, "pdflatex")
        self.assertEqual(tex_doctor.diagnose_path(self.FIXTURES / "fontspec_missing_font.log").engine, "xelatex")

    def test_source_notes_for_percent_and_escapes(self):
        percent = tex_doctor.diagnose_path(self.FIXTURES / "percent_comment.log")
        self.assertEqual(percent.findings, [])
        self.assertTrue(any("unescaped '%'" in note for note in percent.notes), percent.notes)
        nonraw = tex_doctor.diagnose_path(self.FIXTURES / "nonraw_frac.log")
        self.assertTrue(any("not raw" in note for note in nonraw.notes), nonraw.notes)

    # --- review of c34d731 (agy), items 1, 2, 7, 8 -------------------------------------------

    def test_isolation_cut_is_recognized_when_the_error_line_is_the_source_line_itself(self):
        # Review #1: Tex(...) has no <argument> wrapper, so the cut command sits on the "l.N" line.
        diagnosis = tex_doctor.diagnose_path(self.FIXTURES / "isolate_cut_frac_in_tex.log")
        self.assertEqual(diagnosis.rules, ["isolation-cut-command"])
        self.assertIn(r"\fr", diagnosis.findings[0].cause)

    def test_undefined_command_on_the_source_line_keeps_its_name(self):
        log = "This is pdfTeX\n\n! Undefined control sequence.\nl.7 \\special{dvisvgm:raw <g id='unique000'>}\\fraq\n   {1}{2}\\special{dvisvgm:raw </g>}\n"
        diagnosis = tex_doctor.diagnose(log)
        self.assertEqual(diagnosis.rules, ["undefined-command"])
        self.assertIn(r"\fraq", diagnosis.findings[0].cause)

    def test_percent_after_a_line_break_is_still_an_unescaped_comment(self):
        # Review #2: in "\\\\%" the backslashes are a line break; the % after them starts a comment.
        diagnosis = tex_doctor.diagnose_path(self.FIXTURES / "percent_after_linebreak.log")
        self.assertEqual(diagnosis.findings, [])
        self.assertTrue(any("unescaped '%'" in note for note in diagnosis.notes), diagnosis.notes)

    def test_percent_escape_parity(self):
        def flagged(body: str) -> bool:
            source = "\\begin{document}\n" + body + "\n\\end{document}"
            return any("unescaped '%'" in note for note in tex_doctor.source_notes(source)[0])

        self.assertTrue(flagged(r"50% of x"))
        self.assertFalse(flagged(r"50\% of x"))
        self.assertTrue(flagged(r"x = 1 \\% comment"))  # line break, then a comment
        self.assertFalse(flagged(r"a \\\% b"))  # line break, then an escaped percent sign
        self.assertTrue(flagged(r"a \\\\% b"))  # two line breaks, then a comment
        self.assertFalse(flagged(r"a + b"))

    def test_invalid_character_under_xelatex_is_a_nonraw_string(self):
        # Review #7: XeTeX words the control-character failure differently from pdfTeX.
        diagnosis = tex_doctor.diagnose_path(self.FIXTURES / "nonraw_beta_xelatex.log")
        self.assertEqual(diagnosis.engine, "xelatex")
        self.assertEqual(diagnosis.rules, ["nonraw-string"])
        # Without control characters in the source the same message is not blamed on a non-raw string.
        text = (self.FIXTURES / "nonraw_beta_xelatex.log").read_text(encoding="utf-8")
        self.assertEqual(tex_doctor.diagnose(text).rules, ["unrecognized"])

    def test_latest_log_is_the_newest_one_even_when_it_is_nested_deeper(self):
        # Review #8: an old ./Tex/old.log must not hide a newer sub/media/Tex/newer.log.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            placements = {
                "Tex/old.log": 1_000_000,
                "media/Tex/older.log": 900_000,
                "sub/media/Tex/newer.log": 2_000_000,
                "node_modules/pkg/Tex/vendored.log": 9_000_000,
                ".git/Tex/internal.log": 9_000_000,
                "a/b/c/d/e/f/Tex/too_deep.log": 9_000_000,
            }
            for rel, mtime in placements.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("! Undefined control sequence.\n", encoding="utf-8")
                os.utime(path, (mtime, mtime))
            self.assertEqual(tex_doctor.find_latest_log(root), root / "sub/media/Tex/newer.log")
            self.assertEqual(tex_doctor.find_latest_log(root / "media"), root / "media/Tex/older.log")

    def test_unknown_error_falls_back_to_unrecognized(self):
        diagnosis = tex_doctor.diagnose("This is pdfTeX\n\n! Some brand new error.\nl.3 foo\n   bar\n")
        self.assertEqual(diagnosis.rules, ["unrecognized"])
        self.assertEqual(diagnosis.findings[0].line, 3)

    def test_latest_log_search_only_looks_in_tex_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "npm-debug.log").write_text("! not a tex log\n", encoding="utf-8")
            self.assertIsNone(tex_doctor.find_latest_log(root))
            tex_dir = root / "media" / "Tex"
            tex_dir.mkdir(parents=True)
            old = tex_dir / "old.log"
            new = tex_dir / "new.log"
            old.write_text("! Undefined control sequence.\n", encoding="utf-8")
            new.write_text("! Double superscript.\n", encoding="utf-8")
            (tex_dir / "missfont.log").write_text("x\n", encoding="utf-8")
            os.utime(old, (1_000_000, 1_000_000))
            os.utime(new, (2_000_000, 2_000_000))
            os.utime(tex_dir / "missfont.log", (3_000_000, 3_000_000))
            self.assertEqual(tex_doctor.find_latest_log(root), new)
            self.assertEqual(tex_doctor.find_latest_log(root / "media"), new)
            self.assertEqual(tex_doctor.find_latest_log(tex_dir), new)

    def test_cli_exit_codes(self):
        script = REPO_ROOT / "scripts" / "tex_doctor.py"
        ok = subprocess.run([sys.executable, str(script), str(self.FIXTURES / "isolate_cut_frac.log")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)
        self.assertIn("isolation-cut-command", ok.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            missing = subprocess.run([sys.executable, str(script), tmp], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)


class QaFramesTimestampTests(unittest.TestCase):
    """scripts/qa_frames.py: which timestamps get sampled (pure arithmetic, no ffmpeg)."""

    def test_non_positive_duration_gives_a_single_frame(self):
        self.assertEqual(qa_frames.compute_timestamps(0.0, 3.0, None, 24), [0.0])
        self.assertEqual(qa_frames.compute_timestamps(-1.0, 3.0, "1,2", 24), [0.0])

    def test_interval_sampling_starts_just_after_zero_and_stays_inside_the_video(self):
        self.assertEqual(qa_frames.compute_timestamps(10.0, 3.0, None, 24), [0.25, 3.25, 6.25, 9.25])
        for duration, interval in ((10.0, 3.0), (13.199, 2.0), (61.7, 5.0), (0.9, 0.5)):
            ts = qa_frames.compute_timestamps(duration, interval, None, 24)
            self.assertEqual(ts, sorted(set(ts)))
            self.assertGreaterEqual(ts[0], 0.0)
            self.assertLessEqual(ts[-1], round(duration - 0.15, 2))

    def test_last_stretch_gets_an_extra_frame_only_when_it_is_long_enough(self):
        # 13.199 s at a 2 s interval: 12.25 is 0.80 s before the safe end (> 35 % of the step) -> add the end frame.
        ts = qa_frames.compute_timestamps(13.199, 2.0, None, 24)
        self.assertEqual(ts, [0.25, 2.25, 4.25, 6.25, 8.25, 10.25, 12.25, 13.05])
        # 10 s at a 3 s interval: 9.25 is 0.60 s before the safe end (< 35 % of the step) -> no extra frame.
        self.assertEqual(qa_frames.compute_timestamps(10.0, 3.0, None, 24)[-1], 9.25)

    def test_very_short_clip(self):
        self.assertEqual(qa_frames.compute_timestamps(0.5, 3.0, None, 24), [0.0])

    def test_interval_has_a_floor_of_a_quarter_second(self):
        ts = qa_frames.compute_timestamps(2.0, 0.01, None, 100)
        self.assertEqual(ts[:4], [0.25, 0.5, 0.75, 1.0])

    def test_max_frames_caps_long_videos_but_keeps_both_ends(self):
        full = qa_frames.compute_timestamps(100.0, 1.0, None, 1000)
        capped = qa_frames.compute_timestamps(100.0, 1.0, None, 24)
        self.assertGreater(len(full), 24)
        self.assertLessEqual(len(capped), 24)
        self.assertEqual((capped[0], capped[-1]), (full[0], full[-1]))
        self.assertEqual(capped, sorted(set(capped)))
        self.assertTrue(set(capped) <= set(full))

    def test_explicit_timestamps_are_sorted_deduplicated_and_clamped(self):
        ts = qa_frames.compute_timestamps(10.0, 3.0, "8, 2,2.004, -1, 99", 24)
        self.assertEqual(ts, [0.0, 2.0, 8.0, 9.85])
        self.assertEqual(qa_frames.compute_timestamps(10.0, 3.0, " , ", 24), [0.0])
        # explicit timestamps are not capped by --max-frames
        self.assertEqual(len(qa_frames.compute_timestamps(10.0, 3.0, "1,2,3,4,5", 2)), 5)


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg/ffprobe not on PATH")
class QaFramesContactSheetTests(unittest.TestCase):
    """scripts/qa_frames.py end to end on a synthetic ffmpeg `testsrc` clip (no Manim render needed)."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="skill_qa_frames_test_")
        cls.tmp = Path(cls._tmp.name)
        cls.silent = cls.tmp / "silent.mp4"
        cls.with_audio = cls.tmp / "with_audio.mp4"
        base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=10"]
        subprocess.run([*base, "-pix_fmt", "yuv420p", str(cls.silent)], check=True, capture_output=True)
        subprocess.run(
            [*base, "-f", "lavfi", "-i", "sine=frequency=440:duration=4", "-shortest", "-pix_fmt", "yuv420p", "-c:a", "aac", str(cls.with_audio)],
            check=True,
            capture_output=True,
        )
        cls.script = REPO_ROOT / "scripts" / "qa_frames.py"

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def run_qa(self, *args):
        return subprocess.run([sys.executable, str(self.script), *args], capture_output=True, text=True)

    def image_size(self, path: Path):
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, check=True,
        )
        width, height = proc.stdout.strip().split(",")[:2]
        return int(width), int(height)

    def test_probe_video_reads_geometry_duration_and_audio(self):
        meta = qa_frames.probe_video(self.silent)
        self.assertEqual((meta["width"], meta["height"], meta["fps"]), (320, 240, 10.0))
        self.assertAlmostEqual(meta["duration_sec"], 4.0, delta=0.15)
        self.assertFalse(meta["has_audio"])
        self.assertTrue(qa_frames.probe_video(self.with_audio)["has_audio"])
        with self.assertRaises(RuntimeError):
            qa_frames.probe_video(self.tmp / "missing.mp4")

    def test_interval_run_writes_frames_summary_and_contact_sheet(self):
        out = self.tmp / "qa_interval"
        proc = self.run_qa(str(self.silent), "--out", str(out), "--interval", "1", "--cols", "3", "--tile-width", "160")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("QA OK: 320x240 @ 10.0fps", proc.stdout)
        summary = json.loads((out / "qa_summary.json").read_text(encoding="utf-8"))
        expected = qa_frames.compute_timestamps(summary["duration_sec"], 1.0, None, 24)
        self.assertEqual(summary["timestamps_sec"], expected)
        self.assertEqual(summary["frame_count"], len(expected))
        self.assertGreaterEqual(summary["frame_count"], 4)
        frames = sorted((out / "frames").glob("*.jpg"))
        self.assertEqual(len(frames), summary["frame_count"])
        for frame in frames:
            self.assertEqual(self.image_size(frame), (160, 120))
        sheet = out / "contact_sheet.jpg"
        self.assertTrue(sheet.is_file() and sheet.stat().st_size > 2_000)
        # 3 columns of 160-px tiles: wider than 3 tiles, and as many rows as the frames need.
        rows = -(-summary["frame_count"] // 3)
        width, height = self.image_size(sheet)
        self.assertGreaterEqual(width, 3 * 160)
        self.assertLess(width, 4 * 160)
        self.assertGreaterEqual(height, rows * 120)
        self.assertLess(height, (rows + 1) * 120)
        self.assertFalse((out / "_seq_tmp").exists())

    def test_explicit_timestamps_run(self):
        out = self.tmp / "qa_explicit"
        proc = self.run_qa(str(self.with_audio), "--out", str(out), "--timestamps", "0.5,2,3.5", "--cols", "4", "--tile-width", "160")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("audio=True", proc.stdout)
        self.assertIn("frames=3", proc.stdout)
        summary = json.loads((out / "qa_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["timestamps_sec"], [0.5, 2.0, 3.5])
        width, height = self.image_size(out / "contact_sheet.jpg")
        self.assertGreaterEqual(width, 3 * 160)  # one row, three tiles (cols is reduced to the frame count)
        self.assertLess(height, 2 * 120)

    def test_frames_differ_over_time(self):
        # testsrc changes every frame; identical tiles would mean -ss seeking is not applied.
        out = self.tmp / "qa_diff"
        self.assertEqual(self.run_qa(str(self.silent), "--out", str(out), "--timestamps", "0.5,3.5", "--tile-width", "160").returncode, 0)
        first, second = sorted((out / "frames").glob("*.jpg"))
        self.assertNotEqual(first.read_bytes(), second.read_bytes())

    def test_missing_video_is_an_error(self):
        proc = self.run_qa(str(self.tmp / "nope.mp4"), "--out", str(self.tmp / "qa_none"))
        self.assertEqual(proc.returncode, 1)
        self.assertIn("video file not found", proc.stderr)


# A stand-in for `python -m manim`, steered by environment variables so the launcher's
# failure handling can be tested without Manim or LaTeX.
STUB_MANIM_MAIN = """\
import os, shutil, signal, sys, time
print("STUB_MANIM_CLI:" + " ".join(sys.argv[1:]), flush=True)
log = os.environ.get("STUB_LATEX_LOG")
if log:  # pretend a LaTeX compile failed: leave a log in <media>/Tex like Manim does
    tex_dir = os.path.join(os.environ.get("STUB_MEDIA", "media"), "Tex")
    os.makedirs(tex_dir, exist_ok=True)
    shutil.copy(log, os.path.join(tex_dir, "0123abcd.log"))
pidfile = os.environ.get("STUB_PIDFILE")
if pidfile:  # long-running render that records every signal it receives
    interrupts = []
    def on_term(signum, frame):
        open(pidfile + ".stopped", "a").write("TERM ")
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        os.kill(os.getpid(), signal.SIGTERM)
    def on_int(signum, frame):
        open(pidfile + ".stopped", "a").write("INT ")
        interrupts.append(signum)
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_int)
    open(pidfile, "w").write(str(os.getpid()))
    started = time.time()
    while time.time() - started < 60:
        time.sleep(0.05)
        if interrupts:
            time.sleep(0.6)  # leave room for a duplicate SIGINT to be recorded
            sys.exit(130)
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
"""


class LauncherTests(unittest.TestCase):
    """scripts/run_manim.sh runner resolution, exercised with stub executables (no real Manim)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="skill_launcher_test_")
        self.tmp = Path(self._tmp.name)
        self.launcher = REPO_ROOT / "scripts" / "run_manim.sh"
        # A stub uvx that prints its arguments and the PYTHONPATH it was given.
        self.fake_uvx = self.tmp / "uvx"
        self.fake_uvx.write_text('#!/bin/sh\necho "UVX_ARGS:$*"\necho "PYTHONPATH:${PYTHONPATH:-}"\n', encoding="utf-8")
        self.fake_uvx.chmod(self.fake_uvx.stat().st_mode | stat.S_IEXEC)
        # A stub `manim` package that the system python3 can import.
        pkg = self.tmp / "stubs" / "manim"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text('__version__ = "0.0.0-stub"\n', encoding="utf-8")
        (pkg / "__main__.py").write_text(STUB_MANIM_MAIN, encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def run_launcher(self, *args, **env_overrides):
        env = {k: v for k, v in os.environ.items() if not k.startswith("MANIM_") and k != "PYTHONPATH"}
        env.update({k: v for k, v in env_overrides.items() if v is not None})
        return subprocess.run(["bash", str(self.launcher), *args], capture_output=True, text=True, env=env)

    def test_uvx_runner_reports_and_passes_arguments(self):
        proc = self.run_launcher("--which", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx), MANIM_PYTHON="3.12")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("runner=uvx", proc.stdout)
        self.assertIn(f"uvx={self.fake_uvx}", proc.stdout)
        self.assertIn("python=3.12", proc.stdout)
        self.assertIn("manim_spec=manim\n", proc.stdout)
        self.assertIn(f"kit_path={REPO_ROOT / 'lib'}", proc.stdout)

        cli = self.run_launcher("-ql", "scene.py", "Demo", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx), MANIM_PYTHON="3.12")
        self.assertIn("UVX_ARGS:--python 3.12 --from manim manim -ql scene.py Demo", cli.stdout)
        py = self.run_launcher("--python-exec", "-c", "pass", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx), MANIM_PYTHON="3.12")
        self.assertIn("UVX_ARGS:--python 3.12 --from manim python -c pass", py.stdout)

    def test_manim_version_pins_the_uvx_spec(self):
        proc = self.run_launcher("-ql", "scene.py", "Demo", MANIM_VERSION="0.21.0", MANIM_UVX=str(self.fake_uvx), MANIM_PYTHON="3.12",
                                 PYTHONPATH=str(self.tmp / "stubs"))
        # MANIM_VERSION selects uvx even though a local python could import (the stub) manim.
        self.assertIn("UVX_ARGS:--python 3.12 --from manim==0.21.0 manim -ql scene.py Demo", proc.stdout)

    def test_kit_path_is_exported_and_can_be_disabled(self):
        on = self.run_launcher("-ql", "s.py", "D", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx))
        self.assertIn(f"PYTHONPATH:{REPO_ROOT / 'lib'}", on.stdout)
        off = self.run_launcher("-ql", "s.py", "D", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx), MANIM_KIT_PATH="0")
        self.assertIn("PYTHONPATH:\n", off.stdout)

    def test_local_runner_is_used_for_both_modes_when_manim_is_importable(self):
        stubs = str(self.tmp / "stubs")
        which = self.run_launcher("--which", PYTHONPATH=stubs, MANIM_UVX=str(self.fake_uvx))
        self.assertEqual(which.returncode, 0, which.stderr)
        self.assertIn("runner=local", which.stdout)
        cli = self.run_launcher("-ql", "scene.py", "Demo", PYTHONPATH=stubs, MANIM_UVX=str(self.fake_uvx))
        self.assertIn("STUB_MANIM_CLI:-ql scene.py Demo", cli.stdout)
        py = self.run_launcher("--python-exec", "-c", "import manim; print('STUB_IMPORT:' + manim.__version__)",
                               PYTHONPATH=stubs, MANIM_UVX=str(self.fake_uvx))
        self.assertIn("STUB_IMPORT:0.0.0-stub", py.stdout)

    def test_local_runner_prefers_the_interpreter_behind_the_manim_command(self):
        # A `manim` console script whose shebang names an interpreter that has (stub) manim.
        venv_bin = self.tmp / "venv" / "bin"
        venv_bin.mkdir(parents=True)
        wrapper = venv_bin / "python"
        wrapper.write_text(f'#!/bin/sh\nPYTHONPATH="{self.tmp / "stubs"}" exec "{sys.executable}" "$@"\n', encoding="utf-8")
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IEXEC)
        manim_cmd = venv_bin / "manim"
        manim_cmd.write_text(f"#!{wrapper}\nimport manim\n", encoding="utf-8")
        manim_cmd.chmod(manim_cmd.stat().st_mode | stat.S_IEXEC)
        if " " in str(wrapper):
            self.skipTest("temporary directory path contains a space; shebang lookup is not exercised")
        proc = self.run_launcher("--which", MANIM_UVX=str(self.fake_uvx), PATH=f"{venv_bin}:{os.environ.get('PATH', '')}")
        self.assertIn("runner=local", proc.stdout)
        self.assertIn(f"python={wrapper}", proc.stdout)

    def test_manim_with_adds_extra_packages_to_uvx_only(self):
        cli = self.run_launcher("-ql", "s.py", "D", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx), MANIM_PYTHON="3.12",
                                MANIM_WITH="typst, edge-tts")
        self.assertIn("UVX_ARGS:--python 3.12 --from manim --with typst --with edge-tts manim -ql s.py D", cli.stdout)
        py = self.run_launcher("--python-exec", "x.py", MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx), MANIM_PYTHON="3.12",
                               MANIM_WITH="typst")
        self.assertIn("UVX_ARGS:--python 3.12 --from manim --with typst python x.py", py.stdout)

    # --- failed renders: exit status passthrough and automatic LaTeX diagnosis --------------------

    def run_stub_cli(self, *args, cwd=None, **env):
        env.setdefault("PYTHONPATH", str(self.tmp / "stubs"))
        env.setdefault("MANIM_UVX", str(self.fake_uvx))
        full_env = {k: v for k, v in os.environ.items() if not k.startswith(("MANIM_", "STUB_")) and k != "PYTHONPATH"}
        full_env.update({k: v for k, v in env.items() if v is not None})
        return subprocess.run(["bash", str(self.launcher), *args], capture_output=True, text=True, env=full_env,
                              cwd=str(cwd or self.tmp))

    def test_failed_render_with_a_latex_log_gets_the_doctor_summary_and_keeps_its_exit_status(self):
        fixture = str(TESTS_DIR / "fixtures" / "tex_logs" / "isolate_cut_frac.log")
        proc = self.run_stub_cli("-ql", "scene.py", "Demo", STUB_EXIT="1", STUB_LATEX_LOG=fixture)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("STUB_MANIM_CLI:-ql scene.py Demo", proc.stdout)
        self.assertIn("tex_doctor", proc.stderr)
        self.assertIn("isolation-cut-command", proc.stderr)
        self.assertIn("MANIM_TEX_DOCTOR=0", proc.stderr)
        self.assertNotIn("tex_doctor", proc.stdout)  # the summary goes to stderr only

    def test_doctor_summary_can_be_turned_off(self):
        fixture = str(TESTS_DIR / "fixtures" / "tex_logs" / "isolate_cut_frac.log")
        proc = self.run_stub_cli("-ql", "scene.py", "Demo", STUB_EXIT="1", STUB_LATEX_LOG=fixture, MANIM_TEX_DOCTOR="0")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stderr, "")

    def test_exit_status_passes_through_and_nothing_is_printed_without_a_fresh_log(self):
        self.assertEqual(self.run_stub_cli("-ql", "s.py", "D", STUB_EXIT="7").returncode, 7)
        # A stale log from an earlier run must not be blamed for this failure.
        tex_dir = self.tmp / "media" / "Tex"
        tex_dir.mkdir(parents=True)
        stale = tex_dir / "old.log"
        shutil.copy(TESTS_DIR / "fixtures" / "tex_logs" / "isolate_cut_frac.log", stale)
        os.utime(stale, (1_000_000, 1_000_000))
        proc = self.run_stub_cli("-ql", "s.py", "D", STUB_EXIT="3")
        self.assertEqual((proc.returncode, proc.stderr), (3, ""))

    def test_successful_render_prints_no_diagnosis(self):
        fixture = str(TESTS_DIR / "fixtures" / "tex_logs" / "isolate_cut_frac.log")
        proc = self.run_stub_cli("-ql", "s.py", "D", STUB_EXIT="0", STUB_LATEX_LOG=fixture)
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))

    def test_doctor_finds_the_media_dir_from_the_command_line_or_manim_cfg(self):
        fixture = str(TESTS_DIR / "fixtures" / "tex_logs" / "unicode_pdflatex.log")
        custom = self.tmp / "out with space"
        proc = self.run_stub_cli("-ql", "--media_dir", str(custom), "s.py", "D", STUB_EXIT="1", STUB_LATEX_LOG=fixture, STUB_MEDIA=str(custom))
        self.assertIn("korean-under-pdflatex", proc.stderr)
        project = self.tmp / "project"
        project.mkdir()
        (project / "manim.cfg").write_text("[CLI]\nmedia_dir = ./build_media\n", encoding="utf-8")
        proc = self.run_stub_cli("-ql", "s.py", "D", cwd=project, STUB_EXIT="1", STUB_LATEX_LOG=fixture, STUB_MEDIA="build_media")
        self.assertIn("korean-under-pdflatex", proc.stderr)
        # the log is somewhere the doctor is not told about -> it stays silent rather than guess
        proc = self.run_stub_cli("-ql", "s.py", "D", STUB_EXIT="1", STUB_LATEX_LOG=fixture, STUB_MEDIA=str(self.tmp / "elsewhere"))
        self.assertEqual(proc.stderr, "")

    def test_python_exec_is_never_wrapped(self):
        fixture = str(TESTS_DIR / "fixtures" / "tex_logs" / "isolate_cut_frac.log")
        code = "import os, shutil, sys; os.makedirs('media/Tex'); shutil.copy(sys.argv[1], 'media/Tex/x.log'); sys.exit(5)"
        proc = self.run_stub_cli("--python-exec", "-c", code, fixture)
        self.assertEqual((proc.returncode, proc.stderr), (5, ""))

    def _start_long_render(self):
        pidfile = self.tmp / "render.pid"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MANIM_", "STUB_")) and k != "PYTHONPATH"}
        env.update(PYTHONPATH=str(self.tmp / "stubs"), MANIM_UVX=str(self.fake_uvx), STUB_PIDFILE=str(pidfile))
        proc = subprocess.Popen(["bash", str(self.launcher), "-ql", "s.py", "D"], env=env, cwd=str(self.tmp),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        deadline = time.time() + 20
        while not pidfile.exists() or not pidfile.read_text().strip():
            if time.time() > deadline or proc.poll() is not None:
                proc.kill()
                self.fail("stub render did not start: " + (proc.stderr.read() if proc.stderr else ""))
            time.sleep(0.05)
        return proc, pidfile, int(pidfile.read_text())

    def _assert_gone(self, pid):
        deadline = time.time() + 5
        while time.time() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
        os.kill(pid, signal.SIGKILL)
        self.fail(f"render process {pid} survived the signal sent to the launcher")

    def test_sigterm_sent_to_the_launcher_stops_the_render(self):
        proc, pidfile, child_pid = self._start_long_render()
        self.assertNotEqual(child_pid, proc.pid)  # the launcher is a supervisor, not the render itself
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=15)
        self._assert_gone(child_pid)
        self.assertEqual(Path(str(pidfile) + ".stopped").read_text(), "TERM ")
        self.assertEqual(proc.returncode, -signal.SIGTERM)  # the caller sees the same signal death as without the wrapper

    def test_sigint_sent_to_the_launcher_reaches_the_render_once(self):
        proc, pidfile, child_pid = self._start_long_render()
        proc.send_signal(signal.SIGINT)
        _, stderr = proc.communicate(timeout=15)
        self._assert_gone(child_pid)
        self.assertEqual(Path(str(pidfile) + ".stopped").read_text(), "INT ")  # forwarded exactly once
        self.assertEqual(proc.returncode, 130)  # the render's own exit status
        self.assertNotIn("Traceback", stderr)

    @unittest.skipUnless(hasattr(os, "fork") and sys.platform != "win32", "needs a POSIX pseudo-terminal")
    def test_ctrl_c_in_a_terminal_reaches_the_render_exactly_once(self):
        # In a real terminal Ctrl-C goes to the whole foreground process group: the render gets it
        # directly, so the supervising wrapper must not forward a second copy.
        import pty

        pidfile = self.tmp / "render.pid"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MANIM_", "STUB_")) and k != "PYTHONPATH"}
        env.update(PYTHONPATH=str(self.tmp / "stubs"), MANIM_UVX=str(self.fake_uvx), STUB_PIDFILE=str(pidfile))
        pid, master = pty.fork()
        if pid == 0:  # child: becomes the launcher, with the pty as its controlling terminal
            os.chdir(str(self.tmp))
            os.execvpe("bash", ["bash", str(self.launcher), "-ql", "s.py", "D"], env)
        try:
            deadline = time.time() + 20
            while not pidfile.exists() or not pidfile.read_text().strip():
                self.assertLess(time.time(), deadline, "stub render did not start")
                time.sleep(0.05)
            child_pid = int(pidfile.read_text())
            os.write(master, b"\x03")  # Ctrl-C typed at the terminal
            deadline = time.time() + 15
            status = None
            while time.time() < deadline:
                done, status = os.waitpid(pid, os.WNOHANG)
                if done:
                    break
                try:
                    os.read(master, 4096)  # keep the pty drained
                except OSError:
                    pass
                time.sleep(0.05)
            else:
                os.kill(pid, signal.SIGKILL)
                self.fail("launcher did not exit after Ctrl-C")
        finally:
            os.close(master)
        self._assert_gone(child_pid)
        self.assertEqual(Path(str(pidfile) + ".stopped").read_text(), "INT ")
        self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 130, status)

    def test_with_the_doctor_off_the_launcher_is_the_render_process(self):
        pidfile = self.tmp / "render.pid"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("MANIM_", "STUB_")) and k != "PYTHONPATH"}
        env.update(PYTHONPATH=str(self.tmp / "stubs"), MANIM_UVX=str(self.fake_uvx), STUB_PIDFILE=str(pidfile), MANIM_TEX_DOCTOR="0")
        proc = subprocess.Popen(["bash", str(self.launcher), "-ql", "s.py", "D"], env=env, cwd=str(self.tmp),
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 20
        while not pidfile.exists() or not pidfile.read_text().strip():
            self.assertLess(time.time(), deadline, "stub render did not start")
            time.sleep(0.05)
        try:
            self.assertEqual(int(pidfile.read_text()), proc.pid)  # plain exec chain
        finally:
            proc.kill()
            proc.wait(timeout=10)

    # --- review of c34d731 (agy), items 3 and 4 -----------------------------------------------------

    def test_explicit_manim_python_is_validated_instead_of_silently_ignored(self):
        common = dict(MANIM_RUNNER="uvx", MANIM_UVX=str(self.fake_uvx))
        # a command name on PATH is resolved
        by_name = self.run_launcher("--which", MANIM_PYTHON="python3", **common)
        self.assertEqual(by_name.returncode, 0, by_name.stderr)
        launcher_path = os.pathsep.join(
            ["/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin"), os.environ.get("PATH", "")]
        )  # run_manim.sh prepends these before it looks anything up
        self.assertIn(f"python={shutil.which('python3', path=launcher_path)}", by_name.stdout)
        # an executable path and a bare version are taken as given
        by_path = self.run_launcher("--which", MANIM_PYTHON=sys.executable, **common)
        self.assertIn(f"python={sys.executable}", by_path.stdout)
        self.assertIn("python=3.13", self.run_launcher("--which", MANIM_PYTHON="3.13", **common).stdout)
        # anything else is an error, exactly like a bad MANIM_UVX
        for bad in ("/nonexistent/python3.12", "no-such-python-command", "python 3.12"):
            with self.subTest(value=bad):
                proc = self.run_launcher("--which", MANIM_PYTHON=bad, **common)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("MANIM_PYTHON", proc.stderr)
                self.assertNotIn("runner=", proc.stdout)

    def _fake_interpreter(self, directory: Path, name: str = "pythonX") -> Path:
        """An interpreter (wrapper) that can import the stub manim; nothing named python sits next to it."""
        directory.mkdir(parents=True, exist_ok=True)
        wrapper = directory / name
        wrapper.write_text(f'#!/bin/sh\nPYTHONPATH="{self.tmp / "stubs"}" exec "{sys.executable}" "$@"\n', encoding="utf-8")
        wrapper.chmod(wrapper.stat().st_mode | stat.S_IEXEC)
        return wrapper

    def _which_with_manim_script(self, first_lines: str) -> subprocess.CompletedProcess:
        """Put a `manim` console script with the given first line(s) alone in a bin dir and ask the launcher."""
        bin_dir = self.tmp / "only_manim_here"
        bin_dir.mkdir(exist_ok=True)
        script = bin_dir / "manim"
        script.write_text(first_lines + "\nimport manim\n", encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        # PATH has the manim script but no python that can import manim (no PYTHONPATH with the stub).
        return self.run_launcher("--which", MANIM_UVX=str(self.fake_uvx), PATH=f"{bin_dir}:/usr/bin:/bin")

    def test_manim_shebang_forms_are_understood(self):
        plain = self._fake_interpreter(self.tmp / "venv_plain" / "bin")
        spaced = self._fake_interpreter(self.tmp / "my venv" / "bin")
        forms = {
            "space after #!": (f"#! {plain}", plain),
            "env with a flag": (f"#!/usr/bin/env {plain} -s", plain),
            "env -S with a flag": (f"#!/usr/bin/env -S {plain} -s", plain),
            "interpreter flag": (f"#!{plain} -s", plain),
            "path containing a space": (f"#!{spaced}", spaced),
            "pip trampoline for a path containing a space": (f"#!/bin/sh\n'''exec' \"{spaced}\" \"$0\" \"$@\"\n' '''", spaced),
        }
        for label, (first_lines, interpreter) in forms.items():
            with self.subTest(form=label):
                proc = self._which_with_manim_script(first_lines)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("runner=local", proc.stdout, proc.stdout)
                self.assertIn(f"python={interpreter}", proc.stdout)

    def test_conflicting_or_invalid_settings_fail_clearly(self):
        both = self.run_launcher("--which", MANIM_VERSION="0.22.1", MANIM_RUNNER="local")
        self.assertEqual(both.returncode, 2)
        self.assertIn("cannot be combined", both.stderr)
        bogus = self.run_launcher("--which", MANIM_RUNNER="bogus")
        self.assertEqual(bogus.returncode, 2)
        bad_uvx = self.run_launcher("--which", MANIM_RUNNER="uvx", MANIM_UVX=str(self.tmp / "missing-uvx"))
        self.assertEqual(bad_uvx.returncode, 1)
        self.assertIn("is not an executable file", bad_uvx.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)

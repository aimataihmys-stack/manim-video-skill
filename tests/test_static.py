#!/usr/bin/env python3
"""Unit tests that need no Manim: the verifier's own checks, the doc-block extractor,
the LaTeX string lint, scripts/tex_doctor.py on real log excerpts, and the launcher's
runner resolution (with stub `uvx` / `manim` executables).

Run directly (`python3 tests/test_static.py`) or through `python3 tests/verify_skill.py`.
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import doc_snippets  # noqa: E402
import tex_doctor  # noqa: E402
import verify_skill  # noqa: E402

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
        (pkg / "__main__.py").write_text('import sys\nprint("STUB_MANIM_CLI:" + " ".join(sys.argv[1:]))\n', encoding="utf-8")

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

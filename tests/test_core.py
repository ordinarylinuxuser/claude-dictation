"""Unit tests for the parts that don't need audio, a desktop or the API.

Run: python3 -m unittest discover -s tests
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sandbox  # noqa: E402, F401  (keeps the tests away from your settings)

from claude_dictation import claude, cleanup, clipboard, lexicon, project  # noqa: E402
from claude_dictation.audio import FRAME_SECONDS, PauseDetector  # noqa: E402
from claude_dictation.notify import describe  # noqa: E402


class MarkdownToHtml(unittest.TestCase):
    def test_paragraphs_lists_and_inline(self):  # DIC-15.1
        md = ("Lead with `code` & <tags>.\n\n1. First\n2. Second\n\n"
              "- **Name.** Text\n  - Sub one\n  - Sub two\n- **Other.** More\n\nClosing.")
        self.assertEqual(clipboard.md_to_html(md),
                         '<meta charset="utf-8"><p>Lead with <code>code</code> &amp; &lt;tags&gt;.</p>'
                         "<ol><li>First</li><li>Second</li></ol>"
                         "<ul><li><strong>Name.</strong> Text<ul><li>Sub one</li><li>Sub two</li></ul></li>"
                         "<li><strong>Other.</strong> More</li></ul><p>Closing.</p>")

    def test_switching_list_type_in_one_block(self):
        self.assertEqual(clipboard.md_to_html("- a\n1. b"),
                         '<meta charset="utf-8"><ul><li>a</li></ul><ol><li>b</li></ol>')


class StructureLayout(unittest.TestCase):
    def test_full(self):  # DIC-07.2
        data = {"lead": "Two things.", "steps": ["Do A", " "], "closing": "Thoughts?",
                "points": [{"name": "Kit update.", "text": "Bump it.", "details": ["Read logs", ""]},
                           {"name": "", "text": "", "details": []}]}
        self.assertEqual(cleanup.render_structure(data),
                         "Two things.\n\n1. Do A\n\n- **Kit update.** Bump it.\n  - Read logs\n\nThoughts?")

    def test_lead_only(self):  # DIC-07.3
        self.assertEqual(cleanup.render_structure({"lead": "Fix it.", "steps": [], "points": [], "closing": ""}),
                         "Fix it.")


class Glossary(unittest.TestCase):
    def test_terms(self):
        text = "- `orbitd`: the daemon\n- FreeOrbit: sibling\n* kubectl\n1. validateSession — helper\nplain line"
        self.assertEqual(project.glossary_terms(text), ["orbitd", "orbitd", "FreeOrbit", "kubectl", "validateSession"])

    def test_context_dedupes_and_reads_glossary(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "atlas"
            (p / ".claude").mkdir(parents=True)
            (p / ".claude" / "dictation.md").write_text("- `atlas`: me\n- Orbit: thing\n")
            ctx, terms = project.project_context(p)
            self.assertIn('<glossary source=".claude/dictation.md">', ctx)
            self.assertEqual(terms, ["atlas", "Orbit"])


class Lexicon(unittest.TestCase):
    def test_only_with_tech_and_only_code_names_as_hints(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "atlas"
            (p / ".claude").mkdir(parents=True)
            (p / ".claude" / "dictation-lexicon.md").write_text('- "the little icon" → the tray icon (`tray.py`)\n')
            ctx, terms = project.project_context(p)
            self.assertNotIn("<lexicon", ctx)
            ctx, terms = project.project_context(p, tech=True)
            self.assertIn('<lexicon source=".claude/dictation-lexicon.md">', ctx)
            self.assertEqual(terms, ["atlas", "tray.py"])

    def test_leading_comment(self):
        self.assertEqual(lexicon.leading_comment('#!/usr/bin/env python3\n"""Records audio.\n\nMore."""'),
                         "Records audio.")
        self.assertEqual(lexicon.leading_comment("// Copyright 2024 X\n// Drives the app for an agent.\nfoo()"),
                         "Drives the app for an agent.")
        self.assertEqual(lexicon.leading_comment("import os\n# later comment"), "")

    def test_digest_outlines_the_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "README.md").write_text("# Atlas\nShips orders.")
            (root / "src").mkdir()
            (root / "src" / "orders.py").write_text('"""Order service."""\nclass OrderService:\n    pass\n'
                                                    "def _private(): pass\ndef ship(): pass\n")
            (root / "node_modules" / "x").mkdir(parents=True)
            (root / "node_modules" / "x" / "index.js").write_text("export function leaked() {}")
            text = lexicon.digest(root)
            self.assertIn("src/orders.py — Order service. [OrderService, ship]", text)
            self.assertIn("Ships orders.", text)
            self.assertNotIn("leaked", text)


class Reasoning(unittest.TestCase):
    def test_off_and_models(self):
        self.assertEqual(claude.reasoning("claude-sonnet-5-5", "off")[0], {"type": "between_tools"})
        self.assertEqual(claude.reasoning("claude-haiku-5-5", "off")[0], {"type": "disabled"})
        self.assertEqual(claude.reasoning("claude-opus-5-5", "high"), ({"type": "adaptive"}, {"effort": "high"}))
        for mode, tech, model, longest in (("clean", False, cleanup.CLAUDE_MODEL, 20),
                                           ("clean", True, cleanup.TECH_MODEL, 20),
                                           ("structure", True, cleanup.STRUCTURE_MODEL, 60)):  # the hot paths' budgets
            with self.subTest(mode, tech=tech):
                got, _, timeout = cleanup.pick_model(mode, tech)
                self.assertEqual((got, 2 * timeout), (model, longest))  # it is asked twice at most


class Asking(unittest.TestCase):
    def test_follows_no_redirect(self):  # the threat model's SEC-NET: the words go to API_URL only
        package = mock.MagicMock()
        with mock.patch.dict("sys.modules", anthropic=package), \
                mock.patch.dict("os.environ", ANTHROPIC_CUSTOM_HEADERS="x-api-key: another"):
            claude.new_client("key", 5)
            self.assertNotIn("ANTHROPIC_CUSTOM_HEADERS", claude.os.environ)
        self.assertEqual(package.Anthropic.call_args.kwargs["api_key"], "key")
        package.DefaultHttpxClient.assert_called_once_with(follow_redirects=False)
        self.assertIs(package.Anthropic.call_args.kwargs["http_client"], package.DefaultHttpxClient.return_value)

    def test_why_it_failed_without_the_errors_own_words(self):  # DIC-12.1
        for status, words in ((401, "refused the API key"), (402, "no credit"), (403, "may not use m"),
                              (404, "no model called m"), (429, "rate limited"), (500, "HTTP 500"),
                              (None, "no connection")):
            e = RuntimeError("sk-secret")
            e.status_code = status
            self.assertIn(words, claude.why(e, "m"))

    def test_a_model_that_can_be_has_a_substitute(self):
        for model, stream, where in (("claude-haiku-5-5", False, "messages.create"),
                                     ("claude-sonnet-5-5", False, "beta.messages.create"),
                                     ("claude-haiku-5-5", True, "messages.stream"),
                                     ("claude-opus-5-5", True, "beta.messages.stream")):
            with self.subTest(model, stream=stream):
                client = mock.MagicMock()
                got = claude.ask(client, {"model": model}, stream)
                (name, _, sent), *_ = client.mock_calls
                self.assertEqual((name, "fallbacks" in sent), (where, where.startswith("beta")))
                call = client.beta.messages if where.startswith("beta") else client.messages
                self.assertIs(got, call.stream().__enter__().get_final_message() if stream else call.create())


class Pauses(unittest.TestCase):
    def frames(self, det, levels):
        return [det.feed(x) for x in levels]

    def test_stops_after_pause_following_speech(self):  # DIC-02.1
        det = PauseDetector(pause_seconds=0.5, speech_level=0.01)
        n = round(0.5 / FRAME_SECONDS)
        out = self.frames(det, [0.001] * 10 + [0.05] * 5 + [0.002] * n)
        self.assertFalse(any(out[:-1]))
        self.assertTrue(out[-1])

    def test_silence_alone_never_stops(self):  # DIC-02.2
        det = PauseDetector(pause_seconds=0.3, speech_level=0.01)
        self.assertFalse(any(self.frames(det, [0.0] * 100)))

    def test_noisy_room_raises_the_threshold(self):  # DIC-02.4
        det = PauseDetector(pause_seconds=0.3, speech_level=0.01)
        # background at 0.02 would count as speech with a fixed threshold; 4x the noise floor doesn't
        self.assertFalse(any(self.frames(det, [0.02] * 50)))
        self.assertFalse(det.heard_speech)

    def test_short_breath_doesnt_stop(self):  # DIC-02.3
        det = PauseDetector(pause_seconds=1.0, speech_level=0.01)
        self.assertFalse(any(self.frames(det, [0.05] * 5 + [0.001] * 5 + [0.05] * 5 + [0.001] * 5)))


class Describe(unittest.TestCase):
    def test_line(self):
        self.assertEqual(describe("structure", False, Path("/x/atlas"), autostop=True),
                         "Structure mode · pastes directly · stops after a pause · atlas")
        self.assertEqual(describe("clean", True, tech=True, lexicon=False),
                         "Clean mode · preview · technical wording (no lexicon)")
        self.assertEqual(describe("raw", True, tech=True), "Raw mode · preview")


if __name__ == "__main__":
    unittest.main()

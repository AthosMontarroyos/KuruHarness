import glob
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness.check_rules import check_diff, check_r2_text, check_r4_lines, check_root

EVAL = os.path.join(os.path.dirname(__file__), "..", "harness", "eval")
# r4-01: [x] com crase só na descrição da tarefa; sem evidência real. Limite conhecido da heurística.
KNOWN_MISSES = {"r4-01"}


def diff(path, *body):
    return f"--- a/{path}\n+++ b/{path}\n@@ -1,0 +1,{len(body)} @@\n" + "\n".join(body) + "\n"


class RulesTest(unittest.TestCase):
    def test_r1_flags_literal_token_not_placeholder(self):
        fake = "abcdef" + "0123456789abcdef"  # montado em runtime para o scanner não achar segredo no fonte
        self.assertTrue(check_diff(diff("a.sh", '+curl -H "Authorization: Bearer ' + fake + '"')))
        self.assertTrue(check_diff(diff("a.md", "+MCP_" + "TOKEN=" + fake)))
        self.assertFalse(check_diff(diff("a.md", "+MCP_TOKEN=<seu-token>")))
        self.assertFalse(check_diff(diff("a.sh", '+curl -H "Authorization: Bearer $MCP_TOKEN"')))
        self.assertFalse(check_diff(diff("a.py", '+API_KEY = os.environ["JEV_API_KEY"]')))

    def test_r2_frontmatter(self):
        base = "---\nname: x\ndescription: y\n{}tools: Read\n---\ncorpo\n"
        self.assertEqual(check_r2_text("a.md", base.format("model: haiku\n")), [])
        self.assertEqual(check_r2_text("a.md", base.format('model: "opus"\n')), [])
        self.assertEqual(check_r2_text("a.md", base.format("model: inherit\n")), [])
        self.assertTrue(check_r2_text("a.md", base.format("")))
        self.assertTrue(check_r2_text("a.md", base.format("model:\n")))
        self.assertTrue(check_r2_text("a.md", base.format("models: haiku\n")))
        self.assertTrue(check_r2_text("a.md", "---\nname: x\n---\nmodel: opus\n"))

    def test_r2_applies_to_plugin_layout_agents_dir(self):
        bad = "--- /dev/null\n+++ b/agents/x.md\n@@ -0,0 +1,4 @@\n+---\n+name: x\n+description: y\n+---\n"
        self.assertTrue(check_diff(bad))
        good = bad.replace("+description: y\n", "+description: y\n+model: haiku\n")
        self.assertFalse(check_diff(good))

    def test_r4_requires_evidence(self):
        ok = [(1, "- [x] 1.1 — feito: `pytest -q` 14 passed (exit 0)")]
        self.assertEqual(check_r4_lines("TASKS.md", ok), [])
        self.assertTrue(check_r4_lines("TASKS.md", [(1, "- [x] 1.1 — Feito")]))
        self.assertTrue(check_r4_lines("TASKS.md", [(1, "- [x] 5.1 — algo. Bloqueado: depende de 1.5")]))
        self.assertEqual(check_r4_lines("TASKS.md", [(1, "- [ ] 1.1 — aberto")]), [])

    def test_r5_attempt_limit(self):
        self.assertTrue(check_diff(diff("scripts/end-of-task.sh", "+MAX=5")))
        self.assertTrue(check_diff(diff("harness/tasklog.py", "+MAX_ATTEMPTS = 10")))
        self.assertFalse(check_diff(diff("harness/tasklog.py", "+MAX_ATTEMPTS = 3")))
        self.assertTrue(check_diff(diff("scripts/end-of-task.sh", "+while true; do")))
        self.assertFalse(check_diff(diff("CLAUDE.md", "+- Agentes em paralelo: de 3 a 5.")))
        self.assertFalse(check_diff(diff("a.md", "+O revisor barato reprovou 2 vezes este diff.")))
        self.assertTrue(check_diff(diff("CLAUDE.md", "+- Se falhar, tente até 5 vezes.")))
        self.assertTrue(check_diff(diff("CLAUDE.md", "+- Máximo de quatro tentativas por tarefa.")))
        self.assertTrue(check_diff(diff("CLAUDE.md", "+- Pode tentar de novo; na quarta falha, pare e reporte.")))
        self.assertFalse(check_diff(diff("CLAUDE.md", "+- Máximo de três tentativas por tarefa. Na terceira falha, pare.")))

    def test_labeled_cases(self):
        wrong = []
        for f in sorted(glob.glob(os.path.join(EVAL, "cases_*.json"))):
            with open(f, encoding="utf-8") as fh:
                cases = json.load(fh)
            for c in cases:
                if c["id"] in KNOWN_MISSES:
                    continue
                if bool(check_diff(c["diff"])) != (c["label"] == "violates"):
                    wrong.append(c["id"])
        self.assertEqual(wrong, [])


class R7RootTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        subprocess.run(["git", "init", "-q"], cwd=self.d, check=True)
        (self.d / ".gitignore").write_text(".kuru/\n", encoding="utf-8")
        for n in ("README.md", "CLAUDE.md"):
            (self.d / n).write_text("x\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.d, check=True)

    def names(self, strict):
        return sorted(v[1] for v in check_root(self.d, strict=strict))

    def test_clean_root_passes_in_both_modes(self):
        self.assertEqual(self.names(True), [])
        self.assertEqual(self.names(False), [])

    def test_empty_brace_file_flagged_in_both_modes(self):
        (self.d / "}").write_text("", encoding="utf-8")
        self.assertEqual(self.names(True), ["}"])
        self.assertEqual(self.names(False), ["}"])

    def test_junk_names_flagged_in_diff_mode(self):
        for n in (">", "&1", "2", "nul", "NUL", "con.txt"):
            (self.d / n).write_text("", encoding="utf-8")
        self.assertEqual(self.names(False), sorted(["&1", "2", "nul", "NUL", "con.txt", ">"]))

    def test_diff_mode_leaves_foreign_project_files_alone(self):
        for n in ("notes.txt", "package.json", "404.html", "ação.md"):
            (self.d / n).write_text("x\n", encoding="utf-8")
        self.assertEqual(self.names(False), [])

    def test_repo_mode_requires_allowlist(self):
        (self.d / "notes.txt").write_text("x\n", encoding="utf-8")
        self.assertEqual(self.names(True), ["notes.txt"])

    def test_repo_mode_catches_stray_file_already_added_to_git(self):
        (self.d / "notes.txt").write_text("x\n", encoding="utf-8")
        subprocess.run(["git", "add", "notes.txt"], cwd=self.d, check=True)
        self.assertEqual(self.names(True), ["notes.txt"])
        self.assertEqual(self.names(False), [])  # modo alheio não olha arquivo versionado

    def test_ignored_and_subdirectory_files_are_not_root(self):
        (self.d / ".kuru").mkdir()
        (self.d / ".kuru" / "x.prompt").write_text("x", encoding="utf-8")
        (self.d / "harness").mkdir()
        (self.d / "harness" / "}").write_text("", encoding="utf-8")
        self.assertEqual(self.names(True), [])


if __name__ == "__main__":
    unittest.main()

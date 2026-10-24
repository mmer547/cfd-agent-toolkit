import json
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE = PROJECT_ROOT / "distribution" / "OpenCode-CFD-Agent"
SKILLS = PACKAGE / ".agents" / "skills"


class ClaudeCodeCompatibilityTests(unittest.TestCase):
    def test_claude_md_imports_agent_rules(self):
        text = (PACKAGE / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertEqual(text.strip(), "@AGENTS.md")

    def test_skills_have_claude_code_frontmatter(self):
        for skill_dir in sorted(p for p in SKILLS.iterdir() if p.is_dir()):
            text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"), skill_dir.name)
            frontmatter = text.split("---", 2)[1]
            self.assertIn(f"name: {skill_dir.name}\n", frontmatter)
            self.assertIn("description: ", frontmatter)

    def test_settings_block_web_and_direct_wsl(self):
        settings = json.loads(
            (PACKAGE / ".claude" / "settings.json").read_text(encoding="utf-8")
        )
        permissions = settings["permissions"]
        for rule in ("WebFetch", "WebSearch", "Bash(wsl.exe:*)", "PowerShell(wsl.exe:*)"):
            self.assertIn(rule, permissions["deny"])
        self.assertIn("Bash(python .agents/skills/* --execute*)", permissions["ask"])
        self.assertNotIn("allow", permissions)

    def test_setup_links_skills_without_copying(self):
        script = (PACKAGE / "Setup-ClaudeCode.cmd").read_bytes()
        self.assertIn(b"\r\n", script)
        self.assertIn(b'mklink /J ".claude\\skills" ".agents\\skills"', script)
        ignore = (PACKAGE / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".claude/skills/", ignore)

    def test_claude_code_guide_is_present(self):
        guide = (PROJECT_ROOT / "CLAUDE_CODE手順.md").read_text(encoding="utf-8")
        self.assertIn("Setup-ClaudeCode.cmd", guide)
        self.assertIn("@AGENTS.md", guide)
        self.assertIn("/cfd-case-agent", guide)


if __name__ == "__main__":
    unittest.main()

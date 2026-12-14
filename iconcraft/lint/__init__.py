"""Agent-First Design System Linter for IconCraft v3.0 (IC001–IC012)."""
from .linter import lint_html, lint_path, lint_svg
from .rules import LINT_RULES, LintIssue, LintReport, LintRuleMeta

__all__ = [
    "LINT_RULES",
    "LintIssue",
    "LintReport",
    "LintRuleMeta",
    "lint_html",
    "lint_path",
    "lint_svg",
]

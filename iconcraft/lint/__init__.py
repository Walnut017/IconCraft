"""Agent-First Design System Linter for IconCraft v4.0 (IC001–IC012 static + IC101–IC106 visual + IC201–IC206 WeChat)."""
from .linter import lint_html, lint_path, lint_svg
from .rules import (
    LINT_RULES,
    STATIC_LINT_RULES,
    VISUAL_LINT_RULES,
    LintIssue,
    LintReport,
    LintRuleMeta,
)
from .wechat_rules import WECHAT_LINT_RULES, lint_wechat_html

__all__ = [
    "LINT_RULES",
    "STATIC_LINT_RULES",
    "VISUAL_LINT_RULES",
    "WECHAT_LINT_RULES",
    "LintIssue",
    "LintReport",
    "LintRuleMeta",
    "lint_html",
    "lint_path",
    "lint_svg",
    "lint_wechat_html",
]

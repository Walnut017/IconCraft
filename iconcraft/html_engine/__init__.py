"""Modern offline HTML/CSS rendering engine and local headless browser bridge."""
from .browser import BrowserRenderer, browser_session, detect_browser, render
from .components import CSS as COMPONENT_CSS, STYLES as TEXTBOX_STYLES, icon, textbox
from .css_tokens import document, stylesheet
from .layouts import CSS as LAYOUT_CSS, LAYOUTS, compose, layout, page_header, render_layout

__all__ = [
    "BrowserRenderer",
    "COMPONENT_CSS",
    "LAYOUTS",
    "LAYOUT_CSS",
    "TEXTBOX_STYLES",
    "browser_session",
    "compose",
    "detect_browser",
    "document",
    "icon",
    "layout",
    "page_header",
    "render",
    "render_layout",
    "stylesheet",
    "textbox",
]

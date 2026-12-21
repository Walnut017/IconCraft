"""Multi-medium offline export engine for IconCraft v3.0."""
from .compiler import CompiledDocument, compile_spec
from .exporter import VALID_EXPORT_FORMATS, export_artifact
from .ooxml_validator import OoxmlValidationReport, validate_pptx
from .portable import build_portable_html
from .pptx_deck import write_editable_pptx_deck, write_pptx_deck
from .presets import CANVAS_PRESETS, CanvasPreset, get_preset, list_presets
from .wechat import build_wechat_html

__all__ = [
    "CANVAS_PRESETS",
    "CanvasPreset",
    "CompiledDocument",
    "OoxmlValidationReport",
    "VALID_EXPORT_FORMATS",
    "build_portable_html",
    "build_wechat_html",
    "compile_spec",
    "export_artifact",
    "get_preset",
    "list_presets",
    "validate_pptx",
    "write_editable_pptx_deck",
    "write_pptx_deck",
]

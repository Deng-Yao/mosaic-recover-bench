"""mosaic_recover: research toolkit for pixelation-mosaic information leakage.

Public API
----------
detect_mosaic_regions  find flat B x B mosaic rectangles in a screenshot
FontSpec, TemplateBank  render glyph templates for a given font/size
decode                  beam-search + coordinate-ascent template matching
make_line, decode_line  synthetic text + exact block-mean mosaic for tests

Ethics: use only on images you own or have permission to test.  The goal is
to measure how much information pixelation leaves behind and to choose safer
redaction.
"""
from .regions import MosaicRegion, detect_mosaic_regions
from .engine import (FontSpec, TemplateBank, DecodeResult, CellResult,
                     gb2312_level1, common_charset, decode, render_alpha,
                     find_font, find_any_cjk_font, DEFAULT_FONTS)
from .synthetic import make_line, decode_line, SyntheticLine

__all__ = ["MosaicRegion", "detect_mosaic_regions", "FontSpec", "TemplateBank",
           "DecodeResult", "CellResult", "gb2312_level1", "common_charset", "decode",
           "render_alpha", "find_font", "DEFAULT_FONTS",
           "find_any_cjk_font",
           "make_line", "decode_line", "SyntheticLine"]

"""Doxtr theme-core integration package for doxtr-mdr."""

from __future__ import annotations

from doxtr_mdr.integration.doxtr import (
    MDR_COLOR_EXPRESSIONS,
    apply_doxtr_semantic_colors,
    build_mdr_color_preamble,
    detect_doxtr_features,
    get_landscape_min_columns,
    resolve_mdr_palette_colors,
    wrap_longtable_in_landscape,
)

__all__ = [
    "MDR_COLOR_EXPRESSIONS",
    "apply_doxtr_semantic_colors",
    "build_mdr_color_preamble",
    "detect_doxtr_features",
    "get_landscape_min_columns",
    "resolve_mdr_palette_colors",
    "wrap_longtable_in_landscape",
]

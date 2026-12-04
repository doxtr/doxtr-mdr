"""Custom exceptions for doxtr-mdr."""

from __future__ import annotations


class MdrError(Exception):
    """Base exception for doxtr-mdr."""


class MdrValidationError(MdrError):
    """Raised when a decision payload fails schema or constraint validation."""


class MdrNotFoundError(MdrError):
    """Raised when a requested decision ID cannot be found."""


class MdrCycleError(MdrValidationError):
    """Raised when a supersession relationship would introduce a cycle."""


class MdrSyncConflictError(MdrError):
    """Raised when RST <-> JSON bidirectional sync encounters an unresolved conflict."""


class MdrRstWriteError(MdrError):
    """Raised when writing surgical updates back to an RST file fails."""

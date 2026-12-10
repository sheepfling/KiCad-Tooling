"""Shared fail-closed errors for Gerber X2 export analysis."""


class IncompleteGerberEvidence(ValueError):
    """Raised when export evidence cannot be evaluated within the supported profile."""

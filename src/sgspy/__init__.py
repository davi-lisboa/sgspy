"""Client for querying Banco Central do Brasil's SGS time series."""

from .sgs import get, get_v2


__all__ = ["get", "get_v2"]

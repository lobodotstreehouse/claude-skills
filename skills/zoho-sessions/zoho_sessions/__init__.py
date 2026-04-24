"""zoho_sessions — per-product authenticated session adapters for Zoho products.

Each adapter owns the quirks of ONE Zoho surface. Do not try to unify them;
Desk, Sites, CRM, Cliq, and Mail each use a different auth/CSRF scheme and
the 'unified session' is a myth (verified empirically 2026-04-23).
"""
from .desk import DeskSession
from .sites import SitesSession

__all__ = ["DeskSession", "SitesSession"]

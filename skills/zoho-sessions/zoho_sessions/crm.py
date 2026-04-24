"""Zoho CRM adapter — NOT IMPLEMENTED.

Empirical finding 2026-04-23: the cookie+CSRF pattern that works for Desk
does NOT work for Zoho CRM. CRM uses `iamcsrcoo=...` tokens and the v7 REST
API (/crm/v7/*) redirects cookie-only callers to an accounts.zoho.com login
page (HTTP 404 HTML response).

The supported path is OAuth: register a self-client at
https://api-console.zoho.com, obtain an access token via refresh token, and
call the API with `Authorization: Zoho-oauthtoken <token>`.

When implementing, prefer the existing butler-button-skills MCP tools
(get_new_leads, convert_lead, update_deal_stage, etc.) which already handle
the OAuth dance. Only build a CRMSession wrapper if you hit gaps in that set.
"""


class CRMSession:
    def __init__(self, *args, **kwargs):
        raise NotImplementedError(
            "CRMSession is not implemented. Use the butler-button-skills MCP "
            "tools (get_new_leads, update_deal_stage, search_contacts, etc.) "
            "or implement OAuth-bearer auth against /crm/v7 directly. "
            "See zoho_sessions/crm.py module docstring for context.")

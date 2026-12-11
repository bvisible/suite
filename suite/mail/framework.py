"""Frappe lifecycle adapters for Mail's request-scoped resources."""

# //// Neoffice — Python 3.12 graft (upstream targets 3.14, where PEP 649 makes
# //// annotations lazy): without it `"X" | None` raises TypeError. Drop it at 3.14.
from __future__ import annotations

import frappe


def close_mail_clients() -> None:
    """Close Mail HTTP pools after a request or background job finishes."""
    clients = getattr(frappe.local, "mail_http_clients", [])
    frappe.local.mail_http_clients = []
    for client in clients:
        client.close()

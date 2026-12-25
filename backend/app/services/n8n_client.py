"""Async HTTP client to trigger outbound n8n automation webhooks (Telegram alerts, email dispatch, accounting sync)."""

from typing import Any
import httpx

from app.config import settings


def dispatch_to_n8n(event_type: str, payload: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    """Send structured action payload to configured n8n webhook URL.
    Gracefully records a simulated preview when N8N_*_WEBHOOK_URL is not configured yet.
    """
    if event_type == "HITL_ALERT":
        url = settings.n8n_alert_webhook_url.strip()
    else:
        url = settings.n8n_action_webhook_url.strip()

    envelope = {"event_type": event_type, **payload}

    if not url:
        return False, {
            "mode": "preview_not_configured",
            "event_type": event_type,
            "note": "Set N8N_ACTION_WEBHOOK_URL / N8N_ALERT_WEBHOOK_URL in .env to fire live n8n workflows.",
            "payload_preview": envelope,
        }

    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(url, json=envelope)
            return resp.is_success, {
                "mode": "live_n8n",
                "url": url,
                "status_code": resp.status_code,
                "body": resp.text[:400],
            }
    except Exception as exc:
        return False, {
            "mode": "live_n8n_error",
            "url": url,
            "error": str(exc),
        }

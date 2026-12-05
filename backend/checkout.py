"""Stripe Checkout and the paid-order webhook."""

from __future__ import annotations

import json
import os

import stripe
from fastapi import HTTPException, status

from backend.auth import load_dotenv
from backend.database import CartError, fulfill_paid_order, price_cart

METADATA_LIMIT = 500


class StripeNotConfigured(Exception):
    """A required Stripe environment variable is missing."""


def _env(name: str) -> str:
    load_dotenv()
    return os.environ.get(name, "").strip()


def secret_key() -> str:
    return _env("STRIPE_SECRET_KEY")


def publishable_key() -> str:
    return _env("NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY") or _env("STRIPE_PUBLISHABLE_KEY")


def webhook_secret() -> str:
    return _env("STRIPE_WEBHOOK_SECRET")


def create_checkout_session(
    *,
    customer_name: str,
    customer_email: str,
    items: list[dict],
    success_url: str,
    cancel_url: str,
) -> str:
    priced = price_cart(items)
    key = secret_key()
    if not key:
        raise StripeNotConfigured("Add STRIPE_SECRET_KEY to .env, then try checkout again.")
    packed = json.dumps(
        [
            {"id": line["product_id"], "size": line["size"], "qty": line["quantity"]}
            for line in priced
        ],
        separators=(",", ":"),
    )
    if len(packed) > METADATA_LIMIT:
        raise CartError("The bag is too large to check out in one payment.")

    stripe.api_key = key
    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=customer_email,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={"customer_name": customer_name[:METADATA_LIMIT], "items": packed},
        line_items=[
            {
                "quantity": line["quantity"],
                "price_data": {
                    "currency": "usd",
                    "unit_amount": line["unit_amount"],
                    "product_data": {"name": f"{line['name']} · size {line['size']}"},
                },
            }
            for line in priced
        ],
    )
    url = session.get("url") if isinstance(session, dict) else session.url
    if not url:
        raise stripe.StripeError("Stripe did not return a checkout URL.")
    return url


def _lines_from_session(session: dict) -> list[dict]:
    raw = (session.get("metadata") or {}).get("items") or "[]"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    lines: list[dict] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        try:
            product_id = int(item["id"])
            quantity = int(item["qty"])
            size = str(item.get("size") or "").strip()
        except (KeyError, TypeError, ValueError):
            continue
        if product_id < 1 or quantity < 1 or not size:
            continue
        lines.append({"product_id": product_id, "size": size, "quantity": quantity})
    return lines


def handle_webhook(payload: bytes, signature: str | None) -> None:
    secret = webhook_secret()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Add STRIPE_WEBHOOK_SECRET to .env.",
        )
    if not signature:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Stripe signature.")
    try:
        event = stripe.Webhook.construct_event(payload, signature, secret)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload.") from exc
    except stripe.SignatureVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Stripe signature.",
        ) from exc

    if event["type"] != "checkout.session.completed":
        return

    session_obj = event["data"]["object"]
    session = session_obj.to_dict() if hasattr(session_obj, "to_dict") else dict(session_obj)
    if session.get("payment_status") not in ("paid", "no_payment_required"):
        return

    session_id = str(session.get("id") or "").strip()
    if not session_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Checkout session is missing an id.")

    details = session.get("customer_details") or {}
    metadata = session.get("metadata") or {}
    amount = session.get("amount_total") or 0
    fulfill_paid_order(
        stripe_session_id=session_id,
        customer_name=str(details.get("name") or metadata.get("customer_name") or "Customer"),
        customer_email=str(details.get("email") or session.get("customer_email") or "unknown"),
        lines=_lines_from_session(session),
        total=round(int(amount) / 100, 2),
    )

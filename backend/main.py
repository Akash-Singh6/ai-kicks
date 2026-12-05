"""AI Kickz API and static frontend.

Run from the project root:

    uvicorn backend.main:app --reload
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import stripe
from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from backend.auth import get_settings, require_admin
from backend.checkout import (
    StripeNotConfigured,
    create_checkout_session,
    handle_webhook,
    publishable_key,
)
from backend.database import (
    CartError,
    create_product,
    delete_product,
    get_product,
    init_db,
    list_orders,
    list_products,
    update_order_status,
    update_product,
)

STORAGE_BUCKET = "product-images"

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    brand: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    price: float = Field(gt=0, le=100000)
    sizes: str = Field(default="", max_length=200)
    image_url: str = Field(default="", max_length=2000)
    stock: int = Field(default=0, ge=0, le=100000)

    @field_validator("name", "brand", "description", "sizes", "image_url")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("name", "brand")
    @classmethod
    def require_text(cls, value: str) -> str:
        if not value:
            raise ValueError("must not be blank")
        return value

    @field_validator("price")
    @classmethod
    def round_price(cls, value: float) -> float:
        return round(value, 2)

    @field_validator("sizes")
    @classmethod
    def normalize_sizes(cls, value: str) -> str:
        parts = [part.strip() for part in value.split(",") if part.strip()]
        return ", ".join(parts)

    @field_validator("image_url")
    @classmethod
    def check_image_url(cls, value: str) -> str:
        if value and not value.startswith(("http://", "https://")):
            raise ValueError("image URL must start with http:// or https://")
        return value


class ProductOut(ProductIn):
    id: int
    created_at: str


class OrderOut(BaseModel):
    id: int
    customer_name: str
    customer_email: str
    items: str
    total: float
    status: Literal["Paid", "Shipped"]
    created_at: str


class OrderStatusIn(BaseModel):
    status: Literal["Paid", "Shipped"]


class CartItemIn(BaseModel):
    product_id: int = Field(ge=1)
    size: str = Field(min_length=1, max_length=40)
    quantity: int = Field(ge=1, le=20)

    @field_validator("size")
    @classmethod
    def strip_size(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("choose a size")
        return cleaned


class CheckoutIn(BaseModel):
    customer_name: str = Field(min_length=1, max_length=120)
    customer_email: str = Field(min_length=3, max_length=200)
    items: list[CartItemIn] = Field(min_length=1, max_length=20)

    @field_validator("customer_name", "customer_email")
    @classmethod
    def strip_customer(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        return cleaned

    @field_validator("customer_email")
    @classmethod
    def check_email(cls, value: str) -> str:
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("enter a valid email")
        return value


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Kickz", lifespan=lifespan)


@app.get("/api/products", response_model=list[ProductOut])
def read_products(q: str = Query(default="", max_length=120)):
    return list_products(q)


@app.get("/api/products/{product_id}", response_model=ProductOut)
def read_product(product_id: int):
    product = get_product(product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@app.get("/api/config")
def public_config():
    settings = get_settings()
    return {
        "supabaseUrl": settings.url,
        "supabaseAnonKey": settings.anon_key,
        "storageBucket": STORAGE_BUCKET,
        "stripePublishableKey": publishable_key(),
    }


@app.post("/api/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def add_product(payload: ProductIn, _: dict = Depends(require_admin)):
    return create_product(payload.model_dump())


@app.put("/api/products/{product_id}", response_model=ProductOut)
def edit_product(product_id: int, payload: ProductIn, _: dict = Depends(require_admin)):
    product = update_product(product_id, payload.model_dump())
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@app.delete("/api/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_product(product_id: int, _: dict = Depends(require_admin)):
    if not delete_product(product_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")


@app.get("/api/orders", response_model=list[OrderOut])
def read_orders(_: dict = Depends(require_admin)):
    return list_orders()


@app.patch("/api/orders/{order_id}", response_model=OrderOut)
def edit_order(order_id: int, payload: OrderStatusIn, _: dict = Depends(require_admin)):
    order = update_order_status(order_id, payload.status)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


@app.post("/api/checkout")
def start_checkout(payload: CheckoutIn, request: Request):
    base = str(request.base_url).rstrip("/")
    try:
        url = create_checkout_session(
            customer_name=payload.customer_name,
            customer_email=payload.customer_email,
            items=[item.model_dump() for item in payload.items],
            success_url=f"{base}/checkout/success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{base}/checkout/cancel",
        )
    except CartError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except StripeNotConfigured as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except stripe.StripeError as exc:
        message = getattr(exc, "user_message", None) or "Stripe could not start checkout."
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=message) from exc
    return {"url": url}


@app.post("/api/webhooks/stripe")
async def stripe_webhook(request: Request):
    payload = await request.body()
    handle_webhook(payload, request.headers.get("stripe-signature"))
    return {"received": True}


@app.get("/")
def storefront():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/checkout/success")
def checkout_success():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/checkout/cancel")
def checkout_cancel():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/admin/login")
def stockroom_login():
    return FileResponse(FRONTEND_DIR / "login.html")


@app.get("/admin")
def stockroom():
    return FileResponse(FRONTEND_DIR / "admin.html")


app.mount("/", StaticFiles(directory=FRONTEND_DIR), name="frontend")

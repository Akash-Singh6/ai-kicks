# AI Kickz

A full-stack e-commerce sneaker storefront featuring a shopping interface, a protected admin dashboard for inventory and order management, Supabase authentication and PostgreSQL persistence, and Stripe Checkout payment processing.

## Key Features
- **Customer Storefront (`frontend/index.html`, `app.js`):** Browse sneakers, view product details, manage cart items, and complete purchases.
- **Authentication & Sessions (`frontend/login.html`, `session.js`, `backend/auth.py`):** User and admin login powered by Supabase Auth.
- **Admin Dashboard (`frontend/admin.html`, `admin.js`):** Protected management panel to add/update products and track customer orders.
- **Stripe Checkout & Webhooks (`backend/checkout.py`):** Payment sessions via Stripe Checkout with webhook handling to confirm orders.
- **REST API & Database (`backend/main.py`, `backend/database.py`):** FastAPI backend connected to Supabase (PostgreSQL).

## Tech Stack
- **Frontend:** HTML5, CSS3, Vanilla JavaScript
- **Backend:** Python, FastAPI
- **Database & Auth:** Supabase (PostgreSQL + Supabase Auth)
- **Payments:** Stripe Checkout & Webhooks

## Local Setup
1. **Clone the repository:**
   `git clone https://github.com/Akash-Singh6/ai-kicks.git && cd ai-kicks`
2. **Install dependencies:**
   `pip install -r requirements.txt` and `npm install`
3. **Configure environment variables:**
   Create a `.env` file in the project root with `SUPABASE_URL`, `SUPABASE_KEY`, `STRIPE_SECRET_KEY`, and `STRIPE_WEBHOOK_SECRET`.
4. **Start the FastAPI backend:**
   `uvicorn backend.main:app --reload`

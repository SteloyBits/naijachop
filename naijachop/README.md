# NaijaChop Food Ordering REST API

A complete REST API for **NaijaChop**, built with **FastAPI** and **Pydantic v2**, using strictly **in-memory Python lists and dictionaries** (no database).

## Project Structure

- `main.py` — FastAPI application, CORS middleware, business logic, and all 12 endpoints.
- `models.py` — Nested Pydantic v2 models, enums (`OrderStatus`, `PaymentMethod`), and strict field validation rules.
- `store.py` — In-memory storage (`meals_db`, `orders_db`) pre-seeded with 10 Nigerian & continental menu items across `local`, `continental`, `snacks`, and `drinks` (including 1 unavailable meal, ID `8`, for validation testing).
- `test_api.py` — Automated `pytest` suite covering all endpoints, query filters, validation failures, and order lifecycle rules.
- `requirements.txt` — Python dependencies.

---

## 1. Installation

Create and activate a virtual environment (optional if already active), then install dependencies:

```bash
pip install -r naijachop/requirements.txt
```

Or from inside the `naijachop/` directory:

```bash
cd naijachop
pip install -r requirements.txt
```

---

## 2. Running the API Server

The application supports both launch styles:

**Option A — From inside `naijachop/`:**
```bash
cd naijachop
uvicorn main:app --reload
```

**Option B — From the repository root:**
```bash
uvicorn naijachop.main:app --reload
```

Once running, access:
- **API Base URL:** `http://127.0.0.1:8000`
- **Swagger UI (Interactive Docs):** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

---

## 3. Running Automated Tests

From the repository root:

```bash
pytest -v
```

Or from inside `naijachop/`:

```bash
cd naijachop
pytest -v
```

---

## 4. API Endpoints Overview (All 12 Required Endpoints)

### A. General Endpoints
| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Welcome message & API metadata |
| `GET` | `/health` | Health status with live in-memory meal & order counts |

### B. Meal Management Endpoints
| Method | Endpoint | Query Params / Notes |
|---|---|---|
| `GET` | `/meals` | Optional: `category` (case-insensitive), `is_available` (`true`/`false`), `search` (case-insensitive name substring) |
| `GET` | `/meals/{meal_id}` | Retrieve a single meal (`200` or `404`) |
| `POST` | `/meals` | Create a new meal (`201 Created` or `422`) |
| `PUT` | `/meals/{meal_id}` | Update an existing meal (`200`, `404`, or `422`; empty `{}` rejected) |
| `DELETE` | `/meals/{meal_id}` | Delete a meal (`200` with deleted meal or `404`) |

### C. Order Management Endpoints
| Method | Endpoint | Query Params / Notes |
|---|---|---|
| `GET` | `/orders` | Optional: `status` (case-insensitive `pending`, `processing`, `completed`, `cancelled`), `customer_email` (case-insensitive) |
| `GET` | `/orders/{order_id}` | Retrieve a single order (`200` or `404`) |
| `POST` | `/orders` | Place a new order (`201 Created`; validates meal existence `404`, availability `400`, consolidates duplicate `meal_id` entries, computes `total_amount`, defaults `status` to `pending`) |
| `PUT` | `/orders/{order_id}` | Update an existing order (`200`, `400` if cancelled or unavailable meal, `404`, or `422`) |
| `DELETE` | `/orders/{order_id}` | Soft-cancels order by setting `status` to `cancelled` (`200`, `400` if already cancelled or completed, or `404`) |

---

## 5. Sample JSON Payloads for Testing

### Create Meal (`POST /meals`)
```json
{
  "name": "Catfish Pepper Soup & Agidi",
  "description": "Aromatic spicy Nigerian catfish pepper soup served hot with wrapped agidi.",
  "price": 4800.0,
  "category": "local",
  "is_available": true
}
```

### Update Meal (`PUT /meals/1`)
```json
{
  "price": 3800.0,
  "is_available": true
}
```

### Place Order (`POST /orders`)
```json
{
  "customer": {
    "name": "Chinedu Okafor",
    "email": "chinedu.okafor@example.com",
    "phone": "+2348031112233"
  },
  "delivery_address": {
    "street": "22 Adeola Odeku Street, Victoria Island",
    "city": "Lagos",
    "state": "Lagos State"
  },
  "items": [
    { "meal_id": 1, "quantity": 2 },
    { "meal_id": 9, "quantity": 2 }
  ],
  "payment_method": "bank transfer"
}
```

### Update Order (`PUT /orders/1`)
```json
{
  "status": "processing",
  "payment_method": "card"
}
```

---

## 6. Testing & Capturing Swagger UI Screenshots (Submission Checklist)

Per Section 9 of `fast-task.md`, follow these steps to test all 12 endpoints and capture submission screenshots:

1. Start the API server (`uvicorn main:app --reload` inside `naijachop/`).
2. Open **`http://127.0.0.1:8000/docs`** in your browser.
3. Expand and execute each endpoint with **"Try it out" -> "Execute"**, capturing screenshots of the request and `200`/`201` (plus error handling) responses:
   - **General:** `GET /`, `GET /health`
   - **Meals:**
     - `GET /meals` (unfiltered and with `category=drinks`, `is_available=false`, `search=jollof`)
     - `GET /meals/1`
     - `POST /meals` (using the sample JSON above)
     - `PUT /meals/1`
     - `DELETE /meals/11` (the newly created meal)
   - **Orders:**
     - `POST /orders` (valid order -> `201 Created`, plus attempting meal ID `8` -> `400 Bad Request` unavailable meal)
     - `GET /orders` (unfiltered and filtered by `status=pending` & `customer_email`)
     - `GET /orders/1`
     - `PUT /orders/1` (update status to `processing`)
     - `DELETE /orders/1` (cancels order, setting `status` to `cancelled` without deleting it)

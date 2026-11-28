# NaijaChop & NaijaMart — Web Frontend & SQL Explorer (`frontend/`)

A zero-build, responsive, accessible web application serving two cleanly separated workspaces:

1. **NaijaChop Food Ordering & Admin Studio** — Live REST API client connected via `fetch` to the NaijaChop FastAPI backend (`fast-task.md`).
2. **NaijaMart MySQL Inventory Explorer** — Standalone visual showcase of the `naijamart_db.products` MySQL schema, realistic Nigerian market dataset, and interactive SQL query playground (`mysql_task.md`), with **zero coupling** to FastAPI.

## Files

| File | Purpose |
|---|---|
| `index.html` | Semantic HTML5 shell (`header`, `nav`, `main`, `section`, `aside`, `footer`), accessible modals (`role="dialog"`), and ARIA live toast region. |
| `styles.css` | Nigerian culinary & modern market design system (deep emerald palm green `#0F5132`, warm jollof terracotta spice `#D95D24`, warm alabaster `#FBF9F5`), responsive grids, and SQL syntax highlighting. |
| `app.js` | Zero-dependency ES6+ application logic: live FastAPI CRUD client, cart & checkout, Pydantic-aligned validation, FastAPI error parsing, strict `escapeHtml()` XSS protection, and standalone NaijaMart SQL simulator. |

## Quick Start

Because this frontend has **zero build dependencies**, you can serve it directly with Python or any static file server (recommended over `file://` for clean CORS origin handling):

```bash
# From the repository root
python -m http.server 5500 --directory frontend
```

Then open [http://127.0.0.1:5500](http://127.0.0.1:5500) in your browser.

### Connecting to the NaijaChop FastAPI Backend

1. Start the FastAPI server from `naijachop/`:
   ```bash
   uvicorn main:app --reload
   ```
2. By default, the frontend connects to `http://127.0.0.1:8000` (configurable directly in the header API URL bar and persisted in `localStorage`).
3. Ensure CORS is enabled on the FastAPI app so browser requests from your frontend origin succeed.

## API Contract Coverage (NaijaChop)

| Endpoint | Frontend Feature |
|---|---|
| `GET /` | Live welcome banner in the hero header |
| `GET /health` | Live status indicator pill (`API online` / `API Offline`) |
| `GET /meals` | Catalog with debounced `search`, `category`, and `is_available` query filters |
| `GET /meals/{meal_id}` | Fetches fresh meal details when opening the Edit Meal modal |
| `POST /meals` | "Add New Meal" modal with client-side validation mirroring Pydantic rules |
| `PUT /meals/{meal_id}` | "Edit" meal modal prefilled with fresh server values |
| `DELETE /meals/{meal_id}` | Accessible confirmation dialog and menu removal |
| `POST /orders` | Interactive Order Cart & Checkout sending nested `customer`, `delivery_address`, `items`, and `payment_method` |
| `GET /orders` | Orders Management panel with `status` and `customer_email` filters |
| `GET /orders/{order_id}` | Fetches fresh order details when opening the Edit Order modal |
| `PUT /orders/{order_id}` | Inline status transition (`pending`, `processing`, `completed`, `cancelled`) and "Edit Details" modal |
| `DELETE /orders/{order_id}` | Order cancellation confirming transition to `cancelled` (supports both `{ message, order }` and bare `order` responses) |

## Standalone MySQL Showcase (NaijaMart)

Switch to the **NaijaMart SQL Explorer** tab to explore:

- **Schema Card**: All 7 columns (`id`, `name`, `description`, `category`, `price`, `quantity`, `created_at`) with data types, constraints, and one-click `Copy CREATE DDL`.
- **Interactive SQL Query Playground**: All required queries from `mysql_task.md` — Sections 1–3 (`CREATE DATABASE`, `CREATE TABLE`, `INSERT`), Section 4 (all 5 `SELECT` queries with live category filter), Section 5 (all 4 `ORDER BY` / `LIMIT` queries), Section 6 (all 3 `UPDATE ... WHERE` queries), and Section 7 (`DELETE ... WHERE` + verify `SELECT`), complete with one-click **Copy SQL**, live sandbox mutation previews, and **Reset Sandbox Dataset**.

## Security & Accessibility Highlights

- **XSS Prevention**: All API responses, form errors, and SQL tokens are escaped via `escapeHtml()` before DOM insertion; zero inline `onclick` attributes.
- **Accessibility**: Semantic landmarks, skip-to-content link, WCAG AA color contrast, keyboard-accessible modals (`Escape` to close, `Tab`/`Shift+Tab` focus trap, focus restoration), `aria-invalid` form validation feedback, and ARIA live regions for status updates and error toasts.

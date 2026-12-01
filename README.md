# NaijaChop Food Ordering API

A simple FastAPI REST API for managing meals and customer orders using Pydantic models and in-memory Python lists/dictionaries.

## How to run

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open `http://127.0.0.1:8000/docs` in your browser to test the endpoints in Swagger UI.

## Swagger UI Test Screenshots

Viewing the Swagger UI home page with the general and meal endpoints.
![Swagger UI all endpoints](screenshots/Screenshot%20%287%29.png)

Testing `GET /meals` to fetch all available meals from memory (200 OK).
![GET /meals response](screenshots/Screenshot%20%286%29.png)

Entering `meal_id = 5` in `GET /meals/{meal_id}` to fetch a specific meal.
![GET /meals/{meal_id} request](screenshots/Screenshot%20%285%29.png)

Response from `GET /meals/5` returning the Nigerian Meat Pie & Zobo Combo (200 OK).
![GET /meals/5 response](screenshots/Screenshot%20%284%29.png)

Testing `POST /orders` to place a new order and auto-calculate the total amount with `pending` status (201 Created).
![POST /orders response](screenshots/Screenshot%20%283%29.png)

Testing `PUT /orders/1` to update order 1's status to `completed` (200 OK).
![PUT /orders/1 response](screenshots/Screenshot%20%282%29.png)

Viewing all Pydantic request and response model schemas generated in Swagger UI.
![Swagger UI Pydantic schemas](screenshots/Screenshot%20%281%29.png)

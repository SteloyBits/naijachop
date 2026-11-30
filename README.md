# NaijaChop & NaijaMart

This repo has my two backend tasks:

- `naijachop/` - A FastAPI food ordering API using Pydantic and Python lists/dicts in memory (no database).
- `naijamart/` - A MySQL inventory database script (`naijamart_db`) for NaijaMart.

## NaijaChop (FastAPI)

To run the API locally:

```bash
cd naijachop
pip install -r requirements.txt
uvicorn main:app --reload
```

Once it starts, you can test the endpoints at `http://127.0.0.1:8000/docs`.

![Swagger UI](./naijachop/screenshots/Screenshot%20(7).png)

Look at more screenshots for NaijaChop [here](./naijachop/README.md)

## NaijaMart (MySQL)

The SQL file is in `naijamart/naijamart_inventory.sql`. Check `naijamart/README.md` for how to run it in MySQL.

Look at more screenshots for NaijaMart [here](./naijamart/README.md)
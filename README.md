# NaijaChop & NaijaMart — Collaborative Assignment Repository

This repository contains the collaborative implementation of both assignment tasks:

1. **NaijaChop Food Ordering REST API (`naijachop/`)** — Built with FastAPI, Pydantic, and strictly in-memory Python lists/dictionaries (no database), per [`fast-task.md`](./fast-task.md).
2. **NaijaMart Inventory Management Database (`naijamart/`)** — Standalone MySQL database (`naijamart_db`) and SQL operations script (`naijamart_inventory.sql`) for managing Nigerian market products, per [`mysql_task.md`](./mysql_task.md).
3. **Interactive Web Frontend & SQL Explorer (`frontend/`)** — Responsive UI/UX client connected to the NaijaChop REST API for managing meals and orders, paired with an interactive NaijaMart SQL schema and query explorer.

## Team Structure & Git Workflow

- **Central Repository:** `./central-repo.git` (bare Git remote configured as `origin`)
- **FastAPI Specialist** (`feat/fastapi-naijachop`) — Owns `naijachop/`
- **Backend Engineer** (`feat/mysql-naijamart`) — Owns `naijamart/`
- **Frontend Engineer & UI/UX Designer** (`feat/frontend-uiux`) — Owns `frontend/`
- **Code Reviewer** — Audits all pushed branches against assignment specs and provides feedback before merging to `main`

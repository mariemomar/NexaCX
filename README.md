# NexaCX

## running the app 
```bash
uv run uvicorn src.nexacx.main:app --reload
```


alembic
## check changes and do a version
```bash
uv run alembic revision --autogenerate -m ""

```
## To apply the migration to your database: Run:
```bash
uv run alembic upgrade head
```

## run seed
```bash
uv run python -m src.nexacx.db.seed
```
## if error of DEBUG
```bash
python src/nexacx/db/seed.py 
```

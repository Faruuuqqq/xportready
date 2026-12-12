"""Wait for the API's Alembic migration before starting the worker."""
import time
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.storage import engine

def main():
    for attempt in range(60):
        try:
            with engine().connect() as conn:
                if conn.execute(text("SELECT to_regclass('document_jobs')")).scalar():
                    return
        except SQLAlchemyError:
            pass
        time.sleep(2)
    raise RuntimeError("Document jobs schema not available")

if __name__=="__main__":
    main()

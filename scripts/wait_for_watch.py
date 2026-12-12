import time
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.storage import engine

def main():
    for _ in range(60):
        try:
            with engine().connect() as conn:
                if conn.execute(text("SELECT to_regclass('regulation_checks')")).scalar():
                    return
        except SQLAlchemyError:
            pass
        time.sleep(2)
    raise RuntimeError("Watch migration not available")

if __name__=="__main__":
    main()

"""Operator-only account provisioning; no registration route or session issuance."""
import argparse
from getpass import getpass
import uuid
from sqlalchemy import text
from app import auth,storage

def provision(email,password):
    auth.require_config()
    email=auth.normalize_email(email)
    auth.Credentials(email=email,password=password)
    with storage.engine().begin() as conn:
        created=conn.execute(text("""
            INSERT INTO accounts(id,email,password_hash) VALUES (:id,:email,:password)
            ON CONFLICT(email) DO NOTHING RETURNING id
        """),{"id":uuid.uuid4().hex,"email":email,"password":auth.hasher.hash(password)}).scalar_one_or_none()
    if created is None:raise ValueError("Account already exists; no changes made")
    return created

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    args=parser.parse_args()
    password=getpass("New account password (12–128 characters): ")
    if password!=getpass("Confirm password: "):raise SystemExit("Passwords do not match")
    provision(args.email,password)
    print("Account created. Sign in through the application.")

if __name__=="__main__":main()

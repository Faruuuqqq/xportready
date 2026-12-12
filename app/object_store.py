"""Private originals. Filesystem for local tests; S3-compatible storage for Compose."""
import os
import re
from pathlib import Path

MAX_BYTES=5*1024*1024

def checked_key(key):
    if not re.fullmatch(r"[0-9a-f]{32}/[0-9a-f]{32}",key):
        raise ValueError("Invalid object key")
    return key

def local_path(key):
    return Path(os.getenv("XPORTREADY_OBJECT_DIR","/objects")) / checked_key(key)

def client():
    import boto3
    from botocore.config import Config
    return boto3.client("s3",endpoint_url=os.environ["XPORTREADY_S3_ENDPOINT"],
                        aws_access_key_id=os.environ["XPORTREADY_S3_ACCESS_KEY"],
                        aws_secret_access_key=os.environ["XPORTREADY_S3_SECRET_KEY"],
                        region_name="us-east-1",config=Config(connect_timeout=5,read_timeout=15,retries={"max_attempts":2},s3={"addressing_style":"path"}))

def bucket():
    return os.getenv("XPORTREADY_S3_BUCKET","xportready-private")

def use_s3():
    return os.getenv("XPORTREADY_OBJECT_STORE","local")=="s3"

def put(key,data):
    checked_key(key)
    if not 0<len(data)<=MAX_BYTES:
        raise ValueError("Invalid file size")
    if use_s3():
        client().put_object(Bucket=bucket(),Key=key,Body=data,ContentType="application/octet-stream")
    else:
        path=local_path(key)
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with path.open("xb") as stream:
            stream.write(data)
        path.chmod(0o600)

def get(key):
    checked_key(key)
    if use_s3():
        body=client().get_object(Bucket=bucket(),Key=key)["Body"]
        try:
            data=body.read(MAX_BYTES+1)
        finally:
            body.close()
    else:
        with local_path(key).open("rb") as stream:
            data=stream.read(MAX_BYTES+1)
    if not 0<len(data)<=MAX_BYTES:
        raise ValueError("Invalid stored file size")
    return data

def delete(key):
    checked_key(key)
    if use_s3():
        client().delete_object(Bucket=bucket(),Key=key)
    else:
        local_path(key).unlink(missing_ok=True)

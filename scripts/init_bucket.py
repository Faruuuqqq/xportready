"""Create a private demo bucket; never make it public."""
import time
from botocore.exceptions import ClientError, BotoCoreError
from app.object_store import client,bucket

def main():
    for attempt in range(30):
        try:
            s3=client()
            try:
                s3.head_bucket(Bucket=bucket())
            except ClientError as exc:
                if str(exc.response["Error"]["Code"]) not in {"404","NoSuchBucket","NotFound"}:
                    raise
                s3.create_bucket(Bucket=bucket())
            print("Private object bucket available")
            return
        except (ClientError,BotoCoreError):
            if attempt==29:
                raise
            time.sleep(2)
if __name__=="__main__":
    main()

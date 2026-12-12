"""Manual, opt-in monitoring of curated public HTML sources.

Review site access terms/robots guidance before using --fetch. No automatic adoption.
"""
import argparse
import time
from app.main import SOURCES
from app.regulation_watch import fetch_page,record

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Explicitly request live public page fetching")
    parser.add_argument("--source-id",help="Limit to a curated source ID")
    args=parser.parse_args()
    sources=[s for s in SOURCES if not args.source_id or s["id"]==args.source_id]
    if not sources:parser.error("Unknown source ID")
    urls=list(dict.fromkeys(s["url"] for s in sources))
    if not args.fetch:
        for url in urls:print(url)
        return
    failures=0
    for url in urls:
        try:
            print(record(url,fetch_page(url,SOURCES),SOURCES),url)
        except Exception as exc:
            failures+=1
            print("check_failed",url,type(exc).__name__)
        time.sleep(2)
    if failures:raise SystemExit(1)

if __name__=="__main__":
    main()

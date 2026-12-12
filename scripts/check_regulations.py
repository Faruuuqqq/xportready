"""Manual curated source monitoring. Review access terms and robots guidance first."""
import argparse
import time
from app.main import SOURCES
from app.watch_scheduler import check_source

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch",action="store_true",help="Explicitly request public-page fetching")
    parser.add_argument("--source-id",help="Limit to a curated source ID")
    args=parser.parse_args()
    sources=[s for s in SOURCES if not args.source_id or s["id"]==args.source_id]
    if not sources:parser.error("Unknown source ID")
    unique={s["url"]:s["id"] for s in sources}
    if not args.fetch:
        for url in unique:print(url)
        return
    failures=0
    for url,sid in unique.items():
        try:
            outcome=check_source(sid,SOURCES,trigger="manual")
            print(outcome,url)
            failures+=outcome not in {"baseline","changed","unchanged"}
        except Exception as exc:
            failures+=1
            print("check_failed",url,type(exc).__name__)
        time.sleep(2)
    if failures:raise SystemExit(1)

if __name__=="__main__":
    main()

"""Entry point for local refresh and GitHub Actions."""
import logging,os
from services.collector import update
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(name)s: %(message)s")
if __name__=="__main__":
    max_pages=int(os.getenv("MAX_PAGES","0")) or None
    max_details=int(os.getenv("MAX_DETAILS","0")) or None
    count,errors=update(path=os.getenv("DATA_PATH","data/contests.json"),max_pages=max_pages,max_details=max_details)
    print(f"저장된 공모전 {count}건")
    for error in errors: print(f"수집 안내: {error}")

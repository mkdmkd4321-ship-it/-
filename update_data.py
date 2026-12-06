"""Entry point for local refresh and GitHub Actions."""
import logging,os
from services.collector import update
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(name)s: %(message)s")
if __name__=="__main__":
    count,errors=update(path=os.getenv("DATA_PATH","data/contests.json"),max_pages=int(os.getenv("MAX_PAGES","5")),max_details=int(os.getenv("MAX_DETAILS","120")))
    print(f"저장된 공모전 {count}건")
    for error in errors: print(f"수집 안내: {error}")

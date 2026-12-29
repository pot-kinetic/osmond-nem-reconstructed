"""Optional: download the source files again (385 files) into raw/, below the site's limit of 120 requests a minute."""

import json
import time
import urllib.request
from paths import RAW

BASE = "https://nemdata.gencost2050.au/data/fives"
SERIES = "wind solar rooftop hydro demand net_imports coal gas other battery charging".split()
if __name__ == "__main__":
    for s in SERIES:
        for r in ("nsw", "qld", "vic", "sa", "tas"):
            for y in range(2020, 2027):
                f = RAW / f"{s}-{r}-{y}.json"
                if f.exists():
                    continue
                req = urllib.request.Request(f"{BASE}/{r}/{s}/{y}.json", headers={"User-Agent": "nem-weekly-sim"})
                body = urllib.request.urlopen(req, timeout=60).read()
                json.loads(body)  # stop on an incomplete file
                f.write_bytes(body)
                time.sleep(0.6)
        print("done", s, flush=True)

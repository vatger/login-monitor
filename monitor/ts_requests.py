import requests
from cachetools import cached, TTLCache
import os
from dotenv import load_dotenv
from collections import defaultdict
from .upstream import get_json


headers = {
    'Accept': 'application/json'
}

load_dotenv()

fam_key = os.getenv('FAM_KEY')
fam_url = os.getenv('FAM_API_URL') or 'http://docker.vatsim-germany.org:8017/api/familiarisations'
fam_read_timeout = float(os.getenv('FAM_API_READ_TIMEOUT') or '15')


@cached(cache=TTLCache(maxsize=float('inf'), ttl=60 * 60))
def get_fams():
    data = get_json(fam_url, headers={"Authorization": f"Bearer {fam_key}"},
                    timeout=(5, fam_read_timeout))["data"]
    result = defaultdict(list)
    for item in data:
        result[item["vatsim_id"]].append(item["sector"])
    return result

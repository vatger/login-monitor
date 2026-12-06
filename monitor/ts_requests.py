import requests
from cachetools import cached, TTLCache
import os
import threading
import time
from dotenv import load_dotenv
from collections import defaultdict
from .upstream import get_json


headers = {
    'Accept': 'application/json'
}

load_dotenv()

fam_key = os.getenv('FAM_KEY')
fam_url = os.getenv('FAM_API_URL') or 'http://docker.vatsim-germany.org:8017/api/familiarisations'
fam_refresh_interval = max(60, int(os.getenv('FAM_API_REFRESH_INTERVAL') or '3600'))
_fam_lock = threading.Lock()
_fam_data = None
_fam_refreshed_at = None
_fam_last_error = None


def refresh_fams():
    global _fam_data, _fam_refreshed_at, _fam_last_error
    data = get_json(fam_url, headers={"Authorization": f"Bearer {fam_key}"},
                    timeout=(5, None))["data"]
    result = defaultdict(list)
    for item in data:
        result[item["vatsim_id"]].append(item["sector"])
    with _fam_lock:
        _fam_data = result
        _fam_refreshed_at = time.time()
        _fam_last_error = None
    return result


def get_fams():
    """Return the last successful snapshot immediately; refresh runs separately."""
    with _fam_lock:
        return _fam_data


def fams_status():
    with _fam_lock:
        return {'refreshed_at': _fam_refreshed_at, 'last_error': _fam_last_error}


def _refresh_loop(app):
    global _fam_last_error
    while True:
        try:
            refresh_fams()
            app.logger.info('Familiarisations cache refreshed')
        except Exception as exc:
            with _fam_lock:
                _fam_last_error = str(exc)
            app.logger.exception('Background familiarisations refresh failed; retaining last successful cache')
        time.sleep(fam_refresh_interval)


def start_fam_refresh(app):
    thread = threading.Thread(target=_refresh_loop, args=(app,), name='fam-refresh', daemon=True)
    thread.start()

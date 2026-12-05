import requests
from cachetools import cached, TTLCache
from dotenv import load_dotenv
import os

from .helpers import split_compare
from .upstream import get_json

load_dotenv()

api_key = os.getenv('CORE_API')
df_link = os.getenv('DF_LINK')
roster_key = os.getenv('ROSTER_KEY')

vatger_api_base = (os.getenv('VATGER_API_BASE') or 'http://vatsim-germany.org/api/').rstrip('/')
vatger_api_token = os.getenv('VATGER_API_TOKEN')

headers = {
    'Accept': 'application/json'
}

eud_header = {
    'X-API-KEY': api_key,
    'Accept': 'application/json',
    'User-Agent': 'VATGER'
}

def get_theory_roster() -> list[int]:
    url = "http://docker.vatsim-germany.org:8016/roster/"
    s1_header = {
        "Authorization": f"Token {roster_key}"
    }
    return get_json(url, headers=s1_header)["entries"]

@cached(cache=TTLCache(maxsize=float('inf'), ttl=60*60))
def get_station_data() -> list[dict]:
    return get_json("https://raw.githubusercontent.com/VATGER-Nav/datahub/production/api/stations.json", headers=headers)


@cached(cache=TTLCache(maxsize=float('inf'), ttl=60*60))
def get_endorsements(type: str) -> list[dict]:
    return get_json(f'https://core.vateud.net/api/facility/endorsements/{type}', headers=eud_header)['data']


@cached(cache=TTLCache(maxsize=float('inf'), ttl=60*10))
def get_logins() -> list[dict]:
    r = get_json(df_link, headers=headers)['data']
    connections = [x for x in r if (x['callsign'][:2] in ['ED', 'ET'] and x['callsign'][:4] != 'EDYY')]
    return connections


@cached(cache=TTLCache(maxsize=float('inf'), ttl=60*60))
def get_roster() -> list[dict]:
    return get_json(f'https://core.vateud.net/api/facility/roster', headers=eud_header)['data'][
        'controllers']


@cached(cache=TTLCache(maxsize=1024, ttl=60*60))
def get_rating(id: int) -> int:
    rating = get_json(f'https://api.vatsim.net/v2/members/{id}/')['rating']
    if not isinstance(rating, int) or isinstance(rating, bool):
        raise ValueError('Invalid VATSIM rating')
    return rating


@cached(cache=TTLCache(maxsize=16384, ttl=60*60*5))
def get_quiz_completion(course_module_id: str, cid: int) -> bool:
    header = {"Authorization": f"Token {vatger_api_token}"}
    r = get_json(
        f"{vatger_api_base}/moodle/activity/{course_module_id}/user/{cid}/completion",
        headers=header,
    )
    completed = r["isoverallcomplete"]
    if not isinstance(completed, bool):
        raise ValueError('Invalid Moodle completion status')
    return completed


def check_quiz_completion(course: dict, cid: int) -> bool:
    course_module_id = course['link'].split('id=')[-1]
    return get_quiz_completion(course_module_id, cid)


@cached(cache=TTLCache(maxsize=1, ttl=60*10))
def get_course_requirements() -> list[dict]:
    courses = get_json('https://raw.githubusercontent.com/VATGER-ATD/required-courses/main/courses.json')
    if not isinstance(courses, list):
        raise ValueError('Invalid course requirements')
    return courses


@cached(cache=TTLCache(maxsize=float('inf'), ttl=60*10))
def required_courses(callsign: str, cid: int) -> list[dict]:
    """

    :param callsign: Callsign of station
    :param cid: Controller ID
    :return: Dict of required courses that have not been passed
    """
    courses = get_course_requirements()
    res = [course for course in courses if split_compare(callsign, course['station'])]
    if res:
        courses = res[0]['courses']
        return [course for course in courses if not check_quiz_completion(course, cid)]
    else:
        return []

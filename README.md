# login-monitor

This app monitors the logins onto German stations to check whether the controllers have the required rating and endorsements and passed the required Moodle courses.
If a discrepancy is identified, it is communicated via Discord.
The app additionally provides canistaffit.vatger.de, which allows controllers to check whether they are allowed to staff a certain position.

## Contact

|         Name         | Responsible for |      Contact       |
| :------------------: | :-------------: | :----------------: |
| Felix S. - 1439797   |       *         | `atd[at]vatger.de` |

## Prerequisites
- **Python**

The Moodle completion check uses the VATGER homepage API proxy. Set
`VATGER_API_TOKEN` to a token with access to the Moodle endpoints. The proxy
base URL defaults to `http://vatsim-germany.org/api/` and can be overridden
with `VATGER_API_BASE` if needed. Check the deployed configuration as well:
an existing `VATGER_API_BASE` takes precedence over the default.

## Running the Website

1. Run `pip install -r requirements.txt`
2. Run `flask --app monitor run`


## API

`GET /api/check/1234567?token=TOKEN&station_name=EDDF_TWR` checks whether a
controller may staff a station. CISI retrieves the controller's current rating
from VATSIM:
```json
{
  "may_control": true,
  "reason": "You may control EDDF_TWR.",
  "required_courses": [],
  "solo": {
    "expiry": "2026-08-08T21:14:30.224Z",
    "max_days": 30
  }
}
```

`solo` is `null` unless the controller's access to the station is based on a solo endorsement.

### Familiarisations

`GET /api/familiarisations/1234567?token=...` returns one controller's familiarisations
using the same `API_TOKEN` as `/api/check`. The response contains one record
per held sector, for example:

```json
{
  "data": [
    {"user_id": 1234567, "sector": "EDGG"},
    {"user_id": 1234567, "sector": "EDMM"}
  ]
}
```

An empty `data` array means no familiarisations were returned. A failed upstream
request returns HTTP 503 with an `error`, rather than an empty list. The source
data is cached by CISI for up to one hour. This endpoint returns held
familiarisations; station requirements and other eligibility restrictions must
still be obtained separately.

The upstream training service defaults to
`http://docker.vatsim-germany.org:8017/api/familiarisations`. Set `FAM_API_URL`
if its address differs in production. CISI uses a 5-second connection timeout
and no read timeout for this service. A background worker refreshes
familiarisations every hour by default (`FAM_API_REFRESH_INTERVAL`)
and keeps the last successful snapshot if an update times out. API requests read
that snapshot immediately instead of waiting for the training service. Before
the first successful refresh, familiarisation endpoints return their existing
HTTP 503 error response. Each application process runs its own refresh worker.

### Roster membership

`GET /api/rosters/1234567?token=...` returns membership for one CID:

```json
{"user_id": 1234567, "on_roster": true, "on_s1_theory_roster": false}
```

Both rosters must be available; otherwise the endpoint returns HTTP 503. The
main roster is cached for up to one hour. Theory-roster membership describes
the S1 theory-only roster; it does not by itself determine eligibility.

### Moodle course status

`GET /api/course-status/1234567?token=...` checks the CID against each station
in the required-courses list via the VATGER homepage Moodle proxy:

```json
{
  "user_id": 1234567,
  "stations": [
    {"station": "EDLW_TWR", "course_requirements_met": true},
    {"station": "EDDG_TWR", "course_requirements_met": false}
  ]
}
```

Only stations explicitly listed in the requirements source are returned. Absence
from the list is not a full eligibility decision; ratings, roster membership,
endorsements and familiarisations are not checked here. If any required source
or completion check fails, the whole request returns HTTP 503 without partial
results. Course requirements are cached for up to ten minutes, and individual
completion checks for up to five hours. A first request may need multiple
upstream calls. All API endpoints use the same `API_TOKEN` query parameter.

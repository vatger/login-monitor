import hmac
import os
import requests
from urllib.parse import quote_plus

from flask import Flask, jsonify, render_template, request, session, redirect, url_for
from .core_requests import (get_endorsements, get_roster, get_logins, get_station_data,
                            required_courses, get_theory_roster, get_course_requirements,
                            check_quiz_completion, get_rating)
from .monitor_login import check_connection
from .ts_requests import get_fams, start_fam_refresh
from dotenv import load_dotenv


load_dotenv()
oauth_auth = os.getenv('OAUTH_AUTH')
oauth_user = os.getenv('OAUTH_USER')
oauth_token = os.getenv('OAUTH_TOKEN')
oauth_scopes = os.getenv('OAUTH_SCOPES')
api_token = os.getenv('API_TOKEN')

def login_url():
    id = os.environ['OAUTH_CLIENT_ID']
    redirect_url = quote_plus(f'{os.getenv("APP_URL")}/callback')
    url = f"{oauth_auth}?client_id={id}&response_type=code&redirect_uri={redirect_url}&scope={oauth_scopes}"
    return url


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.secret_key = os.environ['FLASK_SECRET_KEY']
    start_fam_refresh(app)
    @app.route('/', methods=('GET', 'POST'))
    @app.route('/<station>', methods=('GET', 'POST'))
    def main(station=None):
        user_id = session.get('user_id')
        if user_id is None:
            return redirect(login_url())
        cid = int(user_id)
        if request.method == 'POST' or station:
            callsign = station.upper() if station and request.method == "GET" else request.form['station'].upper()
            # Check whether ID exists
            rating = session.get('rating')
            # try:
            #     rating = get_rating(cid)
            # except:
            #     rating = False
            #     out = {
            #         'may_control': False,
            #         'website_msg': 'The controller ID seems to be incorrect.'
            #     }
            #     # may_control, msg = False, 'The controller ID seems to be incorrect.'
            if rating is None:
                session.clear()
                return redirect(login_url())
            try:
                tr = get_theory_roster()
                solos = get_endorsements('solo')
                t1 = get_endorsements('tier-1')
                t2 = get_endorsements('tier-2')
                roster = get_roster()
                datahub = get_station_data()
                fams = get_fams()
                if fams is None:
                    return render_template('main.html', name=session.get('user_name'), error=True), 503
                connection = {
                    'cid': cid,
                    'callsign': callsign,
                    'name': '',
                    'rating': rating,
                    'facility': 5,
                    'frequency': 'website'
                }
                out = check_connection(connection, datahub, solos, t1, t2, roster, tr, fams)
            except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
                app.logger.exception("Eligibility check failed due to unavailable or invalid upstream data")
                return render_template('main.html', name=session.get('user_name'), error=True), 503

            is_ctr_sector = callsign.split('_')[-1] == 'CTR'
            fam_msg = is_ctr_sector and out['may_control']

            return render_template('main.html', request=request, out=out, fam_msg=fam_msg, name=session.get('user_name'))
        else:
            return render_template('main.html', request=request, name=session.get('user_name'))

    @app.route('/api/check/<int:user_id>', methods=('GET',))
    def api_check(user_id):
        if not api_token or not hmac.compare_digest(request.args.get('token', ''), api_token):
            return jsonify({'error': 'invalid token'}), 401

        station_name = request.args.get('station_name')
        if not station_name:
            return jsonify({'error': 'station_name is required'}), 400

        try:
            tr = get_theory_roster()
            rating = get_rating(user_id)
            solos = get_endorsements('solo')
            t1 = get_endorsements('tier-1')
            t2 = get_endorsements('tier-2')
            roster = get_roster()
            datahub = get_station_data()
            fams = get_fams()
            if fams is None:
                return jsonify({'error': 'Eligibility service temporarily unavailable'}), 503
            connection = {
                'cid': user_id,
                'callsign': station_name.upper(),
                'name': '',
                'rating': rating,
                'facility': 5,
                'frequency': 'website'
            }
            out = check_connection(connection, datahub, solos, t1, t2, roster, tr, fams)
        except requests.Timeout:
            app.logger.exception("API eligibility check timed out")
            return jsonify({'error': 'Eligibility service temporarily unavailable'}), 503
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
            app.logger.exception("API eligibility check failed due to unavailable or invalid upstream data")
            return jsonify({'error': 'Eligibility service temporarily unavailable'}), 503

        return jsonify({
            'may_control': out['may_control'],
            'reason': out['website_msg'],
            'required_courses': out['required_courses'],
            'solo': out['solo']
        })

    @app.route('/api/familiarisations/<int:user_id>', methods=('GET',))
    def api_familiarisations(user_id):
        if not api_token or not hmac.compare_digest(request.args.get('token', ''), api_token):
            return jsonify({'error': 'invalid token'}), 401
        fams = get_fams()
        if fams is None:
            return jsonify({'error': 'Familiarisations service temporarily unavailable'}), 503
        try:
            records = [{'user_id': user_id, 'sector': sector}
                       for sector in fams.get(user_id, [])]
        except requests.Timeout:
            app.logger.exception("Familiarisations service timed out")
            return jsonify({'error': 'Familiarisations service temporarily unavailable'}), 503
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
            app.logger.exception("Familiarisations service unavailable or returned invalid data")
            return jsonify({'error': 'Familiarisations service temporarily unavailable'}), 503
        return jsonify({'data': records})

    @app.route('/api/rosters/<int:user_id>')
    def api_rosters(user_id):
        if not api_token or not hmac.compare_digest(request.args.get('token', ''), api_token):
            return jsonify({'error': 'invalid token'}), 401
        try:
            roster = get_roster()
            theory_roster = get_theory_roster()
            if not isinstance(roster, list) or not isinstance(theory_roster, list):
                raise ValueError('Invalid roster data')
            return jsonify({'user_id': user_id, 'on_roster': user_id in roster,
                            'on_s1_theory_roster': user_id in theory_roster})
        except requests.Timeout:
            app.logger.exception('Roster service timed out')
            return jsonify({'error': 'Roster service temporarily unavailable'}), 503
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
            app.logger.exception('Roster service unavailable or returned invalid data')
            return jsonify({'error': 'Roster service temporarily unavailable'}), 503

    @app.route('/api/course-status/<int:user_id>')
    def api_course_status(user_id):
        if not api_token or not hmac.compare_digest(request.args.get('token', ''), api_token):
            return jsonify({'error': 'invalid token'}), 401
        try:
            results = []
            for entry in get_course_requirements():
                missing = [course for course in entry['courses']
                           if not check_quiz_completion(course, user_id)]
                results.append({'station': entry['station'],
                                'course_requirements_met': not missing})
            return jsonify({'user_id': user_id, 'stations': results})
        except requests.Timeout:
            app.logger.exception('Course status service timed out')
            return jsonify({'error': 'Course status temporarily unavailable'}), 503
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
            app.logger.exception('Course status unavailable or returned invalid data')
            return jsonify({'error': 'Course status temporarily unavailable'}), 503

    @app.route('/callback')
    def callback():
        session.clear()
        code = request.args.get('code')
        auth_url = f"{oauth_token}"
        payload = {
            'grant_type': 'authorization_code',
            'client_id': os.environ['OAUTH_CLIENT_ID'],
            'client_secret': os.environ['OAUTH_CLIENT_SECRET'],
            'code': code,
            'redirect_uri': f'{os.getenv("APP_URL")}/callback'
        }
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json'
        }
        try:
            response = requests.request("POST", auth_url, headers=headers, data=payload, timeout=5)
            response.raise_for_status()
            token = response.json()["access_token"]
            response = requests.request("GET", oauth_user, headers={
                'Accept': 'application/json', 'Authorization': f'Bearer {token}'
            }, timeout=5)
            response.raise_for_status()
            user = response.json()['data']
            user_id = user['cid']
            user_name = user['personal']['name_first']
            rating = user['vatsim']['rating']['id']
        except (requests.RequestException, ValueError, KeyError, TypeError):
            app.logger.exception("Sign-in service unavailable or returned invalid data")
            return render_template('unavailable.html'), 503
        session['user_id'] = user_id
        session['user_name'] = user_name
        session['rating'] = rating
        return redirect(url_for('main'))

    @app.route('/logout')
    def logout():
        session.clear()
        return render_template('logout.html')

    return app

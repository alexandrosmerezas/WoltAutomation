"""Read-only requests to the observed endpoints; no account credentials."""
import time
import requests
from urllib.parse import quote

BASE = 'https://consumer-api.wolt.com'
HEADERS = {
    'accept': 'application/json, text/plain, */*', 'app-language': 'en',
    'app-currency-format': 'wqQxLDIzNC41Ng==', 'client-version': '1.16.162',
    'clientversionnumber': '1.16.162', 'platform': 'Web', 'origin': 'https://wolt.com',
    'cache-control': 'no-cache',
}
SORTS = ('recommended', 'distance', 'rating', 'delivery_fee', 'delivery_estimate')


class ApiError(RuntimeError):
    pass


class RateLimited(ApiError):
    pass


def listing_payload(lat, lon, sort, plus_only, open_only):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or sort not in SORTS:
        raise ValueError('Invalid coordinates or sort.')
    sections = [{'slug': 'sort_by', 'values': [{'selected': True, 'slug': sort}]}]
    for slug, selected in [('is_wolt_plus', plus_only), ('open_now', open_only)]:
        if selected:
            sections.append({'slug': slug, 'values': [{'selected': True, 'slug': 'true'}]})
    return {'lat': lat, 'lon': lon, 'sorting_and_filtering': {'sections': sections}}


class WoltAPI:
    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.session.headers.update(HEADERS)
        self.last_request = 0.0

    def request(self, method, path, **kwargs):
        # Sequential requests with a minimum gap. Never retry blocks or rate limits.
        time.sleep(max(0, 1.0-(time.monotonic()-self.last_request)))
        try:
            r = self.session.request(method, BASE+path, timeout=30, **kwargs)
            if r.status_code == 429:
                raise RateLimited('Wolt returned HTTP 429. Stop and respect Retry-After: '+str(r.headers.get('Retry-After', 'not provided')))
            if r.status_code in (401, 403):
                raise RateLimited(f'Wolt returned HTTP {r.status_code}; further requests stopped.')
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, dict):
                raise ValueError('Expected JSON object')
            return data
        except (requests.RequestException, ValueError) as exc:
            raise ApiError(str(exc)) from exc
        finally:
            self.last_request = time.monotonic()

    def restaurants(self, lat, lon, sort='rating', plus_only=True, open_only=True):
        return self.request('POST', '/v1/pages/category/restaurants', json=listing_payload(lat, lon, sort, plus_only, open_only))

    def menu(self, slug):
        return self.request('GET', '/consumer-api/consumer-assortment/v1/venues/slug/'+quote(slug, safe='')+'/assortment')

    def close(self):
        self.session.close()

"""Coordinate data retrieval, parsing and caching independently of the GUI."""
from models import parse_listing, parse_menu


class Service:
    def __init__(self, api, cache):
        self.api, self.cache = api, cache

    def listing(self, lat, lon, sort, plus_only, open_only, force=False):
        key = ['listing-v1', lat, lon, sort, plus_only, open_only]
        data = None if force else self.cache.get(key, 300)
        if data is not None and self.cache.get(key, min(300, data.get('expires_in_seconds') or 300)) is None:
            data = None
        if data is None:
            data = self.api.restaurants(lat, lon, sort, plus_only, open_only)
            parsed = parse_listing(data, lat, lon)
            self.cache.put(key, data)
            return parsed
        return parse_listing(data, lat, lon)

    def menu(self, restaurant, previews, force=False):
        key = ['menu-v1', restaurant.slug, 'en']
        data = None if force else self.cache.get(key, 900)
        if data is None:
            data = self.api.menu(restaurant.slug)
            parsed = parse_menu(data, restaurant, previews)
            self.cache.put(key, data)
            return parsed
        return parse_menu(data, restaurant, previews)

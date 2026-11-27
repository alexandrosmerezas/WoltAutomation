"""Internal records and parsers for the observed Wolt response formats."""
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
import re


def distance_km(lat, lon, venue_lat, venue_lon):
    a, b = radians(lat), radians(venue_lat)
    h = sin((b-a)/2)**2 + cos(a)*cos(b)*sin(radians(venue_lon-lon)/2)**2
    return 6371.0088 * 2 * asin(sqrt(min(1, max(0, h))))


def cents(value):
    return value if type(value) is int and value >= 0 else None


def estimate_bounds(value):
    nums = re.findall(r'\d+', str(value or ''))
    return (int(nums[0]), int(nums[-1])) if nums else (None, None)


@dataclass(frozen=True)
class Restaurant:
    id: str
    slug: str
    name: str
    url: str
    rating: float | None
    rating_count: int | None
    distance: float | None
    eta_min: int | None
    eta_max: int | None
    delivery_fee: int | None
    online: bool | None
    delivers: bool | None
    currency: str


@dataclass(frozen=True)
class Item:
    id: str
    restaurant_id: str
    name: str
    description: str
    price: int
    original_price: int | None
    categories: tuple[str, ...]
    url: str
    source: str
    plus_only: bool | None = None
    timed: bool = False
    options: bool = False
    disabled: bool = False


@dataclass
class Listing:
    restaurants: dict[str, Restaurant]
    items: dict[tuple[str, str], Item]
    reported_count: int | None
    plus_filter_applied: bool
    open_filter_applied: bool
    expires_in: int


def selected_filters(data):
    result = {}
    def walk(sections):
        for section in sections:
            if 'slug' in section:
                result[section['slug']] = [v.get('slug') for v in section.get('values', []) if v.get('selected')]
            walk(section.get('sections', []))
    walk(data.get('sorting_and_filtering', {}).get('sections', []))
    return result


def parse_listing(data, lat, lon):
    restaurants, items = {}, {}
    reported = None
    for section in data['sections']:
        if section.get('template') == 'category-item-header':
            match = re.search(r'\d[\d, ]*', section.get('title', ''))
            if match:
                reported = int(re.sub(r'\D', '', match.group()))
        wrapper = section.get('venue') or {}
        v = wrapper.get('venue') or {}
        if not v.get('id') or not v.get('slug'):
            continue
        rid = v['id']
        loc = v.get('location') or []
        dist = distance_km(lat, lon, loc[1], loc[0]) if len(loc)==2 and all(isinstance(x,(int,float)) for x in loc) else None
        low, high = estimate_bounds(v.get('estimate_range'))
        rating = v.get('rating') or {}
        restaurants[rid] = Restaurant(rid, v['slug'], v['name'], (wrapper.get('link') or {}).get('target', ''),
            rating.get('score'), rating.get('volume'), dist, low, high, cents(v.get('delivery_price_int')),
            v.get('online'), v.get('delivers'), v.get('currency', 'EUR'))
        for entry in section.get('items', []):
            raw = entry.get('menu_item') or {}
            price = cents(raw.get('price'))
            if not raw.get('id') or price is None:
                continue
            link = ((entry.get('link') or {}).get('menu_item_details') or {}).get('action_link') or {}
            item = Item(raw['id'], rid, raw.get('name') or '', raw.get('description') or '', price,
                        cents(raw.get('original_price')), (), link.get('target') or restaurants[rid].url, 'Preview')
            items[(rid, item.id)] = item
    if not restaurants and not any(s.get('template') == 'no-content-v2' for s in data['sections']):
        if reported != 0:
            raise ValueError('Unrecognized restaurant response (no venue records).')
    filters = selected_filters(data)
    return Listing(restaurants, items, reported, bool(filters.get('is_wolt_plus')), bool(filters.get('open_now')), data.get('expires_in_seconds') or 300)


@dataclass
class Menu:
    items: dict[tuple[str, str], Item]
    missing_references: int
    loading_strategy: str | None
    excluded_items: int


def parse_menu(data, restaurant, previews):
    categories = {}
    def walk(nodes, parents=()):
        for category in nodes:
            name = category.get('name') or ''
            path = (*parents, name) if name else parents
            for iid in category.get('item_ids', []):
                categories.setdefault(iid, set()).add(' / '.join(path))
            walk(category.get('subcategories') or [], path)
    walk(data['categories'])
    raw_ids = {x['id'] for x in data['items']}
    items = {}
    excluded = 0
    for raw in data['items']:
        price = cents(raw.get('price'))
        methods = raw.get('allowed_delivery_methods')
        if price is None or raw.get('is_cutlery') or (methods is not None and 'homedelivery' not in methods):
            excluded += 1
            continue
        key = (restaurant.id, raw['id'])
        preview = previews.get(key)
        items[key] = Item(raw['id'], restaurant.id, raw.get('name') or '', raw.get('description') or '', price,
            cents(raw.get('original_price')), tuple(sorted(categories.get(raw['id'], ()))),
            preview.url if preview else restaurant.url, 'Full menu', raw.get('is_wolt_plus_only'),
            bool(raw.get('available_times')), bool(raw.get('options')), raw.get('disabled_info') is not None)
    return Menu(items, len(categories.keys()-raw_ids), data.get('loading_strategy'), excluded)

"""Pure filtering functions; all money values are integer cents."""
from dataclasses import dataclass
from decimal import Decimal


def euro_cents(amount):
    return int(Decimal(str(amount))*100)


@dataclass(frozen=True)
class RestaurantFilter:
    max_distance: float | None = None
    max_eta: int | None = None
    min_rating: float | None = None
    min_reviews: int = 0
    include_unrated: bool = True
    max_fee: int | None = None
    open_only: bool = True

    def matches(self, r):
        if r.delivers is not True or (self.open_only and r.online is not True):
            return False
        if r.rating is None:
            if not self.include_unrated or self.min_reviews:
                return False
        elif self.min_rating is not None and r.rating < self.min_rating:
            return False
        if self.min_reviews and (r.rating_count is None or r.rating_count < self.min_reviews):
            return False
        return all(limit is None or (value is not None and value <= limit) for value, limit in (
            (r.distance, self.max_distance), (r.eta_max, self.max_eta), (r.delivery_fee, self.max_fee)))


@dataclass(frozen=True)
class ItemFilter:
    min_price: int = 0
    max_price: int | None = None
    search: str = ''
    exclude: str = ''
    discounted_only: bool = False
    include_plus_only: bool = True
    search_description: bool = True

    def matches(self, item):
        if item.disabled or (item.plus_only and not self.include_plus_only):
            return False
        if item.price < self.min_price or (self.max_price is not None and item.price > self.max_price):
            return False
        if self.discounted_only and not (item.original_price is not None and item.original_price > item.price):
            return False
        text = ' '.join((item.name, item.description, *item.categories) if self.search_description else (item.name,)).casefold()
        return all(word in text for word in self.search.casefold().split()) and not any(
            word.strip().casefold() in text for word in self.exclude.split(',') if word.strip())


def filter_restaurants(restaurants, criteria):
    return {rid: r for rid, r in restaurants.items() if criteria.matches(r)}


def filter_items(items, restaurants, criteria):
    return [item for item in items.values() if item.restaurant_id in restaurants and criteria.matches(item)]


def combined_items(listing, menus):
    """Use full menu instead of previews; retain previews for unscanned restaurants."""
    items = {key: item for key, item in listing.items.items() if key[0] not in menus}
    for menu in menus.values():
        items.update(menu.items)
    return items

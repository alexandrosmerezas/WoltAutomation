"""Offline tests by default; --live adds a listing and one menu request."""
import argparse
import unittest
from models import parse_listing, parse_menu
from wolt_api import WoltAPI

p=argparse.ArgumentParser()
p.add_argument('--live',action='store_true')
p.add_argument('--lat',type=float,default=34.78)
p.add_argument('--lon',type=float,default=32.43)
a=p.parse_args()
result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests'))
if not result.wasSuccessful(): raise SystemExit(1)
if a.live:
    api=WoltAPI()
    try:
        listing=parse_listing(api.restaurants(a.lat,a.lon,'rating',True,True),a.lat,a.lon)
        print(f'Restaurants: {len(listing.restaurants)}; reported: {listing.reported_count}; previews: {len(listing.items)}; Wolt+ confirmed: {listing.plus_filter_applied}; open confirmed: {listing.open_filter_applied}')
        if not listing.restaurants: raise SystemExit('No restaurants returned; check coordinates and filters.')
        r=next((r for r in listing.restaurants.values() if r.slug=='mcdonalds-paphos'),next(iter(listing.restaurants.values())))
        menu=parse_menu(api.menu(r.slug),r,listing.items)
        print(f'Menu: {r.name}; items: {len(menu.items)}; loading: {menu.loading_strategy}; missing references: {menu.missing_references}; excluded non-delivery or non-food entries: {menu.excluded_items}')
        if not menu.items: raise SystemExit('No menu items returned.')
    finally: api.close()

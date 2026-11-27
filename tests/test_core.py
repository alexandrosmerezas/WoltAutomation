import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from models import parse_listing, parse_menu, distance_km, estimate_bounds
from filters import RestaurantFilter, ItemFilter, filter_restaurants, filter_items, combined_items, euro_cents
from wolt_api import listing_payload, WoltAPI, RateLimited
from cache import Cache
from service import Service

V = {'id':'r1','slug':'demo','name':'Demo','location':[32.43,34.78], 'rating':{'score':9.2,'volume':20},'online':True,'delivers':True,'estimate_range':'15-25','delivery_price_int':0}
DATA = {'sections':[{'template':'category-item-header','title':'2 restaurants'}, {'venue':{'venue':V,'link':{'target':'https://wolt.com/demo'}},'items':[{'menu_item':{'id':'i1','name':'Burger','price':500}}]}], 'sorting_and_filtering':{'sections':[{'sections':[{'slug':'is_wolt_plus','values':[{'selected':True,'slug':'is_wolt_plus'}]}]}]}}
MENU = {'loading_strategy':'full','categories':[{'name':'Burgers','item_ids':['i1','i2','missing']}], 'items':[{'id':'i1','name':'Burger','price':550,'original_price':600},{'id':'i2','name':'Chicken','price':700,'disabled_info':{'reason':'sold out'}}]}

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.listing = parse_listing(DATA,34.78,32.43)
        self.r = self.listing.restaurants['r1']
        self.menu = parse_menu(MENU,self.r,self.listing.items)
    def test_listing(self):
        self.assertEqual(self.listing.reported_count,2)
        self.assertTrue(self.listing.plus_filter_applied)
        self.assertEqual(self.r.distance,0)
        self.assertEqual(self.r.eta_max,25)
        self.assertEqual(len(self.listing.items),1)
    def test_empty(self):
        self.assertFalse(parse_listing({'sections':[{'template':'no-content-v2'}]},0,0).restaurants)
    def test_menu(self):
        self.assertEqual(self.menu.missing_references,1)
        self.assertEqual(self.menu.items[('r1','i1')].categories,('Burgers',))
        self.assertTrue(self.menu.items[('r1','i2')].disabled)
    def test_filters(self):
        self.assertTrue(RestaurantFilter(max_eta=25,min_rating=9).matches(self.r))
        self.assertFalse(RestaurantFilter(max_eta=24).matches(self.r))
        self.assertFalse(RestaurantFilter(min_reviews=21).matches(self.r))
        self.assertFalse(RestaurantFilter(min_rating=9.3).matches(self.r))
        self.assertEqual(euro_cents(6.05),605)
        items=combined_items(self.listing,{'r1':self.menu})
        result=filter_items(items,self.listing.restaurants,ItemFilter(500,600,'burger',discounted_only=True))
        self.assertEqual([i.price for i in result],[550])
        self.assertFalse(filter_items(items,self.listing.restaurants,ItemFilter(exclude='burger')))
    def test_cache_service(self):
        with tempfile.TemporaryDirectory() as d:
            cache=Cache(d); api=Mock(); api.restaurants.return_value=DATA; api.menu.return_value=MENU
            svc=Service(api,cache)
            for _ in range(2):
                svc.listing(34.78,32.43,'rating',True,True)
                svc.menu(self.r,self.listing.items)
            self.assertEqual(api.restaurants.call_count,1); self.assertEqual(api.menu.call_count,1)
            svc.listing(34.78,32.43,'rating',True,True,True)
            self.assertEqual(api.restaurants.call_count,2)
            self.assertIsNone(cache.get(['missing'],60))
            cache.put(['expired'],DATA); self.assertIsNone(cache.get(['expired'],0))
    def test_payload(self):
        sections=listing_payload(34.78,32.43,'rating',True,False)['sorting_and_filtering']['sections']
        self.assertEqual([s['slug'] for s in sections],['sort_by','is_wolt_plus'])
        with self.assertRaises(ValueError): listing_payload(100,0,'rating',True,True)
    def test_rate_limit(self):
        session=Mock(); session.headers={}; session.request.return_value.status_code=429
        with self.assertRaises(RateLimited): WoltAPI(session).menu('demo')
        self.assertEqual(session.request.call_count,1)
    def test_distance(self):
        self.assertAlmostEqual(distance_km(0,0,0,1),111.2,places=1)
        self.assertEqual(estimate_bounds('15–25'),(15,25))

if __name__=='__main__': unittest.main()

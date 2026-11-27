"""Run with: python -m streamlit run app.py"""
import time
import pandas as pd
import streamlit as st
from cache import Cache
from filters import RestaurantFilter, ItemFilter, filter_restaurants, filter_items, combined_items, euro_cents
from service import Service
from wolt_api import WoltAPI, RateLimited

st.set_page_config(page_title='Wolt food finder', layout='wide')
st.title('Wolt food finder')
st.caption('Search advertised item prices. No ordering, login or checkout automation.')
state = st.session_state
if 'listing' not in state:
    state.update(listing=None, menus={}, query=None, loaded_at=0, menu_times={})

with st.sidebar:
    st.header('Restaurant discovery')
    with st.form('discovery'):
        lat = st.number_input('Latitude', -90.0, 90.0, 34.78, step=0.00001, format='%.5f')
        lon = st.number_input('Longitude', -180.0, 180.0, 32.43, step=0.00001, format='%.5f')
        sorts = {'Rating':'rating', 'Distance':'distance', 'Delivery time':'delivery_estimate', 'Delivery fee':'delivery_fee', 'Recommended':'recommended'}
        sort = sorts[st.selectbox('Wolt sorting', list(sorts))]
        plus = st.checkbox('Wolt+ restaurants only', value=True)
        open_only = st.checkbox('Open now only', value=True)
        force = st.checkbox('Refresh instead of using cache')
        load = st.form_submit_button('Find restaurants', type='primary')
    st.caption('Default coordinates are central Paphos. Use your own delivery coordinates.')

if load:
    api = WoltAPI()
    try:
        with st.spinner('Retrieving restaurants…'):
            listing = Service(api, Cache()).listing(lat, lon, sort, plus, open_only, force)
        state.update(listing=listing, menus={}, query=(lat, lon, sort, plus, open_only), loaded_at=time.time(), menu_times={})
    except Exception as exc:
        st.error(f'Restaurant retrieval failed: {exc}. Any previous results remain displayed.')
    finally:
        api.close()

listing = state.listing
if listing is None:
    st.info('Enter your location and click Find restaurants. Preview items appear immediately after the listing loads.')
    st.stop()

st.caption(f'Loaded query: {state.query[0]:.5f}, {state.query[1]:.5f} · {state.query[2]} · Wolt+ requested: {state.query[3]} · Open now requested: {state.query[4]}')
if time.time()-state.loaded_at > min(300, listing.expires_in):
    st.warning('The displayed restaurant snapshot is aging. Refresh to update availability, fees and delivery times.')
if state.query[3] and not listing.plus_filter_applied and listing.restaurants:
    st.warning('Wolt did not confirm the requested Wolt+ filter. Eligibility is not verified.')
if state.query[4] and not listing.open_filter_applied and listing.restaurants:
    st.warning('Wolt did not confirm open-now filtering; local online flags are used.')
if listing.reported_count is not None and listing.reported_count > len(listing.restaurants):
    st.caption(f'Wolt reports {listing.reported_count} restaurants; the response contains {len(listing.restaurants)}. Coverage is intentionally limited to this response.')

with st.sidebar:
    st.header('Local restaurant filters')
    distance = st.number_input('Max straight-line distance (km; 0 = any)', 0.0, 100.0, 0.0, step=0.5)
    eta = st.number_input('Max delivery time (upper estimate; 0 = any)', 0, 180, 40, step=5)
    rating = st.number_input('Minimum rating (0 = any)', 0.0, 10.0, 8.0, step=0.2)
    reviews = st.number_input('Minimum rating count', 0, 100000, 0)
    unrated = st.checkbox('Include unrated restaurants', value=False)
    fee_enabled = st.checkbox('Limit displayed delivery fee')
    fee = st.number_input('Max delivery fee (€)', 0.0, 100.0, 2.0, step=0.5, disabled=not fee_enabled)
    st.header('Item filters')
    low = st.number_input('Minimum item price (€)', 0.0, 10000.0, 4.0, step=0.5)
    high = st.number_input('Maximum item price (€)', 0.0, 10000.0, 10.0, step=0.5)
    search = st.text_input('Include keywords (all words)')
    exclude = st.text_input('Exclude words/phrases (comma separated)')
    descriptions = st.checkbox('Search descriptions and categories too', value=True)
    discount = st.checkbox('Discounted items only')
    include_plus = st.checkbox('Include Wolt+ exclusive items', value=True)
    full_only = st.checkbox('Show full-menu results only')

rf = RestaurantFilter(distance or None, eta or None, rating or None, reviews, unrated,
                      euro_cents(fee) if fee_enabled else None, state.query[4])
restaurants = filter_restaurants(listing.restaurants, rf)
if low > high:
    st.error('Minimum item price exceeds maximum. Adjust the item filters.')
    st.stop()
criteria = ItemFilter(euro_cents(low), euro_cents(high), search, exclude, discount, include_plus, descriptions)

st.subheader('Full-menu retrieval')
st.caption('Preview results are available without further requests. Full menus replace previews for successfully loaded restaurants. Item availability schedules and required add-on costs are not evaluated.')
if restaurants:
    remaining = [r for r in restaurants.values() if r.id not in state.menus or time.time()-state.menu_times.get(r.id, 0)>900]
    choices = {r.id:r for r in restaurants.values()}
    state.selected_venues = [rid for rid in state.get('selected_venues', []) if rid in choices]
    selection = st.multiselect('Restaurants to load (empty = first matching restaurants)', list(choices), format_func=lambda rid: choices[rid].name, key='selected_venues')
    limit = st.number_input('Maximum menus this batch', min_value=1, max_value=200, value=15)
    refresh = st.checkbox('Reload selected menus (ignore cache)')
    authorized = st.checkbox('I have permission to retrieve menus in this way', key='permission')
    if st.button('Load full menus', disabled=not authorized):
        chosen = [choices[rid] for rid in selection] if selection else (list(choices.values()) if refresh else remaining)
        targets = [r for r in chosen if refresh or r in remaining][:limit]
        if not targets:
            st.info('All selected menus are already loaded. Select Reload to refresh them.')
        else:
            api = WoltAPI()
            service = Service(api, Cache())
            progress = st.progress(0)
            errors = []
            try:
                for index, r in enumerate(targets, 1):
                    try:
                        state.menus[r.id] = service.menu(r, listing.items, refresh)
                        state.menu_times[r.id] = time.time()
                    except RateLimited as exc:
                        errors.append(str(exc))
                        break
                    except Exception as exc:
                        errors.append(f'{r.name}: {exc}')
                    progress.progress(index/len(targets), text=f'{index}/{len(targets)} · {r.name}')
                if errors:
                    st.warning('\n\n'.join(errors))
            finally:
                api.close()
else:
    st.info('No restaurants match the selected constraints.')

active_menus = {rid:m for rid,m in state.menus.items() if rid in restaurants}
items = combined_items(listing, active_menus)
if full_only:
    items = {k:v for k,v in items.items() if v.source=='Full menu'}
results = filter_items(items, restaurants, criteria)
cols = st.columns(3)
cols[0].metric('Matching restaurants', len(restaurants))
cols[1].metric('Full menus loaded', len(active_menus))
cols[2].metric('Matching items', len(results))
issues = [restaurants[rid].name for rid,m in active_menus.items() if m.missing_references or m.loading_strategy != 'full']
if issues:
    st.warning('Possibly incomplete menus: '+', '.join(issues))
if any(time.time()-state.menu_times.get(rid,0)>900 for rid in active_menus):
    st.warning('Some loaded menus are older than 15 minutes. Reload for a fresh snapshot.')

rows = []
for item in results:
    r = restaurants[item.restaurant_id]
    rows.append({'Item':item.name, 'Price (€)':item.price/100, 'Original (€)':None if item.original_price is None else item.original_price/100,
        'Restaurant':r.name, 'Rating':r.rating, 'Ratings':r.rating_count, 'Distance (km)':None if r.distance is None else round(r.distance,2),
        'ETA max (min)':r.eta_max, 'Delivery (€)':None if r.delivery_fee is None else r.delivery_fee/100,
        'Description':item.description, 'Categories':', '.join(item.categories), 'Source':item.source,
        'Options':item.options if item.source=='Full menu' else None, 'Time restricted':item.timed if item.source=='Full menu' else None,
        'Wolt link':item.url})
if rows:
    df = pd.DataFrame(rows)
    sort_column = st.selectbox('Sort results by', ['Price (€)', 'Rating', 'ETA max (min)', 'Distance (km)', 'Delivery (€)', 'Restaurant', 'Item', 'Ratings'])
    descending = st.checkbox('Descending', value=sort_column in ('Rating','Ratings'))
    df = df.sort_values(sort_column, ascending=not descending, na_position='last', kind='stable')
    st.dataframe(df, hide_index=True, use_container_width=True, height=600,
        column_config={'Wolt link':st.column_config.LinkColumn('Open Wolt', display_text='Open'),
                       'Price (€)':st.column_config.NumberColumn(format='€%.2f'), 'Original (€)':st.column_config.NumberColumn(format='€%.2f'),
                       'Delivery (€)':st.column_config.NumberColumn(format='€%.2f')})
    st.download_button('Export filtered items (CSV)', df.to_csv(index=False).encode('utf-8-sig'), 'wolt_items.csv', 'text/csv')
else:
    st.info('No matching items. Widen your filters or load full menus.')
st.caption('Prices exclude extra options, fees, basket discounts and minimum-order effects. Full-menu links open the restaurant unless a direct item link was present in its preview. Check availability and final prices on Wolt.')

# WoltAutomation v1

Local read-only food finder for Python 3.10+ on Windows. Unzip, then double-click `start.bat` (creates a virtual environment and installs dependencies). Or use PowerShell from the extracted folder:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501 if Chrome does not open automatically.

1. Enter delivery coordinates (default: central Paphos, not your actual address) and click Find restaurants. One request returns up to about 200 venues and preview items. Filter those instantly.
2. Adjust local restaurant and item constraints. The delivery-time filter uses the upper estimate; distance is straight-line, not road distance. Keywords are case-insensitive AND matches; exclusions are comma-separated substring matches.
3. If authorized under Wolt's terms, select restaurants or leave the selection empty and load the first matching restaurants (15 per batch by default). Change the batch limit as needed. Full-menu results replace previews for successfully loaded venues. Requests are sequential; no automated retry of rate limits or blocks. Wolt's Cyprus terms restrict automated access and collection; obtain permission before bulk retrieval: https://explore.wolt.com/en/cyp/terms
4. Sort by clicking a table heading or using the sort controls. Click Open to visit Wolt. Download CSV if desired.

## Batch tests

```powershell
python batch_test.py
python batch_test.py --live --lat 34.78 --lon 32.43
```

If using start.bat's environment, replace `python` with `.\.venv\Scripts\python.exe`. Offline tests require requests. Live test is optional and makes just one listing request and one menu request. It reports actual counts rather than requiring stale expected counts.

## Design and limitations

- `wolt_api.py`: two observed read-only API endpoints and request payloads; no credentials. Undocumented API may change or return different data.
- `models.py`: typed records, JSON parsing, categories and distance. Money is integer cents until display. Deduplication by restaurant ID and item ID.
- `filters.py`: local pure filters; `service.py`: acquisition/caching; `cache.py`: on-disk JSON cache; `app.py`: UI.
- Listings cached at most 5 minutes (or the server's shorter expiry), menus for 15 minutes. Cache keyed by discovery coordinates and filters or menu slug. On-screen data are snapshots; refresh explicitly. Delete `.cache` to clear disk cache; it contains responses including location-specific information. No personal account credentials or captures bundled.
- Wolt+ restaurant filter is applied through the request and confirmed through returned selected filters, not the ambiguous `show_wolt_plus` field. Displayed fee is not a guaranteed checkout fee, and anonymous pricing can differ from logged-in pricing.
- Single discovery request: not exhaustive. Full menu may have missing category references; warnings shown. Preview items have unknown time restrictions and options. Disabled full-menu items and non-delivery entries excluded; time schedules not interpreted. Price is advertised base price, not required extras or basket total. Full-menu links fall back to restaurant URL unless an item-specific URL was available in the preview. EUR display assumes Cyprus.
- No order placement, accounts, or automatic refresh. The UI and live requests require local testing. 

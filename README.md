# UK Public EV Charging Coverage

**Decision:** identify districts warranting a closer investigation of public charging coverage without assuming registered cars measure actual charging demand.

1. Run `python run.py` (offline, Python 3.10+ standard library) and open `index.html`. Search by authority and download the table. `historical_panel.csv` provides the prior period and joined historical observations.
2. For a source rebuild, install `requirements.txt` and run `python run.py --refresh`. To replay independently downloaded provider assets, provide `--devices FILE --vehicles FILE`. See source URLs and archive hashes in `provenance.json`.
3. Department for Transport Open Government Licence tables EVCI9001 tabs 1a, 1b and 2a and VEH0142: public device reports on 1 Oct 2024 and 2025 against licensed Cars / Total fuels / Total keepership at the preceding quarter-end. Device counts are physical devices, not connectors or simultaneously usable EVSE.
4. Only exact lower-tier code matches enter the dashboard. No county double-counting, no name matching, no missing-as-zero conversion. Unmatched active codes are included in `results.json`. Rates reported against both registered fleet and provider population denominators. Panel changes use overlapping codes, not changing sample composition.
5. Example screen: below the 2025 median on both rate denominators; neither is a service requirement. Registered-keeper address can misstate traffic; private provision, power utilisation, uptime and changes in reporting quality can alter interpretation. Do not treat the results as a charging-network design, spending recommendation or live availability.

Test workflow: `python -m unittest -v`. Optional interaction verification: install Playwright and its Chromium engine, then run `python browser_test.py`.

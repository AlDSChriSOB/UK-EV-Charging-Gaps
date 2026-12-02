"""Join historical official public EV devices and licensed plug-in car counts."""
import argparse,csv,io,re,statistics,zipfile
from pathlib import Path
from common import raw,read_csv,csvout,receipt,panel,dump,finite
BASE=Path(__file__).resolve().parent
DFT='https://www.gov.uk/government/statistical-data-sets/electric-vehicle-charging-infrastructure-statistics-data-tables-evci'
VEH='https://www.gov.uk/government/statistical-data-sets/vehicle-licensing-statistics-data-tables'
U1='https://assets.publishing.service.gov.uk/media/6b044585129747e2b52cc245/evci9001_2026-10_EV_charging_devices_UK.ods'
U2='https://assets.publishing.service.gov.uk/media/6aad561b086ce7c57b818707/veh0142.ods'
LA=re.compile(r'(?:E0[6789]|W06|S12|N09)\d{6}$')
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}';O='{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
COUNTRY={'E':'England','W':'Wales','S':'Scotland','N':'Northern Ireland'}

def ods(data,sheet,limit=65):
    from lxml import etree
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        current=None
        for ev,e in etree.iterparse(z.open('content.xml'),events=['start','end'],tag=[T+'table',T+'table-row'],resolve_entities=False,no_network=True):
            if e.tag==T+'table' and ev=='start':current=e.get(T+'name')
            if e.tag==T+'table-row' and ev=='end':
                if current==sheet:
                    fields=[]
                    for c in e:
                        if len(fields)>=limit:break
                        v=c.get(O+'value') or ''.join(c.itertext())
                        fields.extend([v]*min(limit-len(fields),int(c.get(T+'number-columns-repeated','1'))))
                    yield fields
                e.clear()
                while e.getprevious() is not None:del e.getparent()[0]
            if e.tag==T+'table' and ev=='end' and current==sheet:return

def num(v):
    return None if v in {'[x]','[z]','[c]','','[u]'} else finite(v)

def district_table(d,sheet):
    rr=ods(d,sheet,35)
    next(rr);next(rr)
    head=next(rr)
    cols=[next(i for i,v in enumerate(head) if v.startswith(target)) for target in ('Oct-24','Oct-25')]
    outs={}
    for r in rr:
        c=r[0] if r else ''
        if not LA.fullmatch(c):continue
        if c in outs:raise ValueError('Duplicate district code in charging table')
        outs[c]=[r[1],*[num(r[i]) for i in cols]]
    return outs

def vehicles(d):
    rr=ods(d,'VEH0142',18)
    for _ in range(4):next(rr)
    head=next(rr)
    cols=[head.index(y+' Q3') for y in ('2024','2025')]
    out={}
    for r in rr:
        if len(r)<11 or r[:4]!=['Number','Cars','Total','Total'] or not LA.fullmatch(r[5]):continue
        c=r[5]
        if c in out:raise ValueError('Duplicate district code in vehicle licensing table')
        out[c]=[r[6],*[num(r[i]) for i in cols]]
    return out

def extract(d,v):
    all_=district_table(d,'1a'); fast=district_table(d,'1b'); pop=district_table(d,'2a'); fleet=vehicles(v)
    if not all_.keys()==fast.keys()==pop.keys():raise ValueError('Unexpected charging geography')
    rows=[]
    for c in sorted(all_.keys()|fleet.keys()):
        x=all_.get(c,[None]*3); y=fast.get(c,[None]*3); p=pop.get(c,[None]*3); f=fleet.get(c,[None]*3)
        for j,year in enumerate((2024,2025),1):
            rows.append(dict(code=c,area=x[0] or f[0],licensing_name=f[0],country=COUNTRY[c[0]],year=year,devices=x[j],fast_devices=y[j],per_100k_population=p[j],plugin_cars=f[j]))
    return rows

def analyse(src):
    results=[];seen=set();unmatched={2024:[],2025:[]}
    for r in src:
        y=int(r['year']);c=r['code']
        if y not in unmatched or not LA.fullmatch(c) or (y,c) in seen or COUNTRY[c[0]]!=r['country']:raise ValueError('Invalid or duplicate geography and vintage')
        seen.add((y,c));vals=[num(r[k]) for k in ['devices','fast_devices','per_100k_population','plugin_cars']]
        devices,fast,pop,fleet=vals
        if any(x is not None and x<0 for x in vals) or any(x is not None and x%1 for x in (devices,fast,fleet)) or (devices is not None and fast is not None and fast>devices):raise ValueError('Invalid count or fast subset')
        if devices is None or fast is None or pop is None or not fleet:
            if devices is not None or fleet is not None:unmatched[y].append(c)
            continue
        results.append(dict(area=r['area'],code=c,country=r['country'],year=y,devices=int(devices),fast_devices=int(fast),plugin_cars=int(fleet),
                            devices_per_1000_cars=round(1000*devices/fleet,2),fast_devices_per_1000_cars=round(1000*fast/fleet,2),devices_per_100000_residents=round(pop,2)))
    if len([r for r in results if r['year']==2025])<350:raise ValueError('Insufficient current geography overlap')
    return results,unmatched

def aggregate(rows):
    return 1000*sum(r['devices'] for r in rows)/sum(r['plugin_cars'] for r in rows)

def build():
    results,miss=analyse(list(read_csv((BASE/'source.csv').read_bytes())))
    old={r['code']:r for r in results if r['year']==2024}; latest=[dict(r) for r in results if r['year']==2025]
    med=statistics.median(r['devices_per_1000_cars'] for r in latest)
    for r in latest:
        prev=old.get(r['code'])
        r['device_rate_delta']=round(r['devices_per_1000_cars']-prev['devices_per_1000_cars'],2) if prev else None
        r['screen']='Below median in both measures' if r['devices_per_1000_cars']<med else ''
    popmed=statistics.median(r['devices_per_100000_residents'] for r in latest)
    for r in latest:
        if r['devices_per_100000_residents']>=popmed:r['screen']=''
    common=[r for r in latest if r['code'] in old]
    stats=dict(matched_2025=len(latest),matched_2024=len(old),common_panel=len(common),unmatched_active_codes=miss,
               median_devices_per_1000_cars=med,median_devices_per_100000_residents=popmed,screened_under_both=sum(bool(r['screen']) for r in latest),
               country_weighted_2025={name:round(aggregate([r for r in latest if r['country']==name]),2) for name in COUNTRY.values()},
               common_panel_rate_2024=round(aggregate([old[r['code']] for r in common]),2),common_panel_rate_2025=round(aggregate(common),2))
    latest.sort(key=lambda r:(not bool(r['screen']),r['devices_per_1000_cars'],r['area']))
    csvout(BASE/'data.csv',latest);csvout(BASE/'historical_panel.csv',results);dump(BASE,stats)
    panel(BASE,'UK public EV charging coverage','District-level screening: publicly available physical charging devices on 1 October 2025 compared with plug-in cars licensed at the end of September.',
       [('Matched local authorities',len(latest)),('Median devices / 1,000 plug-in cars',med),('Below both district medians',stats['screened_under_both'])],latest,
       [('area','Local authority'),('country','Country'),('devices','Public devices'),('fast_devices','50 kW+ devices'),('plugin_cars','Licensed plug-in cars'),('devices_per_1000_cars','Devices / 1,000 cars'),('devices_per_100000_residents','Devices / 100,000 residents'),('device_rate_delta','Difference vs Oct 2024'),('screen','Screen')],
       ['Joined by exact ONS lower-tier district, unitary, borough, council area or NI district code; no geographic roll-ups or unmatched-row imputations.',
        f"The matched geography panel has {len(common)} like-for-like reporting codes in both periods; weighted devices per 1,000 cars were {stats['common_panel_rate_2024']} in 2024 and {stats['common_panel_rate_2025']} in 2025.",
        'Below-median on both the plug-in fleet and resident metrics is a screening rule, not a service standard. Fleet counts use registered keeper addresses, not where the car is driven. Private/home supply, utilisation and cross-boundary trips are unobserved.',
        'A physical charging device is not an EVSE capable of simultaneously charging a vehicle. This dashboard does not mix the two definitions.'], [('DfT charging tables',DFT),('DfT vehicle licensing',VEH)])
    print(stats)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--refresh',action='store_true');p.add_argument('--devices');p.add_argument('--vehicles');a=p.parse_args()
    if a.refresh:
        d,v=raw(a.devices,U1),raw(a.vehicles,U2)
        csvout(BASE/'source.csv',extract(d,v));receipt(BASE,[(U1,d),(U2,v)],'EVCI9001 tabs 1a/1b/2a; VEH0142 Cars, Total fuel, Total keepership. October versus the immediately preceding September Q3 finals. Exact lower-tier code join.')
    build()

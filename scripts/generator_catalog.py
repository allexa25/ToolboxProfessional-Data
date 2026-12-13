"""Catalog experimental. Se execută după actualizarea seriilor Eurostat."""
from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import date
import json
from analiza_eurostat import estimated, latest_period, base_year

root = Path(__file__).resolve().parents[1]
folder = root / 'data'
target = folder / 'tarife_experimental.json'

def read(path):
    return json.loads(path.read_text(encoding='utf-8'), parse_float=D)

def check(ok, message):
    if not ok:
        raise ValueError(message)

def key(r):
    return (r['category'], r.get('calculator',''), r['name'], r['unit'])

def triple(r):
    return r['category'], r['name'], r['unit']

def money(value):
    return value.quantize(D('0.01'), rounding=ROUND_HALF_UP)

def compare(obj):
    copy = dict(obj)
    for k in ('catalog_version','updated_at'):
        copy.pop(k,None)
    copy['rates'] = sorted([{k:v for k,v in r.items() if k!='updated_at'}
                            for r in obj['rates']], key=key)
    return copy

cfg = read(folder/'norme_productivitate.json')
works = cfg['works']
expected = [tuple(k) for k in read(folder/'lucrari_v20.json')]
check(0 < len(expected) <= 2000 and len(set(expected)) == len(expected), 'Manifest V20 invalid')
check(sorted(key(r) for r in works) == sorted(expected), 'Norme lipsă, duplicate sau străine de V20')
check(cfg['status']=='experimental', 'Statut invalid')
public = read(root/'tarife.json')
previous = read(target) if target.exists() else public
for catalog in (public, previous):
    check(catalog['schema_version']==1 and catalog['country']=='RO' and
          catalog['currency']=='RON' and catalog['vat_included'] is False and
          type(catalog['catalog_version']) is int and catalog['catalog_version']>0, 'Catalog invalid')
    check(catalog.get('methodology',{}).get('reference_quarter','') <= latest_period, 'Regresie statistică')
    check({triple(r) for r in catalog['rates']} <= {triple(r) for r in works}, 'Lucrare existentă omisă')
indirect, markup = D(cfg['indirect_percent']), D(cfg['markup_percent'])
check(0 <= indirect <= 100 and 0 <= markup <= 100, 'Procente invalide')
hourly = estimated*(1+indirect/100)*(1+markup/100)
today = date.today().isoformat()
sources = ['https://ec.europa.eu/eurostat/databrowser/view/'+code+'/default/table'
           for code in ('lc_lci_lev','lc_lci_r2_q')]
rates = []
pour = ('Construcții','Beton','Turnare beton','m³')
vibration = ('Construcții','Beton','Vibrare beton','m³')
hours = {key(w):D(w['hours']) for w in works}
combined = D(cfg['beton_total_ore'])
check(hours[pour]+hours[vibration]==combined, 'Ore de beton inconsecvente')
for w in works:
    k = key(w)
    check(w['included'].strip() and w['excluded'].strip() and
          w['status']=='experimental' and w['method']=='own_assumption', str(k))
    check(hours[k].is_finite() and hours[k]>0, str(k))
    price = money(hours[k]*hourly)
    if k==vibration:
        # Distribuie diferența de rotunjire astfel încât suma să rămână exactă.
        price = money(combined*hourly)-money(hours[pour]*hourly)
    check(0 < price <= 1000000000, str(k))
    rates.append(dict(category=k[0],calculator=k[1],name=k[2],unit=k[3],
                      price=str(price),sources=sources,updated_at=today))

catalog = dict(schema_version=1, catalog_version=max(public['catalog_version'],previous['catalog_version'])+1,
               country='RO',currency='RON',vat_included=False,updated_at=today,status='experimental',
               methodology=dict(author='Toolbox Professional',reference_year=base_year,
               reference_quarter=latest_period,hourly_cost=str(round(estimated,4)),
               indirect_percent=str(indirect),markup_percent=str(markup),
               productivity_status='unvalidated',norms_version=cfg['version'],
               description='Cost orar estimat din date Eurostat. Orele pe unitate sunt ipoteze proprii, nevalidate.'),
               rates=rates)
if compare(previous)==compare(catalog) and previous['catalog_version']>=public['catalog_version']:
    print('Catalog neschimbat. Versiune păstrată',previous['catalog_version'])
else:
    tmp = target.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    tmp.replace(target)
    print('Versiune experimentală',catalog['catalog_version'],'| lucrări',len(rates))

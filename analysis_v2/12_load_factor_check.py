"""Check of the ASSUMED load factor (0.7) behind the interchange-volume proxy against a real published layer:
TfC "[Cairo] Public Transport Passenger Flow" (geonode:passenger_flow_mpp; average public-transport passengers per hour per direction in the
morning peak, survey period 2020-12-08 to 2021-03-22, CC BY-NC). For each flow link we sum seats per hour (07-10 h) of the GTFS route patterns
passing within 25 m of its midpoint (both directions, so seats per direction = half) and report passengers / seats.
It is a level check only: the layer is itself derived by TfC from survey and network inputs, it is two years younger than the route survey,
and the both-directions split is crude. Usage: .venv/bin/python analysis_v2/12_load_factor_check.py  -> analysis_v2/out/load_factor_check.json"""
import pandas as pd, numpy as np, geopandas as gpd, json, sys
from shapely.geometry import LineString
from shapely.strtree import STRtree
G='data/raw/gtfs/'
CAP={"P_O_14":14,"P_B_8":8,"COOP":29,"CTA":60,"CTA_M":25,"MM":60}
rt=pd.read_csv(G+'routes.txt'); tr=pd.read_csv(G+'trips.txt'); fr=pd.read_csv(G+'frequencies.txt'); sh=pd.read_csv(G+'shapes.txt').sort_values(['shape_id','shape_pt_sequence'])
fr['h0']=fr.start_time.str[:2].astype(int); fr['h1']=fr.end_time.str[:2].astype(int)
fr=fr.merge(tr[['trip_id','route_id','direction_id','shape_id']]).merge(rt[['route_id','agency_id','route_type']])
fr=fr[fr.route_type!=1]
rows=[]
for (sid,ag),ft in fr.groupby(['shape_id','agency_id']):
    vph=np.zeros(24)
    for r in ft.itertuples():
        for h in range(r.h0,min(r.h1,24)): vph[h]+=3600/r.headway_secs
    rows.append((sid,ag,vph[7:10].mean(),vph.sum()))
P=pd.DataFrame(rows,columns=['shape_id','agency','vph_am','veh_day']); P['cap']=P.agency.map(CAP)
geo={k:LineString(v[['shape_pt_lon','shape_pt_lat']].values) for k,v in sh.groupby('shape_id') if len(v)>1}
P=P[P.shape_id.isin(geo)]
gs=gpd.GeoSeries([geo[s] for s in P.shape_id],crs=4326).to_crs(32636)
tree=STRtree(gs.values)
F=gpd.read_file('data/raw/tfc/passenger_flow_mpp.json').to_crs(32636); F=F[F.passengers_mpp.notna()&(F.length>50)]
seats=np.zeros(len(F)); veh=np.zeros(len(F)); nr=np.zeros(len(F))
capv=P.cap.values*P.vph_am.values; vv=P.vph_am.values
for k,(geom) in enumerate(F.geometry.values):
    mid=geom.interpolate(0.5,normalized=True); idx=tree.query(mid.buffer(25),predicate='intersects')
    seats[k]=capv[idx].sum(); veh[k]=vv[idx].sum(); nr[k]=len(idx)
F['seats_h']=seats; F['veh_h']=veh; F['n']=nr
X=F[(F.n>=1)&(F.seats_h>0)].copy()
# our supply is summed over both directions passing the point; TfC value is per direction -> per-direction seats = seats/2 when both directions share the road
X['lf_both']=X.passengers_mpp/(X.seats_h/2)
print('links',len(F),'with routes',len(X))
print('TfC pax/h/dir quantiles',F.passengers_mpp.quantile([.1,.5,.9]).round(0).to_dict())
print('implied occupancy share of seats (per-direction = half of supply) quantiles',X.lf_both.quantile([.1,.25,.5,.75,.9]).round(2).to_dict())
w=X.seats_h; print('ratio of sums: sum pax / sum seats per dir', round(X.passengers_mpp.sum()/(X.seats_h.sum()/2),3))
from scipy.stats import spearmanr
print('spearman pax vs seats', spearmanr(X.passengers_mpp,X.seats_h)[0], 'n',len(X))
big=X[X.seats_h>X.seats_h.quantile(.5)]; print('busy half median', big.lf_both.median(), 'ratio of sums', big.passengers_mpp.sum()/(big.seats_h.sum()/2))
json.dump(dict(n_links=int(len(F)),n_matched=int(len(X)),lf_quantiles=X.lf_both.quantile([.1,.25,.5,.75,.9]).round(3).to_dict(),ratio_of_sums=float(X.passengers_mpp.sum()/(X.seats_h.sum()/2)),spearman=float(spearmanr(X.passengers_mpp,X.seats_h)[0])),open("analysis_v2/out/load_factor_check.json","w"),indent=1,default=str)

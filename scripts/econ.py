"""Fleet sizing (Erlang-B loss model), unit economics, break-even. Unit costs from data/assumptions_sibling.json
(sourced/FLAGGED there; attribution in docs/REFERENCES.md); behavioural parameters below are FLAGGED and swept."""
import json, math, numpy as np
from common import *
A = {k: v for k, v in json.load(open(ROOT/"data/assumptions_sibling.json")).items() if k != "_meta"}
def a(k, which="value"): return A[k][which]
BASE = dict(
    capex=a("vehicle_capex_egp"), life_m=a("vehicle_life_months"), swap=a("battery_swap_cost_per_swap_egp"), ops=a("ops_cost_per_vehicle_month_egp"),
    ins=a("insurance_per_vehicle_month_egp"), overhead=a("central_overhead_per_vehicle_month_egp"), theft=a("theft_loss_rate_annual"),
    unlock=a("fare_unlock_egp"), per_min=a("fare_per_min_egp"), realised=a("realised_fare_factor"), fee=0.03,
    hub_capex=a("station_hub_capex_egp"), speed_kmh=15.0, extra_min=8.0, peak_share=0.12, block=0.10, unavail=0.15,
    swaps_per_day=1/3.0, van_km_cost=12.0, van_cap=12, capture=0.05, fare_mult=1.0, umax=8.0, reb_per_ride=2.0, elasticity=1.2, zone_opex_month=1500.0)
def erlang_b(c, load):
    b = 1.0
    for k in range(1, c + 1): b = load * b / (k + load * b)
    return b
def fleet_size(rides_day, ride_min, p):
    load = rides_day * p["peak_share"] / 60.0 * (ride_min + p["extra_min"])
    c = 1
    while erlang_b(c, load) > p["block"] and c < 500: c += 1
    return max(2, math.ceil(c / (1 - p["unavail"])), math.ceil(rides_day / p["umax"]))
def ride_econ(ride_km, p):
    ride_min = ride_km / p["speed_kmh"] * 60 + 1.0
    fare = (p["unlock"] + p["per_min"] * ride_min) * p["realised"] * p["fare_mult"]
    c = fare * (1 - p["fee"]) - p["swap"] * (ride_km / 30.0) - 0.1 - p["reb_per_ride"]       # contribution per ride (EGP): swap per 30 km battery, electricity
    return ride_min, fare, c
def vehicle_fixed_month(p):
    return p["capex"] / p["life_m"] + p["capex"] * p["theft"] / 12 + p["ops"] + p["ins"] + p["overhead"]
def zone_econ(rides_day, ride_km, p):
    ride_min, fare, c = ride_econ(ride_km, p)
    n = fleet_size(rides_day, ride_min, p)
    F = vehicle_fixed_month(p)
    profit = rides_day * 30 * c - n * F - p["zone_opex_month"] - p["hub_capex"] / 36
    return dict(vehicles=n, rides_per_veh_day=rides_day / n, fare=fare, contrib=c, profit_month=profit, revenue_month=rides_day * 30 * fare,
                breakeven_rides_veh_day=F / (30 * c), capex=n * p["capex"] + p["hub_capex"])
def breakeven_fare(rides_day, ride_km, p):
    lo, hi = 1.0, 400.0
    for _ in range(40):
        mid = (lo + hi) / 2; q = dict(p, fare_mult=mid / ride_econ(ride_km, dict(p, fare_mult=1.0))[1])
        if zone_econ(rides_day, ride_km, q)["profit_month"] > 0: hi = mid
        else: lo = mid
    return hi

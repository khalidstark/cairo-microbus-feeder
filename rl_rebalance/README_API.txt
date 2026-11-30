rl_rebalance generic API  (numpy; torch only in rl.py)
======================================================
Files: sim.py (simulator), baselines.py (policies), rl.py (HAGAS-style MARL), cairo_instance.py (Cairo loading, NOT generic).
Import with  sys.path.insert(0, "<repo>/rl_rebalance");  import sim, baselines, rl

1. Build an instance (any city / any bike-share system)
   inst = sim.Instance(
       names   = list of N station names,
       lonlat  = (N,2) array (lon, lat; only used for output),
       cap     = (N,) int, dock / zone capacity (soft: vehicles above cap pay overflow cost; vans never move into a full zone),
       fleet0  = (N,) int initial inventory at 00:00 of every simulated day,
       rates   = (24,N,N) or (D,24,N,N) hourly OD trip RATES (trips per hour, mean). Axis order [day][hour][origin][dest].
                 With params.noise=True the sim draws Poisson counts x log-normal day/origin factors from the seed.
                 For REAL data: pass the realised hourly counts of day d as rates[d] and set params.noise=False
                 (the sim then draws Poisson around the counts, i.e. a resampled day; use noise=False and see "fixed demand" below).
       dist_km = (N,N) van road distance, trip_km = (N,N) rider trip length (battery drain), fare = (N,) EGP per trip,
       trip_lag= (N,N) int >=1, trip duration in 15-min steps (default 1),
       rates_fc= (24,N,N) forecast given to policies (default mean over days of rates),
       params  = sim.SimParams(...)  # steps_per_hour, n_vans, van_cap, van_speed_kmh, van_cost_km, deadhead, goodwill,
                                     # battery (False for plain bike share: K=1 level, no swaps), swap_cost, noise, ...
   )
   Units: money in the same currency for fare/van_cost_km/goodwill/swap_cost; set battery=False and swap_cost=0 for bike share.

2. Simulate
   metrics, env = sim.run_episode(inst, policy, seeds=[..], scenario=None|dict, record=False)
   metrics: dict of arrays (len(seeds)): service_rate, lost_trips, reloc_km, van_hours, moved, swaps, cost_egp, profit_egp,
            co2_kg, served, demand.
   Demand of a day depends on the seed ONLY (common random numbers): same seeds => same demand for every policy.
   Scenario dict (optional): {"surge": {"hubs": [idx], "hours": (h0,h1), "mult": 1.8}, "outage": idx}
   Gym-like loop:  env = sim.RebalEnv(inst, B=8); obs = env.reset(seeds, scenario)
                   obs, agent_reward(B,N), done, info = env.step(moves)   # moves (B,N,N) flows i->j in vehicles, hourly
   obs keys: hour, inv (B,N,K), avail (B,N), total, pending (in transit to region), cap, open (N,), last_dem, last_lost,
             fc_out (B,H,N) / fc_arr (B,H,N) forecast departures / arrivals for the next H hours, corr (B,) demand correction.

3. Policies (all: policy.reset(inst, env); policy.act(obs)->(B,N,N))
   baselines.NonePolicy(); baselines.ThresholdPolicy(a,La,b,hi); baselines.MinCostFlowPolicy(La,min_res);
   baselines.ORMPCPolicy(H,alpha,kappa,gamma,K,term)
   rl.RLPolicy.load(path) / rl.train(inst, ...)  (HAGAS-style; see rl.py docstring)
   Tuning helper: rebalance_common.tune(policy_cls, grid, inst, train_seeds, scenario) in scripts/rebalance_common.py.

4. Cairo-specific: cairo_instance.build() (needs .venv) / cairo_instance.load() / cairo_instance.scenarios(inst).
   Real trip tables: env.reset(seeds, scenario, demand=counts) with counts (B,24,N,N) integer realised hourly OD counts

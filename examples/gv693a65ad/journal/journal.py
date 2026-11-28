#!/usr/bin/env python3
"""Read-only HA recorder -> durable, idempotent dishwasher observation journal."""
import argparse
import datetime as dt
import json
import math
import sqlite3
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
HA = ROOT.parent / "home-assistant_v2.db"
DB = ROOT / "journal.sqlite3"
PREFIX = "kukhnia_posudomoechnaia_mashina_"
FIELDS = {
    "status": "sensor."+PREFIX+"device_status",
    "phase": "sensor."+PREFIX+"current_program_phase",
    "program": "select."+PREFIX+"selected_program",
    "mode": "select."+PREFIX+"mode",
    "last_program": "sensor."+PREFIX+"last_run_program",
    "count": "sensor."+PREFIX+"total_number_of_cycles",
    "water": "sensor."+PREFIX+"total_water_consumption",
    "energy": "sensor."+PREFIX+"total_energy_consumption",
    "current_water": "sensor."+PREFIX+"water_consumption_in_running_program",
    "current_energy": "sensor."+PREFIX+"energy_consumption_in_running_program",
    "done": "binary_sensor."+PREFIX+"program_done",
}
PROGRAMS = ["auto","eco","one_hour","intensive","glass","hygiene","night","clean"]
ACTIVE_PHASES = {"preheat","preheat_finished","prewash","wash","rinsing","drying","ventilating"}
MISSING = {"unknown","unavailable",None,""}
SETTLE = 120
LIMIT = 5000

def number(v):
    try:
        n = float(v)
        return n if math.isfinite(n) and n >= 0 else None
    except (ValueError,TypeError):
        return None

def count(v):
    n = number(v)
    return int(n) if n is not None and n.is_integer() else None

def delta(before,after):
    a,b = number(before),number(after)
    return round(b-a,6) if a is not None and b is not None and b >= a else None

def active(s):
    if s.get("status") in MISSING | {"failure","service","production","idle","not_available"}:
        return False
    if s.get("phase") in {"delay_start_waiting","finished"}:
        return False
    return s.get("status") in {"running","pause"} or s.get("phase") in ACTIVE_PHASES

def terminal(s):
    if s.get("status") == "failure":
        return "fault"
    if s.get("status") == "idle":
        return "idle"
    if s.get("phase") == "finished" and s.get("status") not in MISSING | {"running","pause"}:
        return "finished"
    return None

def open_db(path):
    c=sqlite3.connect(path,timeout=5)
    c.execute("PRAGMA busy_timeout=5000")
    c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS exceptions (id INTEGER PRIMARY KEY, data TEXT NOT NULL)")
    c.commit()
    return c

def put_model(c,m):
    c.execute("INSERT INTO meta VALUES('model',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(m),))

def get_model(c):
    row=c.execute("SELECT value FROM meta WHERE key='model'").fetchone()
    return json.loads(row[0]) if row else None

def save_run(c,r):
    if "id" not in r:
        cur=c.execute("INSERT INTO runs(data) VALUES('{}')")
        r["id"]=cur.lastrowid
    c.execute("UPDATE runs SET data=? WHERE id=?",(json.dumps(r),r["id"]))

def get_run(c,i):
    row=c.execute("SELECT data FROM runs WHERE id=?",(i,)).fetchone()
    return json.loads(row[0]) if row else None

def latest_run(c):
    row=c.execute("SELECT data FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None

def anomaly(c,ts,reason,**kw):
    c.execute("INSERT INTO exceptions(data) VALUES(?)",(json.dumps({"time":ts,"reason":reason,**kw}),))

def new_model(snapshot,cursor,now):
    if snapshot.get("status")!="idle" or snapshot.get("phase") in ACTIVE_PHASES or count(snapshot.get("count"))!=0:
        raise RuntimeError("initial_baseline_not_idle_zero")
    if any(number(snapshot.get(k))!=0 for k in ("water","energy")):
        raise RuntimeError("initial_meter_baseline_not_zero")
    return {"version":1,"snapshot":snapshot,"cursor":cursor,"last_poll":now,"last_change":now,
            "active_id":None,"accounted_count":0,"gap":False}

def start_run(c,m,old,s,ts):
    baseline_ok=old.get("status")=="idle" and not m.get("gap") and count(old.get("count")) is not None
    r={"start":ts,"end":None,"state":"running","program":s.get("program"),
       "mode":s.get("mode"),"baseline":{k:old.get(k) if baseline_ok else None for k in ("count","water","energy")},
       "start_observed":baseline_ok and s.get("status")!="pause","gap":bool(m.get("gap")),
       "finish_seen":False,"terminal":None,"terminal_snapshot":None,
       "peak_water":None,"peak_energy":None,"counter_delta":None,"water_l":None,"energy_kwh":None}
    save_run(c,r)
    m["active_id"]=r["id"]
    m["gap"]=False
    return r

def observe(r,s,old,ts):
    if s.get("status") in MISSING or s.get("status")=="not_available":
        r["gap"]=True
        return
    if s.get("phase")=="finished" or (s.get("done")=="on" and old.get("done")=="off"):
        r["finish_seen"]=True
    for field,dest in (("current_water","peak_water"),("current_energy","peak_energy")):
        v=number(s.get(field))
        if v is not None:
            r[dest]=max(r[dest] or 0,v)
    term=terminal(s)
    if term:
        if r["end"] is None:
            r["end"]=ts
        r["terminal"]=term if r["terminal"]!="fault" else "fault"
        r["terminal_snapshot"]={k:s.get(k) for k in ("count","water","energy","last_program")}
        r["state"]="settling"
    else:
        r["state"]="running" if s.get("status")!="pause" else "paused"

def compute_result(r,s):
    base=r["baseline"]
    r["counter_delta"]=delta(base["count"],s.get("count"))
    r["raw_water_delta"]=delta(base["water"],s.get("water"))
    r["raw_energy_delta"]=delta(base["energy"],s.get("energy"))
    # Do not claim exact cycle consumption with a missing interval, reset,
    # zero/stale readings, or a counter jump representing multiple cycles.
    attributable=not r["gap"] and r["start_observed"] and r["counter_delta"] in (0,1)
    for raw,dest in (("raw_water_delta","water_l"),("raw_energy_delta","energy_kwh")):
        v=r[raw]
        r[dest]=v if attributable and v is not None and v>0 else None
    r["last_program_raw"]=s.get("last_program")
    if r["terminal"]=="fault":
        r["state"]="fault"
    elif r["finish_seen"]:
        r["state"]="finished"
    elif r["counter_delta"]==1:
        r["state"]="counter_recorded"
    else:
        r["state"]="unconfirmed"
    if r["counter_delta"] not in (0,1):
        r["gap"]=True
        r["water_l"]=r["energy_kwh"]=None

def finish_run(c,m,r):
    s=r["terminal_snapshot"] or {}
    compute_result(r,s)
    observed=count(s.get("count"))
    if observed is not None:
        previous=m["accounted_count"]
        if observed<previous:
            anomaly(c,r["end"],"counter_reset",previous=previous,current=observed)
        elif observed>previous+1:
            anomaly(c,r["end"],"multiple_counter_increment",previous=previous,current=observed)
        m["accounted_count"]=observed
    save_run(c,r)
    m["active_id"]=None

def reconcile_idle(c,m,s,ts):
    n=count(s.get("count"))
    if n is None:
        return
    previous=m["accounted_count"]
    r=latest_run(c)
    if n==previous:
        # Meter totals can be published after the terminal state/counter. Fill
        # only missing values for the same, most recent observed cycle.
        if r and r.get("end") is not None and r.get("counter_delta")==1 and not r.get("gap") and 0<=ts-r["end"]<=600:
            prior=dict(r)
            compute_result(r,{k:s.get(k) for k in ("count","water","energy","last_program")})
            for k in ("water_l","energy_kwh"):
                if prior.get(k) is not None:
                    r[k]=prior[k]
            if r!=prior:
                r["late_meter"]=True
                save_run(c,r)
        return
    # A single delayed increment can be attached only to the last observed run
    # with an unchanged baseline, within a bounded quiet interval.
    if n==previous+1 and r and r.get("end") is not None and r.get("counter_delta")==0 and count(r["baseline"].get("count"))==previous and 0<=ts-r["end"]<=600:
        compute_result(r,{k:s.get(k) for k in ("count","water","energy","last_program")})
        r["late_counter"]=True
        save_run(c,r)
    else:
        anomaly(c,ts,"counter_reset" if n<previous else "unobserved_counter_change",previous=previous,current=n)
    m["accounted_count"]=n

def snapshot_step(c,m,s,ts):
    old=m["snapshot"]
    r=get_run(c,m["active_id"]) if m["active_id"] else None
    if r and r["end"] is not None and active(s):
        # A terminal observation followed by another active interval. Never
        # attribute the second interval's readings to the first.
        finish_run(c,m,r)
        r=None
    if not r and active(s):
        r=start_run(c,m,old,s,ts)
    if r:
        observe(r,s,old,ts)
        save_run(c,r)
    elif s.get("status")=="idle":
        reconcile_idle(c,m,s,ts)
    m["snapshot"]=s
    m["last_change"]=ts

def apply_events(c,m,events,now):
    # Coalesce related recorder updates into snapshots; retain cursor atomically
    # with the journal transaction. Two seconds covers one appliance update.
    group=[]
    for row in events:
        if group and row[1]-group[-1][1]>2:
            apply_group(c,m,group)
            group=[]
        group.append(row)
    if group:
        apply_group(c,m,group)
    r=get_run(c,m["active_id"]) if m["active_id"] else None
    if r and r["end"] is not None and now-r["end"]>=SETTLE:
        finish_run(c,m,r)

def apply_group(c,m,group):
    s=dict(m["snapshot"])
    for sid,ts,key,val in group:
        s[key]=val
    snapshot_step(c,m,s,group[-1][1])

def read_source(c):
    ids={row[0]:key for key,entity in FIELDS.items() for row in c.execute("SELECT metadata_id FROM states_meta WHERE entity_id=?",(entity,))}
    if set(ids.values())!=set(FIELDS):
        raise RuntimeError("required_recorder_entities_missing")
    return ids

def source_open(path):
    c=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=4)
    c.execute("PRAGMA query_only=ON")
    c.execute("BEGIN")
    return c

def initialize(c,source,now):
    if get_model(c) is not None:
        raise RuntimeError("already_initialized")
    with source_open(source) as src:
        ids=read_source(src)
        cursor=src.execute("SELECT coalesce(max(state_id),0) FROM states").fetchone()[0]
        s={}
        for mid,k in ids.items():
            row=src.execute("SELECT state FROM states WHERE metadata_id=? AND state_id<=? ORDER BY state_id DESC LIMIT 1",(mid,cursor)).fetchone()
            s[k]=row[0] if row else None
    m=new_model(s,cursor,now)
    put_model(c,m)

def collect(c,source,now):
    m=get_model(c)
    if not m:
        raise RuntimeError("not_initialized")
    if m["version"]!=1:
        raise RuntimeError("unsupported_journal_schema")
    with source_open(source) as src:
        ids=read_source(src)
        top=src.execute("SELECT coalesce(max(state_id),0) FROM states").fetchone()[0]
        if top<m["cursor"] or now-m["last_poll"]>9*86400:
            raise RuntimeError("recorder_gap_manual_reconciliation_required")
        args=list(ids)
        rows=src.execute("SELECT state_id,last_updated_ts,metadata_id,state FROM states WHERE state_id>? AND state_id<=? AND metadata_id IN ("+",".join("?" for _ in args)+") ORDER BY state_id LIMIT ?",(m["cursor"],top,*args,LIMIT+1)).fetchall()
        if len(rows)>LIMIT:
            raise RuntimeError("recorder_backlog_manual_reconciliation_required")
    events=[(sid,ts,ids[mid],value) for sid,ts,mid,value in rows if ts is not None]
    apply_events(c,m,events,now)
    m["cursor"]=top
    m["last_poll"]=now
    put_model(c,m)

def stamp(t):
    return dt.datetime.fromtimestamp(t,ZoneInfo("Europe/Moscow")).strftime("%d.%m.%Y %H:%M") if t is not None else None

def display(r):
    if not r:return None
    return {**{k:r.get(k) for k in ("id","state","program","mode","water_l","energy_kwh","counter_delta","gap","start_observed","finish_seen")},
            "start":stamp(r["start"]),"end":stamp(r.get("end")),
            "duration_min":round((r["end"]-r["start"])/60,1) if r.get("end") is not None and r["start_observed"] else None}

def statistics(c, now):
    local=dt.datetime.fromtimestamp(now,ZoneInfo("Europe/Moscow"))
    day=local.replace(hour=0,minute=0,second=0,microsecond=0)
    bounds={"week":(day-dt.timedelta(days=day.weekday())).timestamp(),
            "month":day.replace(day=1).timestamp(),
            "year":day.replace(month=1,day=1).timestamp()}
    # A cycle's period is based on observed end. Report separately the
    # coverage of measured values; do not zero-fill missing measurements.
    q="""WITH valid AS (
      SELECT json_extract(data,'$.program') AS program,
             json_extract(data,'$.end') AS ended,
             json_extract(data,'$.state') AS status,
             json_extract(data,'$.water_l') AS water,
             json_extract(data,'$.energy_kwh') AS energy,
             CASE WHEN json_extract(data,'$.start_observed')=1
                  AND json_extract(data,'$.gap')=0
                  THEN (json_extract(data,'$.end')-json_extract(data,'$.start'))/60.0 END AS minutes
      FROM runs WHERE json_extract(data,'$.state') IN ('finished','counter_recorded')
      AND id != ?
    ) """
    agg="""count(*) AS cycles, count(water) AS water_n, sum(water) AS water_l,
        count(energy) AS energy_n, sum(energy) AS energy_kwh,
        count(minutes) AS duration_n, avg(minutes) AS avg_minutes,
        count(CASE WHEN water IS NOT NULL AND energy IS NOT NULL THEN 1 END) AS paired_n,
        sum(CASE WHEN water IS NOT NULL AND energy IS NOT NULL THEN water END) AS paired_water,
        sum(CASE WHEN water IS NOT NULL AND energy IS NOT NULL THEN energy END) AS paired_energy"""
    excluded=get_model(c)["active_id"] or -1
    def rows(sql,args):
        cur=c.execute(sql,args)
        keys=[d[0] for d in cur.description]
        return [{k:round(v,3) if isinstance(v,float) else v for k,v in zip(keys,row)} for row in cur.fetchall()]
    periods={k:rows(q+"SELECT "+agg+" FROM valid WHERE ended>=? AND ended<=?",(excluded,t,now))[0] for k,t in bounds.items()}
    periods["all"]=rows(q+"SELECT "+agg+" FROM valid WHERE ended<=?",(excluded,now))[0]
    by_program=rows(q+"SELECT program, "+agg+" FROM valid WHERE ended<=? GROUP BY program ORDER BY program",(excluded,now))
    return {"periods":periods,"programs":by_program}

def report(c):
    m=get_model(c)
    excluded=m["active_id"] or -1
    observed,confirmed=c.execute("SELECT count(*),coalesce(sum(CASE WHEN json_extract(data,'$.state') IN ('finished','counter_recorded') THEN 1 ELSE 0 END),0) FROM runs WHERE id!=?",(excluded,)).fetchone()
    finished=[json.loads(r[0]) for r in c.execute("SELECT data FROM runs WHERE id!=? ORDER BY id DESC LIMIT 15",(excluded,))]
    exceptions=[json.loads(x[0]) for x in c.execute("SELECT data FROM exceptions ORDER BY id DESC LIMIT 5")]
    return {"ok":True,"observed":observed,"confirmed":confirmed,
            "counter":m["accounted_count"],"statistics":statistics(c,time.time()),"recent":[display(r) for r in finished[:15]],
            "active":display(get_run(c,m["active_id"])) if m["active_id"] else None,
            "exceptions":[{**x,"time":stamp(x["time"])} for x in exceptions],
            "exception_count":c.execute("SELECT count(*) FROM exceptions").fetchone()[0]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("init","collect","report"))
    parser.add_argument("--source",type=Path,default=HA)
    parser.add_argument("--db",type=Path,default=DB)
    a=parser.parse_args()
    c=open_db(a.db)
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            if a.action=="init":initialize(c,a.source,time.time())
            elif a.action=="collect":collect(c,a.source,time.time())
            out=report(c)
        print(json.dumps(out,ensure_ascii=False))
    except (RuntimeError,sqlite3.Error,ValueError) as exc:
        # Emit a bounded diagnostic without exposing file or account contents.
        if a.action=="init":
            raise
        print(json.dumps({"ok":False,"error":str(exc)[:160],"observed":None,"recent":[],"active":None}))
    finally:
        c.close()

if __name__=="__main__":
    main()

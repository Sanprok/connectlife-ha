#!/usr/bin/env python3
"""Isolated synthetic recorder tests; never contacts ConnectLife."""
import tempfile, sqlite3, time
from pathlib import Path
import journal as j

def run():
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        src=root/"recorder.sqlite3"
        db=root/"journal.sqlite3"
        t=time.time()-1000
        with sqlite3.connect(src) as c:
            c.executescript("CREATE TABLE states_meta(metadata_id INTEGER PRIMARY KEY, entity_id TEXT); CREATE TABLE states(state_id INTEGER PRIMARY KEY, last_updated_ts REAL, metadata_id INTEGER,state TEXT);")
            for i,(k,e) in enumerate(j.FIELDS.items(),1):
                c.execute("INSERT INTO states_meta VALUES(?,?)",(i,e))
        ids={k:i for i,k in enumerate(j.FIELDS,1)}
        def event(at,**kw):
            with sqlite3.connect(src) as c:
                for k,v in kw.items():
                    c.execute("INSERT INTO states(last_updated_ts,metadata_id,state) VALUES(?,?,?)",(at,ids[k],str(v)))
        def call(at,init=False):
            c=j.open_db(db)
            try:
                with c:
                    c.execute("BEGIN IMMEDIATE")
                    if init:j.initialize(c,src,at)
                    else:j.collect(c,src,at)
                    return j.report(c)
            finally:c.close()
        event(t,status="idle",phase="program_not_selected",program="eco",mode="normal",last_program="unknown",count=0,water=0,energy=0,current_water=0,current_energy=0,done="off")
        assert call(t+1,True)["observed"]==0
        # A delay is not a running wash.
        event(t+10,status="running",phase="delay_start_waiting")
        assert call(t+20)["active"] is None
        event(t+25,status="idle",phase="program_selected")
        call(t+30)
        event(t+40,status="running",phase="prewash")
        r=call(t+50);assert r["active"]["id"]==1 and r["observed"]==0
        # Restart (fresh connection each call), pause, then continue, no duplicate.
        event(t+65,status="pause",phase="wash",current_water=5,current_energy=.2)
        assert call(t+70)["active"]["state"]=="paused"
        event(t+80,status="running",phase="drying",current_water=9,current_energy=.6)
        assert call(t+85)["active"]["id"]==1
        event(t+100,phase="finished",done="on")
        assert call(t+105)["active"]["id"]==1
        event(t+110,phase="ventilating")
        assert call(t+115)["active"]["id"]==1
        event(t+125,status="idle",phase="finished",count=1,water=9,energy=.6,last_program=1)
        assert call(t+130)["active"]["state"]=="settling"
        r=call(t+260)
        assert r["observed"]==r["confirmed"]==1 and r["active"] is None
        assert r["recent"][0]["water_l"]==9 and r["recent"][0]["energy_kwh"]==.6
        assert call(t+270)==r
        # Late meter and counter updates; no duplicate.
        event(t+280,status="running",phase="wash",program="one_hour",done="off",current_water=0,current_energy=0)
        assert call(t+290)["active"]["id"]==2
        event(t+300,status="idle",phase="program_not_selected")
        r=call(t+430)
        assert r["observed"]==2 and r["recent"][0]["state"]=="unconfirmed" and r["recent"][0]["water_l"] is None
        event(t+440,count=2,water=21)
        r=call(t+445)
        assert r["observed"]==2 and r["recent"][0]["state"]=="counter_recorded" and r["recent"][0]["water_l"]==12
        event(t+450,energy=1.6)
        r=call(t+455);assert r["recent"][0]["energy_kwh"]==1 and r["observed"]==2
        # Missing interval prevents exact attribution.
        event(t+460,status="running",phase="wash")
        call(t+465)
        event(t+470,status="unavailable",phase="unavailable")
        call(t+475)
        event(t+480,status="idle",phase="finished",done="on",count=3,water=30,energy=2.2)
        r=call(t+610)
        assert r["observed"]==3 and r["recent"][0]["gap"] and r["recent"][0]["water_l"] is None
        # Counter-only changes and resets do not invent extra cycles.
        event(t+620,count=5,water=50,energy=4)
        r=call(t+625)
        assert r["observed"]==3 and r["exception_count"]==1
        event(t+630,count=0,water=0,energy=0)
        r=call(t+635)
        assert r["observed"]==3 and r["exception_count"]==2
        assert call(t+640)==r
        print("DELAY_NOT_RUN=PASS")
        print("NORMAL_PAUSE_VENTILATION=PASS")
        print("RESTART_AND_DUPLICATE_PREVENTION=PASS")
        print("LATE_COUNTER_AND_METER=PASS")
        print("MISSING_INTERVAL=PASS")
        print("COUNTER_JUMP_AND_RESET=PASS")
        print("ISOLATED_TESTS=PASS")
if __name__=="__main__":run()

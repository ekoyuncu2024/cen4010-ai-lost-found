from __future__ import annotations
import sqlite3
from .db import insert_report

DEMO_REPORTS=[
 ("L-014",{"report_type":"LOST","category":"water bottle","description":"gray Hydro Flask with stickers, probably left in the library","color":"gray","brand":None,"event_date":"2026-10-20","location":"Wimberly Library second floor","identifying_details":"several travel stickers"}),
 ("L-020",{"report_type":"LOST","category":"backpack","description":"black backpack","color":"black","brand":None,"event_date":None,"location":None,"identifying_details":None}),
 ("F-092",{"report_type":"FOUND","category":"water bottle","description":"silver metal water bottle with several decals found near second-floor study tables","color":"silver","brand":None,"event_date":"2026-10-20","location":"Wimberly Library second floor study tables","identifying_details":"multiple travel decals"}),
 ("F-093",{"report_type":"FOUND","category":"water bottle","description":"gray insulated bottle with plain lid","color":"gray","brand":"Hydro Flask","event_date":"2026-10-21","location":"Campus Recreation lobby","identifying_details":"no stickers"}),
 ("F-201",{"report_type":"FOUND","category":"backpack","description":"black backpack with laptop sleeve","color":"black","brand":None,"event_date":"2026-10-22","location":"Student Union","identifying_details":"small tear on side pocket"}),
 ("F-310",{"report_type":"FOUND","category":"umbrella","description":"black compact umbrella","color":"black","brand":None,"event_date":"2026-10-20","location":"Library entrance","identifying_details":None}),
]

def seed_demo(conn: sqlite3.Connection) -> None:
    count=conn.execute("SELECT COUNT(*) n FROM reports").fetchone()["n"]
    if count: return
    for rid,p in DEMO_REPORTS:
        insert_report(conn,p,"seed",rid)
    conn.commit()

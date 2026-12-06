from time import perf_counter

def headers(user="staff1"): return {"X-Demo-User":user}

def test_fr01_fr02_intake_and_preservation(client):
    r=client.post('/api/reports',headers=headers(),json={"report_type":"LOST","category":"wallet","description":"brown wallet","brand":"Fossil"})
    assert r.status_code==201 and r.json()["status"]=="OPEN"
    rid=r.json()["report_id"]
    h=client.get(f'/api/reports/{rid}/history',headers=headers())
    assert h.status_code==200 and len(h.json())==1 and 'brown wallet' in h.json()[0]['snapshot_json']

def test_s1_semantic_candidate_and_traceability(client):
    r=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":"L-014"})
    assert r.status_code==200
    cands=r.json()['candidates']; assert cands
    top=cands[0]; assert top['found_report_id']=='F-092'
    assessments={e['field_name']:e['assessment'] for e in top['evidence']}
    assert assessments['description']=='SUPPORT'
    assert all(e['candidate_id']==top['candidate_id'] for e in top['evidence'])

def test_s2_conflicting_brand_is_visible(client):
    lost=client.post('/api/reports',headers=headers(),json={"report_type":"LOST","category":"phone","description":"black phone with cracked corner","color":"black","brand":"Apple"}).json()
    client.post('/api/reports',headers=headers(),json={"report_type":"FOUND","category":"phone","description":"black smartphone cracked corner","color":"black","brand":"Samsung"})
    c=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":lost['report_id']}).json()['candidates'][0]
    brand=[e for e in c['evidence'] if e['field_name']=='brand'][0]
    assert brand['assessment']=='CONFLICT' and brand['lost_value']=='Apple' and brand['found_value']=='Samsung'

def test_s3_sparse_report_never_fabricates(client):
    r=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":"L-020"})
    assert r.status_code==200 and r.json()['candidates']
    c=r.json()['candidates'][0]
    date=[e for e in c['evidence'] if e['field_name']=='event_date'][0]
    assert date['assessment']=='UNKNOWN' and date['lost_value'] is None

def test_fr08_review_and_fr10_release_gate(client):
    run=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":"L-014"}).json()
    cid=run['candidates'][0]['candidate_id']
    denied=client.post(f'/api/candidates/{cid}/release',headers=headers())
    assert denied.status_code==403
    a=client.post(f'/api/candidates/{cid}/review',headers=headers(),json={"new_status":"ACCEPTED_FOR_VERIFICATION","note":"details consistent"})
    assert a.status_code==200 and a.json()['review_status']=='ACCEPTED_FOR_VERIFICATION'
    still=client.post(f'/api/candidates/{cid}/release',headers=headers())
    assert still.status_code==403
    v=client.post(f'/api/candidates/{cid}/verify',headers=headers(),json={"result":"VERIFIED","method_ref":"demo identifying-details checklist"})
    assert v.status_code==200
    ok=client.post(f'/api/candidates/{cid}/release',headers=headers())
    assert ok.status_code==200 and ok.json()['status']=='RETURNED'

def test_security_unauthorized_viewer_denied(client):
    assert client.post('/api/comparisons',headers=headers('viewer1'),json={"lost_report_id":"L-014"}).status_code==403
    assert client.get('/api/audit',headers=headers('viewer1')).status_code==403

def test_escalation_requires_note_and_supervisor_resolution(client):
    run=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":"L-014"}).json(); cid=run['candidates'][0]['candidate_id']
    no_note=client.post(f'/api/candidates/{cid}/review',headers=headers(),json={"new_status":"ESCALATED","note":""})
    assert no_note.status_code==403
    esc=client.post(f'/api/candidates/{cid}/review',headers=headers(),json={"new_status":"ESCALATED","note":"disputed ownership"})
    assert esc.status_code==200
    staff=client.post(f'/api/candidates/{cid}/review',headers=headers(),json={"new_status":"PENDING_REVIEW","note":""})
    assert staff.status_code==403
    sup=client.post(f'/api/candidates/{cid}/review',headers=headers('supervisor1'),json={"new_status":"PENDING_REVIEW","note":"resolved"})
    assert sup.status_code==200

def test_history_edit_marks_candidate_stale(client):
    run=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":"L-014"}).json(); cid=run['candidates'][0]['candidate_id']
    edit=client.patch('/api/reports/L-014',headers=headers(),json={"expected_version":1,"reason":"clarification","location":"Wimberly Library third floor"})
    assert edit.status_code==200 and edit.json()['current_version']==2
    blocked=client.post(f'/api/candidates/{cid}/review',headers=headers(),json={"new_status":"REJECTED","note":""})
    assert blocked.status_code==409
    history=client.get('/api/reports/L-014/history',headers=headers()).json(); assert len(history)==2

def test_deterministic_order_for_multiple_candidates(client):
    lost=client.post('/api/reports',headers=headers(),json={"report_type":"LOST","category":"umbrella","description":"black compact umbrella","color":"black"}).json()
    for desc in ["black compact umbrella","compact black umbrella","black umbrella"]:
        client.post('/api/reports',headers=headers(),json={"report_type":"FOUND","category":"umbrella","description":desc,"color":"black"})
    c=client.post('/api/comparisons',headers=headers(),json={"lost_report_id":lost['report_id']}).json()['candidates']
    scores=[x['score'] for x in c]; assert scores==sorted(scores,reverse=True)

def test_performance_1000_found_records(tmp_path, monkeypatch):
    import app.config as cfg
    from app.db import init_db,connect,insert_report
    from app.services import run_comparison
    db=tmp_path/'perf.db'; object.__setattr__(cfg.SETTINGS,'database_path',str(db)); init_db(str(db)); conn=connect(str(db))
    lost=insert_report(conn,{"report_type":"LOST","category":"keychain","description":"red keychain with three keys","color":"red"},'perf','L-900')
    for i in range(1000):
        insert_report(conn,{"report_type":"FOUND","category":"keychain","description":f"red keychain with {i%5+1} keys near building {i%20}","color":"red"},'perf',f"F-{1000+i:04d}")
    conn.commit(); t=perf_counter(); out=run_comparison(conn,lost['report_id'],'perf'); elapsed=perf_counter()-t; conn.commit(); conn.close()
    assert elapsed <= 5.0
    assert len(out['candidates'])>0

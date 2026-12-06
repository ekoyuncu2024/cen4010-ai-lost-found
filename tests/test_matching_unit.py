from app.matching import classify_pair, frame_candidates

def test_gray_silver_is_ambiguous_not_hidden():
    a,reason,_=classify_pair('color','gray','silver',.5)
    assert a=='UNKNOWN' and 'ambiguous' in reason

def test_category_boundary_excludes_wrong_item_type():
    lost={'category':'wallet','description':'brown leather wallet'}
    found=[{'report_id':'F-1','category':'backpack','description':'brown leather backpack'}]
    assert frame_candidates(lost,found)==[]

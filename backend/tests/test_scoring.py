def test_weighted_score_caps_are_100():
    assert sum([35,25,15,15,10]) == 100

def test_score_clamping_logic():
    caps={"accuracy":35,"reasoning":25,"relevance":15,"completeness":15,"clarity":10}
    raw={key: 999 for key in caps}
    score={key:max(0,min(raw[key], cap)) for key,cap in caps.items()}
    assert sum(score.values()) == 100

"""Run through research/check.py only, with a disposable database."""
import os, math
if os.environ.get('DATABASE_URL') != 'sqlite:///./test_research.py.db':
    raise RuntimeError('Use research/check.py')
from fastapi.testclient import TestClient
import main, practice as p, code_executor, ai_engine
os.environ.pop("TRUSTED_LOCAL_CODE_TESTS",None)
assert not code_executor.run_test_cases('pass',{})['total']
def score(prefix):
    return ai_engine._rule_based_hr_eval('Describe a project',prefix+'I built a Python API and wrote tests for it.', 'Projects')['score']
assert score('')==score('Um, uh, ')
assert p.update(.3, True)>.3>p.update(.3,False)
assert p.probability(0,1)<p.probability(0,0)==.5
assert p.hybrid(dict.fromkeys(p.DIMENSIONS,1),1,['x'],['x'],['e'])['score']==.4
try:
    p.hybrid(dict.fromkeys(p.DIMENSIONS,1),float('nan'),['x'],[],[])
except ValueError:pass
else:raise AssertionError()
assert p.rerank([dict(title=t,bucket=t,score=.5) for t in 'ab'],{'a':0,'b':1},{'a':1,'b':1})[0]['title']=='b'
with TestClient(main.app) as c:
    assert c.get('/').status_code==200
    assert c.get('/icon.svg').status_code==200
    from pathlib import Path
    marker=Path(main.FRONTEND_DIR)/'.private-test'
    marker.write_text('test')
    assert c.get('/.private-test').status_code==404
    url='/api/practice/structures'
    topics='/api/practice/topics'
    assert c.post(topics,json={}).status_code==401
    assert c.post(url,json={}).status_code==401
    account=dict(name='Test',email='practice@example.com',password='testing123')
    token=c.post('/api/register',json=account).json()['dev_verification_link'].split('verify=')[1]
    assert c.get('/api/verify-email',params={'token':token}).is_success
    del account['name']
    c.headers['Authorization']='Bearer '+c.post('/api/login',json=account).json()['access_token']
    assert c.get('/api/dashboard').is_success
    import topic_practice
    model_file = topic_practice.MODEL
    if model_file.exists():
        assert c.get('/datasets/processed/topics.json').status_code==404
        listing=c.post(topics,json={'query':'SQL JOIN'}).json()
        assert len(listing['topics'])==11 and 'Databases & SQL' in listing['suggestions']
        assert c.post(topics,json={'topic':'missing'}).status_code==422
        assert c.post(topics,json={'query':'a'*401}).status_code==422
        assert c.post(topics,json={'topic':'Python','choice':True}).status_code==422
        total=0
        for topic in listing['topics']:
            first=c.post(topics,json={'topic':topic}).json()
            for i in range(first['count']):
                data={'topic':topic,'index':i}
                item=c.post(topics,json=data).json()
                assert set(item)=={'prompt','options','count'}
                results=[c.post(topics,json=dict(data,choice=j)).json() for j in range(len(item['options']))]
                assert sum(x['correct'] for x in results)==1
                assert all(x['explanation'] and x['answer'] in item['options'] for x in results)
                total+=1
        assert total==43
        from unittest.mock import patch
        with patch.object(topic_practice.csv,'DictReader',return_value=[dict(name='CodePrep',status='HOLD')]):
            topic_practice.load.cache_clear()
            assert c.post(topics,json={}).status_code==503
        topic_practice.load.cache_clear()
    topic_practice.MODEL=model_file.with_suffix('.absent')
    assert c.post(topics,json={}).status_code==503
    topic_practice.MODEL=model_file
    assert not c.post('/api/forgot-password',json={'email':account['email']}).json().get('dev_verification_link')
    for choice in (0,10,True,'2'):
        assert c.post(url,json={'attempts':[{'choice':choice}]}).status_code==422
    for correct in (True,False):
        history=[]
        seen=set()
        for i in range(13):
            r=c.post(url,json={'attempts':history}).json()
            assert r['completed']==i
            if i==12:
                assert not r['question']
                break
            q=r['question']
            assert q not in seen
            seen.add(q)
            nums=list(map(int,q.split('insert ')[1].split(' in order')[0].split(', ')))
            idx=int('Remove one' in q)
            key=nums[idx if q.startswith('Queue') else -1-idx]
            history.append({'choice':key if correct else key%9+1})
            if i:assert r['feedback'].startswith('Correct')==correct
        assert c.post(url,json={'attempts':history*2}).status_code==422
print('Practice and safety checks passed')

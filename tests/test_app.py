import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('EXPORTREADY_DB',str(tmp_path/'test.db'))
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    return TestClient(app)

def project(c,**kw):
    data=dict(name='Demo',roast='green',decaf=False,dried='yes',purpose='business',weight_kg=500);data.update(kw)
    r=c.post('/api/projects',json=data);assert r.status_code==201;return r.json()

def test_create_and_report(client):
    p=project(client);assert p['hs_code']=='0901.11';assert len(p['requirements'])==7
    assert client.get('/api/projects').json()[0]['id']==p['id']
    r=client.patch(f"/api/projects/{p['id']}/requirements/invoice",json={'status':'documented'});assert r.status_code==200
    assert client.get(f"/api/projects/{p['id']}/report").json()['progress']==14

@pytest.mark.parametrize('roast,decaf,code',[('green',False,'0901.11'),('green',True,'0901.12'),('roasted',False,'0901.21'),('roasted',True,'0901.22')])
def test_hs(client,roast,decaf,code):assert project(client,roast=roast,decaf=decaf)['hs_code']==code

def test_rag(client):
    p=project(client);r=client.post(f"/api/projects/{p['id']}/advisor",json={'question':'Apakah kopi mentah membutuhkan sertifikat fitosanitari?'})
    assert r.status_code==200;v=r.json();assert v['mode']=='extractive';assert any(s['id']=='JP-PLANT-01' for s in v['sources'])
    assert client.post(f"/api/projects/{p['id']}/advisor",json={'question':'xyzzy plugh quux'}).json()['mode']=='abstain'

def test_document_comparison(client):
    p=project(client);url=f"/api/projects/{p['id']}/documents/"
    for kind,w in [('invoice',500),('packing',480)]:
        text=f'Exporter: Priangan Coffee\nDestination: Japan\nProduct: Arabica\nNet weight: {w} kg'
        r=client.post(url+kind,files={'file':('sample.txt',text,'text/plain')});assert r.status_code==200
    assert any(f['severity']=='mismatch' and f['field']=='net_weight_kg' for f in r.json()['findings'])
    v=client.put(url+'packing/fields',json={'exporter':'Priangan Coffee','destination':'Japan','product':'Arabica','net_weight_kg':'500'}).json()
    assert len(v['findings'])==4 and all(f['severity']=='match' for f in v['findings'])

def test_invalid_input(client):
    assert client.post('/api/projects',json={'name':'Bad','weight_kg':-1}).status_code==422
    assert client.get('/api/projects/missing').status_code==404
    p=project(client);assert client.post(f"/api/projects/{p['id']}/documents/invoice",files={'file':('bad.exe',b'123','application/octet-stream')}).status_code==400

def test_home(client):assert 'ExportReady' in client.get('/').text

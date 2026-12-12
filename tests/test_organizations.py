import os
import uuid
import pytest
from contextlib import ExitStack
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app import storage,document_jobs

@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"),reason="Requires migrated PostgreSQL")
def test_organization_roles_and_isolation(monkeypatch,tmp_path):
    monkeypatch.setenv("DATABASE_URL",os.environ["TEST_DATABASE_URL"])
    monkeypatch.setenv("XPORTREADY_AUTH","required")
    monkeypatch.setenv("XPORTREADY_ORIGIN","http://testserver")
    monkeypatch.setenv("XPORTREADY_COOKIE_SECURE","false")
    monkeypatch.setenv("XPORTREADY_JOBS","true")
    monkeypatch.setenv("XPORTREADY_OBJECT_STORE","local")
    monkeypatch.setenv("XPORTREADY_OBJECT_DIR",str(tmp_path))
    monkeypatch.setattr(document_jobs,"submit",lambda *_:None)
    emails=[uuid.uuid4().hex+"@example.test" for _ in range(5)]
    oid=None
    try:
        with ExitStack() as stack:
            clients=[stack.enter_context(TestClient(app,headers={"Origin":"http://testserver"})) for _ in emails]
            owner,admin,editor,viewer,outsider=clients
            for c,email in zip(clients,emails):
                assert c.post("/api/auth/register",json={"email":email,"password":"synthetic-password"}).status_code==201
            org=owner.post("/api/organizations",json={"name":"Coffee team"})
            assert org.status_code==201,org.text
            oid=org.json()["id"]
            path="/api/organizations/"+oid
            assert outsider.get(path+"/members").status_code==404
            for email,role in zip(emails[1:4],["admin","editor","viewer"]):
                assert owner.put(path+"/members",json={"email":email,"role":role}).status_code==200
            assert admin.put(path+"/members",json={"email":emails[4],"role":"admin"}).status_code==403
            assert admin.put(path+"/members",json={"email":emails[0],"role":"viewer"}).status_code==403
            assert editor.put(path+"/members",json={"email":emails[4],"role":"viewer"}).status_code==403
            personal=owner.post("/api/projects",json={"name":"Personal","weight_kg":5}).json()["id"]
            assert editor.get("/api/projects/"+personal).status_code==404
            create="/api/projects?organization_id="+oid
            assert viewer.post(create,json={"name":"Denied","weight_kg":5}).status_code==404
            r=editor.post(create,json={"name":"Shared","weight_kg":5})
            assert r.status_code==201,r.text
            pid=r.json()["id"]
            project="/api/projects/"+pid
            assert owner.get(project).status_code==200
            assert viewer.get(project).status_code==200
            assert outsider.get(project).status_code==404
            assert any(p["id"]==pid for p in viewer.get("/api/projects").json())
            assert viewer.patch(project+"/requirements/invoice",json={"status":"documented"}).status_code==404
            assert editor.patch(project+"/requirements/invoice",json={"status":"documented"}).status_code==200
            assert viewer.post(project+"/advisor",json={"question":"invoice packing list"}).status_code==200
            assert viewer.post(project+"/assessments").status_code==404
            draft=editor.post(project+"/assessments")
            assert draft.status_code==201,draft.text
            review=project+"/assessments/"+draft.json()["id"]+"/review"
            assert viewer.post(review,json={"decision":"reviewed","note":"Denied"}).status_code==404
            assert owner.post(review,json={"decision":"reviewed","note":"Read"}).status_code==200
            file={"file":("invoice.txt",b"Exporter: Demo","text/plain")}
            assert viewer.post(project+"/document-jobs/invoice",files=file).status_code==404
            assert viewer.post(project+"/documents/invoice",files=file).status_code==404
            job=editor.post(project+"/document-jobs/invoice",files=file)
            assert job.status_code==202,job.text
            jid=job.json()["id"]
            assert viewer.get(project+"/document-jobs/"+jid+"/original").status_code==200
            assert viewer.post(project+"/document-jobs/"+jid+"/apply").status_code==404
            assert outsider.get(project+"/document-jobs/"+jid+"/original").status_code==404
            assert viewer.get(path+"/audit").status_code==403
            actions={r["action"] for r in owner.get(path+"/audit").json()}
            assert {"organization.created","member.role_set","project.created","requirement.updated","assessment.created","assessment.reviewed","document_job.queued"}<=actions
            members=owner.get(path+"/members").json()
            editor_id=next(m["id"] for m in members if m["email"]==emails[2])
            assert admin.delete(path+"/members/"+editor_id).status_code==200
            assert editor.get(project).status_code==404
            assert editor.get(project+"/document-jobs/"+jid+"/original").status_code==404
            assert owner.get(project).status_code==200
            assert viewer.get(project).status_code==200
    finally:
        with storage.engine().begin() as conn:
            if oid:
                conn.execute(text("DELETE FROM assessment_runs WHERE project_id IN (SELECT id FROM projects WHERE organization_id=:oid)"),{"oid":oid})
                conn.execute(text("DELETE FROM document_jobs WHERE project_id IN (SELECT id FROM projects WHERE organization_id=:oid)"),{"oid":oid})
                conn.execute(text("DELETE FROM projects WHERE organization_id=:oid"),{"oid":oid})
                conn.execute(text("DELETE FROM organization_audit WHERE organization_id=:oid"),{"oid":oid})
                conn.execute(text("DELETE FROM organization_members WHERE organization_id=:oid"),{"oid":oid})
                conn.execute(text("DELETE FROM organizations WHERE id=:oid"),{"oid":oid})
            for email in emails:
                conn.execute(text("DELETE FROM projects WHERE owner_id IN (SELECT id FROM accounts WHERE email=:email)"),{"email":email})
                conn.execute(text("DELETE FROM accounts WHERE email=:email"),{"email":email})

def test_local_organization_disabled(monkeypatch):
    monkeypatch.setenv("XPORTREADY_AUTH","local")
    with TestClient(app) as client:
        assert client.get("/api/organizations").status_code==404
        assert client.post("/api/projects?organization_id=fake",json={"name":"test","weight_kg":5}).status_code==403

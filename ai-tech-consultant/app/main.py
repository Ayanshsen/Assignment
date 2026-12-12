from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
import os, uuid
from .core import init, knowledge_answer, db
from .ingestion import run_ingestion
from .vision import process_pending_images
from .inbox_agent import create_item, import_item, review, list_items, get_prompt_config, feedback_analysis, activate_prompt_revision, item_history, setup as setup_inbox
from .meeting_agents import generate_scope, save_project, approve_project
from .scheduler import start_scheduler

app=FastAPI(title='AI Tech Consultant',version='1.0.0',description='Shared Knowledge Brain API with Inbox and Meeting-to-Scope workflows')
@app.on_event('startup')
def startup():
    init(); setup_inbox(); app.state.scheduler=start_scheduler()

def check(key):
    expected=os.getenv('KNOWLEDGE_API_KEY')
    if expected and key!=expected: raise HTTPException(401,'Invalid API key')
class Q(BaseModel): question:str=Field(min_length=3,max_length=4000)
class Ingest(BaseModel): limit:int|None=None
class Resolve(BaseModel): answer:str=Field(min_length=3,max_length=12000); expert:str='human-expert'; source_url:str|None=None
class InboxCreate(BaseModel): email:str=Field(min_length=5,max_length=12000)
class InboxReview(BaseModel): item_id:str; action:str; final_reply:str|None=None; reviewer:str='reviewer'; reason:str=''
class InboxImport(BaseModel): item_id:str; email:str; category:str; risk:str; draft:str; sources:list[dict]=[]; prompt_version:str='inbox-v1-ts'
class PromptRevision(BaseModel): category:str; instruction:str=Field(min_length=5,max_length=2000); reviewer:str=Field(min_length=2)
class ScopeBuild(BaseModel): transcript:str=Field(min_length=20,max_length=200000); project_id:str='demo-project'; baseline:list[dict]|None=None
class ScopeApprove(BaseModel): project_id:str; version:int; reviewer:str=Field(min_length=2)
@app.get('/',response_class=HTMLResponse)
def ui(): return (Path(__file__).parent/'static'/'index.html').read_text()
@app.get('/health')
def health(): return {'status':'ok','service':'ai-tech-consultant','version':'1.0.0'}
@app.post('/query')
def query(x:Q): return knowledge_answer(x.question)
@app.post('/ingestion/run')
async def ingestion(x:Ingest,x_api_key:str=Header(default='')):
    check(x_api_key); return await run_ingestion(x.limit)
@app.post('/ingestion/images/process')
def image_process(limit:int=10,x_api_key:str=Header(default='')):
    check(x_api_key); return process_pending_images(max(1,min(limit,50)))
@app.get('/ingestion/status')
def ingestion_status():
    c=db(); a=c.execute('SELECT COUNT(*) FROM articles WHERE active=1').fetchone()[0]; n=c.execute('SELECT COUNT(*) FROM chunks WHERE active=1').fetchone()[0]
    runs=[dict(x) for x in c.execute('SELECT * FROM ingestion_runs ORDER BY id DESC LIMIT 10')] if c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='ingestion_runs'").fetchone() else []
    c.close(); return {'articles':a,'chunks':n,'recent_runs':runs}
@app.get('/escalations')
def escalations():
    c=db(); rows=[dict(x) for x in c.execute('SELECT * FROM escalations ORDER BY id DESC')]; c.close(); return rows
@app.post('/escalations/{escalation_id}/resolve')
def resolve(escalation_id:int,x:Resolve):
    c=db(); row=c.execute('SELECT * FROM escalations WHERE id=?',(escalation_id,)).fetchone()
    if not row: c.close(); raise HTTPException(404,'Escalation not found')
    # Store the reviewed answer as a separate knowledge chunk, preserving original article evidence.
    c.execute('INSERT INTO chunks(url,title,content,active) VALUES(?,?,?,1)',(x.source_url or 'human://expert-answer',f'Expert answer: {row["question"]}',f'Human-reviewed answer by {x.expert}: {x.answer}'))
    c.execute("UPDATE escalations SET status='resolved' WHERE id=?",(escalation_id,)); c.commit(); c.close(); return {'resolved':True,'escalation_id':escalation_id,'expert':x.expert}
@app.post('/inbox/items')
def inbox_create(x:InboxCreate):
    try: return create_item(str(uuid.uuid4()),x.email)
    except Exception as e: raise HTTPException(500,str(e))
@app.post('/inbox/import')
def inbox_import(x:InboxImport): return import_item(x.item_id,x.email,x.category,x.risk,x.draft,x.sources,x.prompt_version)
@app.get('/inbox/prompt-config/{category}')
def inbox_prompt_config(category:str): return get_prompt_config(category)
@app.get('/inbox/feedback/analysis/{category}')
def inbox_feedback_analysis(category:str): return feedback_analysis(category)
@app.post('/inbox/prompt-config')
def inbox_prompt_revision(x:PromptRevision):
    try: return activate_prompt_revision(x.category,x.instruction,x.reviewer)
    except ValueError as e: raise HTTPException(400,str(e))
@app.get('/inbox/items')
def inbox_items(): return list_items()
@app.get('/inbox/items/{item_id}/history')
def inbox_history(item_id:str):
    result=item_history(item_id)
    if result is None: raise HTTPException(404,'Inbox item not found')
    return result
@app.post('/inbox/review')
def inbox_review(x:InboxReview):
    try: return review(x.item_id,x.action,x.final_reply,x.reviewer,x.reason)
    except ValueError as e: raise HTTPException(400,str(e))
@app.get('/inbox/stats')
def inbox_stats():
    c=db(); rows=[dict(x) for x in c.execute('SELECT * FROM inbox_category_stats')]; c.close(); return rows
@app.post('/scope/build')
def scope_build(x:ScopeBuild):
    result=generate_scope(x.transcript,x.project_id,x.baseline); version=save_project(x.project_id,result); return {'version':version,**result}
@app.post('/scope/approve')
def scope_approve(x:ScopeApprove): return approve_project(x.project_id,x.version,x.reviewer)
@app.get('/scope/{project_id}/approved')
def scope_approved(project_id:str):
    import json
    c=db(); row=c.execute('SELECT version,payload,reviewer,approved_at FROM scope_projects WHERE project_id=? AND approved=1 ORDER BY version DESC LIMIT 1',(project_id,)).fetchone(); c.close()
    if not row: raise HTTPException(404,'No approved baseline for this project')
    return {'version':row['version'],'payload':json.loads(row['payload']),'reviewer':row['reviewer'],'approved_at':row['approved_at']}
@app.get('/scope/{project_id}/versions')
def scope_versions(project_id:str):
    c=db(); rows=[dict(x) for x in c.execute('SELECT version,approved,reviewer,approved_at,created_at FROM scope_projects WHERE project_id=? ORDER BY version DESC',(project_id,))]; c.close(); return rows

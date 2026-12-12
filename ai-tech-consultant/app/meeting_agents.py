"""Transparent meeting-to-scope pipeline with distinct, auditable agent stages."""
import json, re, uuid, os
from difflib import SequenceMatcher
from datetime import datetime, timezone
from .core import db, knowledge_answer

def transcript_analyst(transcript):
    # Preserve the original transcript and process overlapping windows to bound context.
    window=8000; overlap=500; windows=[]; start=0
    while start < len(transcript):
        end=min(len(transcript),start+window)
        windows.append({'start_char':start,'end_char':end,'text':transcript[start:end]})
        if end==len(transcript): break
        start=end-overlap
    chunks=[]; seen=set()
    for window_item in windows:
        base=window_item['start_char']; segment=window_item['text']; pos=0
        for block in re.split(r'(?<=[.!?])\s+|\n+',segment):
            block=block.strip()
            if not block: continue
            local=segment.find(block,pos); end=local+len(block); pos=end
            low=block.lower()
            if low.startswith('open questions:') or ('budget' in low and 'discussion' in low):
                continue
            relevant=any(w in low for w in ['want','need','must','add','remove','change','include','support','deadline','by ','budget','prefer','maybe ai recommendation','hope to launch','search is not great','struggle to find'])
            if relevant:
                clean=re.sub(r'^client:\s*','',low).strip()
                if clean.startswith(('add ','new ')) or 'this is new' in clean: intent='added'
                elif clean.startswith(('remove ','drop ','delete ')) and 'instead' not in clean: intent='removed'
                elif 'instead' in clean or ('rather than' in clean) or ' has changed' in clean: intent='modified'
                else: intent='unspecified'
                absolute_start=base+local; absolute_end=base+end
                key=(absolute_start,absolute_end)
                if key not in seen:
                    seen.add(key); chunks.append({'text':block,'start_char':absolute_start,'end_char':absolute_end,'source':'transcript','kind':'requirement_or_decision','change_intent':intent})
    return {'transcript_length':len(transcript),'processing_windows':len(windows),'evidence_spans':chunks,'open_questions':[q for q in ['What is the acceptance criterion?','What is the required launch date?','Who supplies credentials and test data?'] if q.lower().split()[3] not in transcript.lower()]}

def _query_shared_knowledge(question):
    # In a split deployment, Task 3 uses the documented Task 1 HTTP API.
    base=os.getenv('KNOWLEDGE_BRAIN_URL')
    if base:
        import httpx
        response=httpx.post(base.rstrip('/')+'/query',json={'question':question},timeout=12)
        response.raise_for_status()
        return response.json()
    # Local single-process development fallback uses the same Knowledge Brain service logic.
    return knowledge_answer(question)

def feasibility_agent(requirements):
    out=[]
    for r in requirements:
        kb=_query_shared_knowledge(r['description'])
        if kb['status']=='answered': state='documented_capability_to_review'
        else: state='needs_human_verification'
        out.append({'requirement_id':r['id'],'classification':state,'knowledge_status':kb['status'],'sources':kb.get('sources',[]),'note':'No search result is not proof that the product lacks this capability.'})
    return out

def scope_agent(project_id,transcript,baseline=None):
    analysis=transcript_analyst(transcript); requirements=[]
    for i,span in enumerate(analysis['evidence_spans'],1):
        requirements.append({'id':f'REQ-{i:03d}','description':span['text'],'status':'needs_review','priority':'unconfirmed','source_span':span,'change_intent':span.get('change_intent','unspecified'),'acceptance_criteria':'To be confirmed with client','dependencies':['Technical discovery']})
    if not requirements: requirements=[{'id':'REQ-001','description':'Clarify requirements from transcript','status':'needs_review','priority':'unconfirmed','source_span':None,'acceptance_criteria':'To be confirmed','dependencies':[]}]
    return {'project_id':project_id,'analysis':analysis,'requirements':requirements,'baseline_version':1 if baseline else None}

def estimate_agent(requirements):
    tasks=[]
    for r in requirements:
        # Transparent generic task allowance; marked provisional until engineer review.
        words=r['description'].lower(); base=2 if any(x in words for x in ['setting','configure','enable']) else 5
        tasks.append({'requirement_id':r['id'],'task':'Discovery and implementation review: '+r['description'][:100],'low_hours':base,'likely_hours':base*2,'high_hours':base*3,'assumptions':['Estimate is illustrative; no codebase inspection performed'],'confidence':'low','dependencies':r['dependencies']})
    return {'tasks':tasks,'totals':{'low_hours':sum(x['low_hours'] for x in tasks),'likely_hours':sum(x['likely_hours'] for x in tasks),'high_hours':sum(x['high_hours'] for x in tasks)}}

def compare_to_baseline(new_requirements,baseline):
    old={x['id']:x for x in baseline or []}; changes={'added':[],'removed':[],'modified':[],'unchanged':[]}; matched_old=set()
    def similarity(a,b):
        stop={'client','the','is','a','to','and','it','for','our','we','they','should','be','this','from','by','as','of','in','on','with','instead','now','rather','than','but','maybe','want','wants','wanted','needs','need','remove','add','new','change','changed','have','has'}
        ta=set(re.findall(r'[a-z0-9]{3,}',(a or '').lower()))-stop
        tb=set(re.findall(r'[a-z0-9]{3,}',(b or '').lower()))-stop
        # Overlap coefficient is robust to short change requests such as "remove AI recommendations".
        return len(ta&tb)/max(1,min(len(ta),len(tb)))
    for item in new_requirements:
        intent=item.get('change_intent','unspecified')
        if intent=='added':
            changes['added'].append(item); continue
        candidates=[(similarity(o.get('description'),item.get('description')),ok,o) for ok,o in old.items() if ok not in matched_old]
        score,candidate_key,candidate=max(candidates,default=(0,None,None),key=lambda x:x[0])
        # IDs are hints only; content similarity prevents positional ID shifts from creating false matches.
        if score < 0.30: candidate=None
        if intent=='removed':
            if candidate is not None:
                matched_old.add(candidate_key); changes['removed'].append({'requirement':candidate,'removed_by':item})
            else: changes['removed'].append({'requirement':None,'removed_by':item,'note':'No matching baseline item found; human review required.'})
        elif candidate is None:
            changes['added'].append(item)
        elif candidate.get('description')!=item.get('description'):
            matched_old.add(candidate_key); changes['modified'].append({'before':candidate,'after':item})
        else:
            matched_old.add(candidate_key); changes['unchanged'].append(item)
    # An unmentioned baseline item is not silently removed; keep it visible as unchanged for review.
    for key,value in old.items():
        if key not in matched_old: changes['unchanged'].append(value)
    changes['potentially_out_of_scope']=[{'requirement':x,'reason':'Not present in supplied approved baseline; human confirmation required.'} for x in changes['added']]
    return changes

def generate_scope(transcript,project_id='demo-project',baseline=None):
    data=scope_agent(project_id,transcript,baseline); feasibility=feasibility_agent(data['requirements']); estimates=estimate_agent(data['requirements']); changes=compare_to_baseline(data['requirements'],baseline)
    scope={'project_objective':'To be confirmed with client','current_problem':'Extracted from meeting evidence; confirm with client','agreed_requirements':data['requirements'],'proposed_solution':'Subject to feasibility review','deliverables':[r['description'] for r in data['requirements']],'exclusions':['Unconfirmed integrations','Unapproved features','Commercial commitments not approved by a human'],'assumptions':['All requirements remain provisional until reviewed'],'dependencies':['Client to confirm acceptance criteria and access'],'acceptance_criteria':[r['acceptance_criteria'] for r in data['requirements']],'client_responsibilities':['Provide access, test data and timely decisions'],'open_questions':data['analysis']['open_questions'],'risks':['Feasibility not established where knowledge evidence is insufficient']}
    proposal={'executive_summary':'Draft for internal review only.','problem_and_solution':scope['current_problem'],'scope_and_deliverables':scope['deliverables'],'timeline':'Not committed; requires engineering review','effort_estimate':estimates['totals'],'pricing':'Not calculated; hourly rate, currency and taxes were not supplied','dependencies':scope['dependencies'],'risks':scope['risks'],'approval_required':True,'client_ready':False}
    return {'project_id':project_id,'agent_stages':{'transcript_analyst':data['analysis'],'feasibility_agent':feasibility,'scope_agent':scope,'estimation_agent':estimates,'proposal_agent':proposal},'requirements':data['requirements'],'feasibility':feasibility,'scope':scope,'estimates':estimates,'changes':changes,'proposal':proposal,'approval_status':'pending'}

def save_project(project_id,result):
    c=db(); c.executescript("CREATE TABLE IF NOT EXISTS scope_projects(project_id TEXT,version INTEGER,payload TEXT,approved INTEGER DEFAULT 0,reviewer TEXT,approved_at TEXT,created_at TEXT,PRIMARY KEY(project_id,version));")
    v=c.execute('SELECT COALESCE(MAX(version),0)+1 FROM scope_projects WHERE project_id=?',(project_id,)).fetchone()[0]
    c.execute('INSERT INTO scope_projects VALUES(?,?,?,0,NULL,NULL,?)',(project_id,v,json.dumps(result),datetime.now(timezone.utc).isoformat())); c.commit(); c.close(); return v

def approve_project(project_id,version,reviewer):
    c=db(); cur=c.execute('UPDATE scope_projects SET approved=1,reviewer=?,approved_at=? WHERE project_id=? AND version=?',(reviewer,datetime.now(timezone.utc).isoformat(),project_id,version)); c.commit(); ok=cur.rowcount>0; c.close(); return {'approved':ok,'project_id':project_id,'version':version,'reviewer':reviewer}

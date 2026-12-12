"""Inbox workflow: classification, grounded draft, human review, learning signals."""
import hashlib, json, sqlite3
from difflib import SequenceMatcher
from datetime import datetime, timezone
from .core import db, email_draft, classify

HIGH_RISK={'refund_cancellation','complaint','quote_request','project_request'}

def setup():
 c=db(); c.executescript("""
 CREATE TABLE IF NOT EXISTS inbox_items(id TEXT PRIMARY KEY, original_email TEXT, category TEXT, draft TEXT, final_reply TEXT, status TEXT, risk TEXT, sources TEXT, created_at TEXT, updated_at TEXT, model_version TEXT, prompt_version TEXT, edited INTEGER DEFAULT 0, reviewer TEXT, review_reason TEXT, sent_hash TEXT);
 CREATE TABLE IF NOT EXISTS inbox_category_stats(category TEXT PRIMARY KEY, consecutive_unchanged INTEGER DEFAULT 0, eligible INTEGER DEFAULT 0, updated_at TEXT);
 CREATE TABLE IF NOT EXISTS inbox_events(id INTEGER PRIMARY KEY,item_id TEXT,event TEXT,details TEXT,actor TEXT,created_at TEXT);
 CREATE TABLE IF NOT EXISTS inbox_feedback(id INTEGER PRIMARY KEY,item_id TEXT,category TEXT,original_draft TEXT,final_reply TEXT,edited INTEGER,length_delta REAL,reviewer TEXT,reason TEXT,created_at TEXT);
 CREATE TABLE IF NOT EXISTS inbox_prompt_versions(id INTEGER PRIMARY KEY,category TEXT,version TEXT,instruction TEXT,active INTEGER DEFAULT 0,created_by TEXT,based_on_feedback_count INTEGER,created_at TEXT);
 """); c.commit(); c.close()

def create_item(item_id,email):
 setup(); cat=classify(email); prompt_config=get_prompt_config(cat); draft=email_draft(email,prompt_config['instruction']); now=datetime.now(timezone.utc).isoformat()
 c=db(); c.execute('INSERT OR REPLACE INTO inbox_items(id,original_email,category,draft,status,risk,sources,created_at,updated_at,model_version,prompt_version) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(item_id,email,cat,draft['draft'],'pending_review',draft['risk'],json.dumps(draft['sources']),now,now,'configured Claude or deterministic fallback',prompt_config['version']))
 c.execute('INSERT INTO inbox_events(item_id,event,details,created_at) VALUES(?,?,?,?)',(item_id,'draft_created',json.dumps({'needs_human':draft['needs_human']}),now)); c.commit(); c.close(); return {**draft,'id':item_id,'status':'pending_review'}

def import_item(item_id,email,category,risk,draft,sources,prompt_version='inbox-v1-ts'):
    """Persist a draft produced by the independent TypeScript agent."""
    setup(); now=datetime.now(timezone.utc).isoformat(); c=db()
    c.execute('INSERT OR REPLACE INTO inbox_items(id,original_email,category,draft,status,risk,sources,created_at,updated_at,model_version,prompt_version) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(item_id,email,category,draft,'pending_review',risk,json.dumps(sources),now,now,'TypeScript client / configured model',prompt_version))
    c.execute('INSERT INTO inbox_events(item_id,event,details,created_at) VALUES(?,?,?,?)',(item_id,'draft_imported_from_typescript',json.dumps({'risk':risk}),now)); c.commit(); c.close()
    return {'id':item_id,'category':category,'risk':risk,'draft':draft,'sources':sources,'status':'pending_review','needs_human':True}

def review(item_id,action,final_reply=None,reviewer='reviewer',reason=''):
 setup(); c=db(); row=c.execute('SELECT * FROM inbox_items WHERE id=?',(item_id,)).fetchone()
 if not row: c.close(); raise ValueError('Inbox item not found')
 now=datetime.now(timezone.utc).isoformat(); original=row['draft']; edited=(final_reply or original)!=original
 if row['status']=='approved_simulated':
  c.close(); return {'id':item_id,'status':'already_processed','edited':bool(row['edited']),'category':row['category'],'delivery':'simulated; duplicate review prevented'}
 if action not in ('approve','edit_and_approve','reject','escalate'): c.close(); raise ValueError('Invalid review action')
 if action=='reject': status='rejected'; sent=None
 elif action=='escalate': status='escalated'; sent=None
 else:
  if not final_reply: final_reply=original
  status='approved_simulated'; sent=final_reply
  # High-risk categories always require explicit human approval, which this endpoint represents.
  # Simulated delivery is never autonomous in this capstone.
  h=hashlib.sha256(final_reply.encode()).hexdigest()
  c.execute('UPDATE inbox_items SET final_reply=?,sent_hash=? WHERE id=?',(final_reply,h,item_id))
 cat=row['category']; c.execute('INSERT OR IGNORE INTO inbox_category_stats(category) VALUES(?)',(cat,))
 if action in ('approve','edit_and_approve') and not edited and action=='approve':
  c.execute('UPDATE inbox_category_stats SET consecutive_unchanged=consecutive_unchanged+1,updated_at=? WHERE category=?',(now,cat))
 else: c.execute('UPDATE inbox_category_stats SET consecutive_unchanged=0,eligible=0,updated_at=? WHERE category=?',(now,cat))
 stat=c.execute('SELECT consecutive_unchanged FROM inbox_category_stats WHERE category=?',(cat,)).fetchone()[0]
 eligible=stat>=20 and cat not in HIGH_RISK
 c.execute('UPDATE inbox_category_stats SET eligible=? WHERE category=?',(int(eligible),cat))
 c.execute('UPDATE inbox_items SET status=?,final_reply=?,edited=?,reviewer=?,review_reason=?,updated_at=? WHERE id=?',(status,sent,int(edited),reviewer,reason,now,item_id))
 final_text=sent or (final_reply or '')
 length_delta=(len(final_text)-len(original))/max(1,len(original)) if final_text else -1.0
 c.execute('INSERT INTO inbox_feedback(item_id,category,original_draft,final_reply,edited,length_delta,reviewer,reason,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(item_id,cat,original,final_text,int(edited),length_delta,reviewer,reason,now))
 c.execute('INSERT INTO inbox_events(item_id,event,details,actor,created_at) VALUES(?,?,?,?,?)',(item_id,action,json.dumps({'edited':edited,'category':cat,'consecutive_unchanged':stat,'autonomy_eligible':eligible}),reviewer,now))
 c.commit(); c.close(); return {'id':item_id,'status':status,'edited':edited,'category':cat,'consecutive_unchanged':stat,'autonomy_eligible':eligible,'delivery':'simulated; no external email was sent' if sent else None}

def list_items():
 setup(); c=db(); rows=[dict(x) for x in c.execute('SELECT * FROM inbox_items ORDER BY created_at DESC')]; c.close()
 for x in rows: x['sources']=json.loads(x['sources'] or '[]')
 return rows


def get_prompt_config(category):
    setup(); c=db(); row=c.execute('SELECT version,instruction FROM inbox_prompt_versions WHERE category=? AND active=1 ORDER BY id DESC LIMIT 1',(category,)).fetchone(); c.close()
    return {'version':row['version'] if row else 'inbox-v1','instruction':row['instruction'] if row else ''}

def feedback_analysis(category):
    setup(); c=db(); rows=[dict(x) for x in c.execute('SELECT edited,length_delta FROM inbox_feedback WHERE category=?',(category,))]; c.close()
    count=len(rows); edited=sum(x['edited'] for x in rows); avg_delta=sum(x['length_delta'] for x in rows)/count if count else 0.0
    suggestion=''
    if count>=3 and edited/count>=0.3 and avg_delta<=-0.15:
        suggestion='Keep replies concise; reviewers frequently shorten drafts. State the answer first and remove repeated courtesy language.'
    elif count>=3 and edited/count>=0.3:
        suggestion='Review recurring edits in this category and prefer the approved wording patterns. Avoid adding facts not present in the Knowledge Brain evidence.'
    return {'category':category,'reviewed_count':count,'edited_count':edited,'edit_rate':round(edited/count,3) if count else None,'average_length_delta':round(avg_delta,3) if count else None,'suggested_instruction':suggestion,'note':'Suggestion is derived from stored reviewer outcomes and must be approved before activation.'}

def activate_prompt_revision(category,instruction,reviewer):
    if not instruction.strip(): raise ValueError('Instruction cannot be empty')
    setup(); c=db(); count=c.execute('SELECT COUNT(*) FROM inbox_feedback WHERE category=?',(category,)).fetchone()[0]
    version_no=c.execute('SELECT COUNT(*) FROM inbox_prompt_versions WHERE category=?',(category,)).fetchone()[0]+1
    version=f'{category}-v{version_no+1}'
    c.execute('UPDATE inbox_prompt_versions SET active=0 WHERE category=?',(category,))
    c.execute('INSERT INTO inbox_prompt_versions(category,version,instruction,active,created_by,based_on_feedback_count,created_at) VALUES(?,?,?,1,?,?,?)',(category,version,instruction,reviewer,count,datetime.now(timezone.utc).isoformat()))
    c.commit(); c.close(); return {'category':category,'version':version,'active':True,'based_on_feedback_count':count,'created_by':reviewer}


def item_history(item_id):
    setup(); c=db(); item=c.execute('SELECT id,category,status,reviewer,review_reason,created_at,updated_at,prompt_version FROM inbox_items WHERE id=?',(item_id,)).fetchone()
    if not item: c.close(); return None
    events=[dict(x) for x in c.execute('SELECT event,details,actor,created_at FROM inbox_events WHERE item_id=? ORDER BY id',(item_id,))]
    feedback=[dict(x) for x in c.execute('SELECT category,edited,length_delta,reviewer,reason,created_at FROM inbox_feedback WHERE item_id=? ORDER BY id',(item_id,))]
    c.close(); return {'item':dict(item),'events':events,'feedback':feedback}

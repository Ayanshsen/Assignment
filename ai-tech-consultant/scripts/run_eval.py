"""Run the deterministic smoke/evaluation set against local workflow functions."""
import csv, json, os, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
os.environ.setdefault('KNOWLEDGE_DB',str(ROOT/'data'/'eval_knowledge.db'))
from app.core import init, knowledge_answer, email_draft
from app.meeting_agents import generate_scope
init(); rows=[]
for task,file in [('knowledge','knowledge_eval_20.csv'),('inbox','inbox_eval_20.csv'),('scope','scope_eval_20.csv')]:
 with open(ROOT/'data'/file,encoding='utf-8') as f:
  data=list(csv.DictReader(f))
 for i,row in enumerate(data,1):
  start=time.perf_counter(); passed=False; actual='';
  try:
   if task=='knowledge':
    q=row.get('question') or row.get('input') or row.get('query') or next((v for k,v in row.items() if k not in ('case_id','expected_behavior')), ''); out=knowledge_answer(q); actual=out['status']; passed=bool(out.get('answer'))
   elif task=='inbox':
    q=row.get('email') or row.get('input_email') or row.get('input') or next((v for k,v in row.items() if k not in ('case_id','expected_category')), ''); out=email_draft(q); actual=out['category']; passed=bool(out.get('draft'))
   else:
    q=row.get('transcript') or row.get('input') or next((v for k,v in row.items() if k not in ('case_id','expected_behavior')), ''); out=generate_scope(q); actual=str(len(out['requirements'])); passed=bool(out.get('scope') and out.get('proposal'))
  except Exception as e: actual='ERROR:'+str(e)
  rows.append({'task':task,'case_id':f'{task[:2].upper()}-{i:03d}','model':'deterministic-fallback','expected':'See source CSV; human scoring required','actual':actual,'quality':'not_scored','latency_ms':round((time.perf_counter()-start)*1000,2),'cost_usd':0.0,'passed_smoke':passed,'failure_reason':'' if passed else 'No output or runtime error'})
out=ROOT/'data'/'evaluation_run.csv'
with out.open('w',newline='',encoding='utf-8') as f:
 w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
print(json.dumps({'records':len(rows),'by_task':{t:sum(x['task']==t for x in rows) for t in ['knowledge','inbox','scope']},'smoke_passed':sum(x['passed_smoke'] for x in rows),'smoke_failed':sum(not x['passed_smoke'] for x in rows),'quality_scores':'not scored; requires human ground-truth review','model_comparison':'pending API credentials and second configured model','output':str(out)},indent=2))

"""Independent Task 3 HTTP client; the service's feasibility stage uses Task 1 /query."""
import argparse, json, os, urllib.request

def main():
    p=argparse.ArgumentParser(); p.add_argument('transcript'); p.add_argument('--project',default='demo-project'); p.add_argument('--baseline'); p.add_argument('--api',default=os.getenv('KNOWLEDGE_BRAIN_URL','http://127.0.0.1:8000')); a=p.parse_args()
    transcript=open(a.transcript,encoding='utf-8').read(); baseline=json.load(open(a.baseline,encoding='utf-8')) if a.baseline else None
    payload=json.dumps({'transcript':transcript,'project_id':a.project,'baseline':baseline}).encode()
    req=urllib.request.Request(a.api+'/scope/build',data=payload,headers={'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=30) as response: print(json.dumps(json.load(response),indent=2))
if __name__=='__main__': main()

"""One-command local launcher for the shared API and independent TypeScript Inbox Agent."""
import os, signal, subprocess, sys, time
from pathlib import Path
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parent
children=[]
def stop(*_):
    for p in reversed(children):
        if p.poll() is None: p.terminate()
    for p in reversed(children):
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired: p.kill()
    raise SystemExit(0)

def main():
    load_dotenv(ROOT/'.env')
    env=os.environ.copy(); env.setdefault('KNOWLEDGE_BRAIN_URL','http://127.0.0.1:8000')
    signal.signal(signal.SIGINT,stop); signal.signal(signal.SIGTERM,stop)
    build=subprocess.run(['npm','run','build'],cwd=ROOT/'task2-inbox-agent',env=env)
    if build.returncode: raise SystemExit('TypeScript build failed. Run npm install in task2-inbox-agent and retry.')
    api=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000'],cwd=ROOT,env=env); children.append(api)
    time.sleep(1.5)
    inbox_env=env.copy(); inbox_env['KNOWLEDGE_BRAIN_URL']='http://127.0.0.1:8000'; inbox_env.setdefault('PORT','3001')
    inbox=subprocess.Popen(['node','dist/index.js'],cwd=ROOT/'task2-inbox-agent',env=inbox_env); children.append(inbox)
    print('Knowledge Brain/UI: http://127.0.0.1:8000 | Inbox Agent: http://127.0.0.1:3001',flush=True)
    try:
        while True:
            for p in children:
                if p.poll() is not None: stop()
            time.sleep(1)
    except KeyboardInterrupt: stop()
if __name__=='__main__': main()

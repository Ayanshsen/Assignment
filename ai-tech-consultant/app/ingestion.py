"""Resumable, polite sitemap ingestion with change/removal tracking."""
import asyncio, hashlib, json, os, time, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import httpx
from .core import db, parse_html, split_chunks, SITEMAP

USER_AGENT = os.getenv("CRAWLER_USER_AGENT", "AI-Tech-Consultant-Student-Project/1.0 (+contact: project owner)")
DELAY = float(os.getenv("CRAWL_DELAY_SECONDS", "1.0"))
MAX_CONCURRENCY = int(os.getenv("CRAWL_CONCURRENCY", "2"))

def _ensure_tables():
    c=db(); c.executescript("""
    CREATE TABLE IF NOT EXISTS crawl_manifest(url TEXT PRIMARY KEY, lastmod TEXT, digest TEXT, status TEXT, attempts INTEGER DEFAULT 0, error TEXT, checked_at TEXT);
    CREATE TABLE IF NOT EXISTS article_images(id INTEGER PRIMARY KEY, article_url TEXT, image_url TEXT, alt TEXT, context TEXT, vision_text TEXT, status TEXT DEFAULT 'pending');
    CREATE TABLE IF NOT EXISTS ingestion_runs(id INTEGER PRIMARY KEY, started_at TEXT, finished_at TEXT, discovered INTEGER DEFAULT 0, added INTEGER DEFAULT 0, updated INTEGER DEFAULT 0, removed INTEGER DEFAULT 0, unchanged INTEGER DEFAULT 0, failed INTEGER DEFAULT 0, status TEXT);
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(url UNINDEXED,title,content, tokenize='porter unicode61');
    """); c.commit(); c.close()

def _sitemap_entries(xml_text):
    root=ET.fromstring(xml_text); out={}
    ns={'sm':'http://www.sitemaps.org/schemas/sitemap/0.9'}
    for node in root.findall('.//sm:url',ns) or root.findall('.//url'):
        loc=node.findtext('sm:loc',default='',namespaces=ns) or node.findtext('loc','')
        mod=node.findtext('sm:lastmod',default='',namespaces=ns) or node.findtext('lastmod','')
        if loc and urlparse(loc).scheme=='https': out[loc]=mod
    # Sitemap index support
    if not out:
        maps=[n.text for n in root.iter() if n.tag.endswith('loc') and n.text]
        return {u:'' for u in maps}
    return out

async def _fetch(client,url):
    last=None
    for attempt in range(1,4):
        try:
            r=await client.get(url); r.raise_for_status(); return r.text
        except (httpx.TimeoutException,httpx.NetworkError,httpx.HTTPStatusError) as e:
            last=e
            if isinstance(e,httpx.HTTPStatusError) and e.response.status_code < 500 and e.response.status_code != 429: break
            await asyncio.sleep(0.5 * (2**(attempt-1)))
    raise last

async def run_ingestion(limit=None, sitemap_url=SITEMAP):
    _ensure_tables(); now=datetime.now(timezone.utc).isoformat()
    c=db(); cur=c.execute("INSERT INTO ingestion_runs(started_at,status) VALUES(?, 'running')",(now,)); run_id=cur.lastrowid; c.commit(); c.close()
    report={'run_id':run_id,'discovered':0,'added':0,'updated':0,'removed':0,'unchanged':0,'failed':0,'errors':[]}
    timeout=httpx.Timeout(30)
    async with httpx.AsyncClient(timeout=timeout,follow_redirects=True,headers={'User-Agent':USER_AGENT}) as client:
        try:
            sitemap_text=await _fetch(client,sitemap_url); entries=_sitemap_entries(sitemap_text)
            allowed_host=urlparse(sitemap_url).netloc
            robots_url=f'{urlparse(sitemap_url).scheme}://{allowed_host}/robots.txt'
            robots=RobotFileParser();
            try:
                robots_text=await _fetch(client,robots_url); robots.parse(robots_text.splitlines())
            except httpx.HTTPStatusError as e:
                if e.response.status_code==404: robots.allow_all=True
                else: raise
            # Resolve one level of sitemap indexes.
            if entries and all('/sitemap' in u or u.endswith('.xml') for u in entries):
                expanded={}
                for map_url in list(entries)[:50]:
                    try: expanded.update(_sitemap_entries(await _fetch(client,map_url)))
                    except Exception as e: report['errors'].append({'url':map_url,'error':str(e)[:200]})
                if expanded: entries=expanded
            report['discovered']=len(entries)
            c=db(); existing={r['url']:dict(r) for r in c.execute('SELECT url,digest,status FROM crawl_manifest')}; c.close()
            urls=[u for u in entries if urlparse(u).netloc==allowed_host and robots.can_fetch(USER_AGENT,u)]
            if limit: urls=urls[:max(1,int(limit))]
            sem=asyncio.Semaphore(MAX_CONCURRENCY)
            async def process(url):
                async with sem:
                    try:
                        html=await _fetch(client,url)
                        title,body,images=parse_html(html)
                        digest=hashlib.sha256((title+'\n'+body+'\n'+json.dumps(images,sort_keys=True)).encode()).hexdigest()
                        c=db(); old=c.execute('SELECT digest FROM articles WHERE url=?',(url,)).fetchone()
                        if old and old['digest']==digest:
                            c.execute("INSERT OR REPLACE INTO crawl_manifest(url,lastmod,digest,status,attempts,error,checked_at) VALUES(?,?,?,'unchanged',0,NULL,?)",(url,entries[url],digest,now)); c.commit(); c.close(); report['unchanged']+=1; return
                        c.execute('INSERT OR REPLACE INTO articles(url,title,body,digest,active) VALUES(?,?,?,?,1)',(url,title,body,digest))
                        c.execute('UPDATE chunks SET active=0 WHERE url=?',(url,))
                        try: c.execute('DELETE FROM chunk_embeddings WHERE chunk_id IN (SELECT id FROM chunks WHERE url=?)',(url,))
                        except Exception: pass
                        # Replace prior active chunks and FTS records.
                        c.execute('DELETE FROM chunks_fts WHERE url=?',(url,))
                        new_chunks=[]
                        for chunk in split_chunks(body):
                            chunk_row=c.execute('INSERT INTO chunks(url,title,content,active) VALUES(?,?,?,1)',(url,title,chunk))
                            c.execute('INSERT INTO chunks_fts(url,title,content) VALUES(?,?,?)',(url,title,chunk))
                            new_chunks.append((chunk_row.lastrowid,chunk))
                        c.execute('DELETE FROM article_images WHERE article_url=?',(url,))
                        for im in images:
                            c.execute('INSERT INTO article_images(article_url,image_url,alt,context,status) VALUES(?,?,?,?,?)',(url,im['url'],im.get('alt',''),body[:500],'pending'))
                        c.execute("INSERT OR REPLACE INTO crawl_manifest(url,lastmod,digest,status,attempts,error,checked_at) VALUES(?,?,?,'processed',1,NULL,?)",(url,entries[url],digest,now))
                        c.commit(); c.close()
                        try:
                            from .embeddings import embed_and_store
                            for chunk_id,chunk_text in new_chunks: embed_and_store(url,title,chunk_text,chunk_id)
                        except Exception: pass
                        report['updated' if old else 'added']+=1
                    except Exception as e:
                        c=db(); c.execute("INSERT OR REPLACE INTO crawl_manifest(url,lastmod,digest,status,attempts,error,checked_at) VALUES(?,?,NULL,'failed',1,?,?)",(url,entries[url],str(e)[:500],now)); c.commit(); c.close()
                        report['failed']+=1; report['errors'].append({'url':url,'error':str(e)[:200]})
                    await asyncio.sleep(DELAY)
            await asyncio.gather(*(process(u) for u in urls))
            # Only reconcile removals after a full sitemap scan, never a limited development run.
            if limit is None:
                c=db(); removed=[r['url'] for r in c.execute('SELECT url FROM articles WHERE active=1') if r['url'] not in entries]
                for url in removed:
                    c.execute('UPDATE articles SET active=0 WHERE url=?',(url,)); c.execute('UPDATE chunks SET active=0 WHERE url=?',(url,))
                    try: c.execute('DELETE FROM chunk_embeddings WHERE chunk_id IN (SELECT id FROM chunks WHERE url=?)',(url,))
                    except Exception: pass
                    c.execute('DELETE FROM chunks_fts WHERE url=?',(url,)); c.execute("UPDATE crawl_manifest SET status='removed',checked_at=? WHERE url=?",(now,url))
                c.commit(); c.close(); report['removed']=len(removed)
        except Exception as e:
            report['errors'].append({'url':sitemap_url,'error':str(e)[:200]})
    c=db(); c.execute("UPDATE ingestion_runs SET finished_at=?,discovered=?,added=?,updated=?,removed=?,unchanged=?,failed=?,status=? WHERE id=?",(datetime.now(timezone.utc).isoformat(),report['discovered'],report['added'],report['updated'],report['removed'],report['unchanged'],report['failed'],'completed' if not report['errors'] else 'completed_with_errors',run_id)); c.commit(); c.close()
    return report

"""Optional semantic retrieval using ChromaDB + SentenceTransformers.

If optional packages are absent, the service remains usable with SQLite FTS/keywords.
"""
import os, sqlite3, struct
from .core import db
_MODEL=None
_COLLECTION=None
_CHROMA_DISABLED=False

def _model():
    global _MODEL
    if _MODEL is not None: return _MODEL
    try:
        from sentence_transformers import SentenceTransformer
        _MODEL=SentenceTransformer(os.getenv('EMBEDDING_MODEL','sentence-transformers/all-MiniLM-L6-v2'))
    except Exception: _MODEL=False
    return _MODEL

def _collection():
    global _COLLECTION,_CHROMA_DISABLED
    if _COLLECTION is not None: return _COLLECTION
    if _CHROMA_DISABLED: return None
    try:
        import chromadb
        path=os.getenv('CHROMA_DB_PATH','./data/chroma')
        client=chromadb.PersistentClient(path=path)
        _COLLECTION=client.get_or_create_collection('knowledge_chunks',metadata={'hnsw:space':'cosine'})
        return _COLLECTION
    except Exception:
        _CHROMA_DISABLED=True
        return None

def _pack(vec): return struct.pack(f'{len(vec)}f',*map(float,vec))
def _unpack(blob): return struct.unpack(f'{len(blob)//4}f',blob)

def embed_and_store(url,title,text,chunk_id=None):
    model=_model()
    if not model: return False
    try: vec=model.encode([text],normalize_embeddings=True)[0]
    except Exception: return False
    c=db(); c.execute('CREATE TABLE IF NOT EXISTS chunk_embeddings(chunk_id INTEGER PRIMARY KEY,embedding BLOB NOT NULL,model TEXT NOT NULL)')
    if chunk_id is None: chunk_id=c.execute('SELECT id FROM chunks WHERE url=? AND title=? AND content=? ORDER BY id DESC LIMIT 1',(url,title,text)).fetchone()[0]
    c.execute('INSERT OR REPLACE INTO chunk_embeddings VALUES(?,?,?)',(chunk_id,_pack(vec),os.getenv('EMBEDDING_MODEL','all-MiniLM-L6-v2'))); c.commit(); c.close()
    collection=_collection()
    if collection is not None:
        try: collection.upsert(ids=[str(chunk_id)],embeddings=[list(map(float,vec))],metadatas=[{'url':url,'title':title,'content':text}])
        except Exception: pass
    return True

def semantic_search(query,k=5):
    model=_model()
    if not model: return []
    try: q=model.encode([query],normalize_embeddings=True)[0]
    except Exception: return []
    collection=_collection()
    if collection is not None:
        try:
            c=db(); active={str(x['id']) for x in c.execute('SELECT id FROM chunks WHERE active=1')}; c.close()
            found=collection.query(query_embeddings=[list(map(float,q))],n_results=max(k*3,k),include=['metadatas','distances'])
            results=[]
            ids=(found.get('ids') or [[]])[0]; metas=(found.get('metadatas') or [[]])[0]; distances=(found.get('distances') or [[]])[0]
            for cid,meta,distance in zip(ids,metas,distances):
                if cid not in active: continue
                results.append({'url':meta['url'],'title':meta['title'],'content':meta['content'],'relevance':round(1-float(distance),4),'retrieval':'chroma_vector'})
            if results: return results[:k]
        except Exception: pass
    # Fallback semantic scan if ChromaDB is unavailable; still uses the same embedding model.
    c=db()
    try: rows=c.execute('SELECT ch.id,ch.url,ch.title,ch.content,ce.embedding FROM chunks ch JOIN chunk_embeddings ce ON ch.id=ce.chunk_id WHERE ch.active=1').fetchall()
    except sqlite3.OperationalError: c.close(); return []
    c.close(); scored=[]
    for r in rows:
        v=_unpack(r['embedding']); score=sum(float(a)*float(b) for a,b in zip(q,v))
        scored.append((score,{'url':r['url'],'title':r['title'],'content':r['content']}))
    return [dict(x,relevance=round(float(s),3),retrieval='sqlite_embedding_fallback') for s,x in sorted(scored,key=lambda z:z[0],reverse=True)[:k]]

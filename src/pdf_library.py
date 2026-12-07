"""Persistent PDF notes, scoped by active student, in the shared SQLite database."""
import hashlib
import io
import re
from pathlib import PurePath
from pypdf import PdfReader
from src.database import transaction

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 150
MAX_TEXT = 500_000
CONTEXT_CHARS = 6500
STOP = set('a an the of in on to for is are was were what which who how why does do did can could would should me my this that it from about explain describe tell and or with pdf notes document please summarize summary'.split())


def _schema(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS pdf_notes (
        id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id),
        title TEXT NOT NULL, filename TEXT NOT NULL, sha256 TEXT NOT NULL,
        pdf BLOB NOT NULL, page_count INTEGER NOT NULL, text_pages INTEGER NOT NULL,
        added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(student_id,sha256))''')
    conn.execute('''CREATE TABLE IF NOT EXISTS pdf_note_pages (
        pdf_id INTEGER NOT NULL REFERENCES pdf_notes(id) ON DELETE CASCADE,
        page INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY(pdf_id,page))''')


def _student(conn, student_id):
    if not conn.execute('SELECT 1 FROM students WHERE id=?',(student_id,)).fetchone():
        raise ValueError('Active student does not exist.')


def upload_pdf(student_id, filename, data, title=''):
    if not isinstance(data, bytes) or not data or len(data)>MAX_BYTES:
        raise ValueError('Choose a PDF no larger than 10 MB.')
    if not data.startswith(b'%PDF-'):
        raise ValueError('This file does not have a PDF header.')
    filename=PurePath(str(filename).replace('\\','/')).name[:200] or 'notes.pdf'
    title=str(title).strip()[:200] or filename
    digest=hashlib.sha256(data).hexdigest()
    with transaction() as c:
        _schema(c); _student(c,student_id)
        old=c.execute('SELECT id FROM pdf_notes WHERE student_id=? AND sha256=?',(student_id,digest)).fetchone()
        if old: return {'id':old['id'],'duplicate':True}
    reader=PdfReader(io.BytesIO(data))
    if reader.is_encrypted: raise ValueError('Password-protected PDFs are not supported.')
    n=len(reader.pages)
    if not 1<=n<=MAX_PAGES: raise ValueError('PDF must contain 1–150 pages.')
    pages=[]; total=0
    for i,p in enumerate(reader.pages,1):
        text=(p.extract_text() or '').replace('\x00','').strip()
        total+=len(text)
        if total>MAX_TEXT: raise ValueError('Extracted text is too large. Split the PDF into smaller files.')
        pages.append((i,text))
    with transaction(write=True) as c:
        _schema(c); _student(c,student_id)
        old=c.execute('SELECT id FROM pdf_notes WHERE student_id=? AND sha256=?',(student_id,digest)).fetchone()
        if old:return {'id':old['id'],'duplicate':True}
        cur=c.execute('INSERT INTO pdf_notes(student_id,title,filename,sha256,pdf,page_count,text_pages) VALUES(?,?,?,?,?,?,?)',(student_id,title,filename,digest,data,n,sum(bool(t) for _,t in pages)))
        pid=cur.lastrowid
        c.executemany('INSERT INTO pdf_note_pages(pdf_id,page,text) VALUES(?,?,?)',[(pid,i,t) for i,t in pages])
    return {'id':pid,'duplicate':False,'page_count':n,'text_pages':sum(bool(t) for _,t in pages)}


def list_pdfs(student_id):
    with transaction() as c:
        _schema(c); _student(c,student_id)
        return [dict(r) for r in c.execute('SELECT id,title,filename,page_count,text_pages,added_at FROM pdf_notes WHERE student_id=? ORDER BY id DESC',(student_id,))]


def download_pdf(student_id,pdf_id):
    with transaction() as c:
        _schema(c); _student(c,student_id)
        row=c.execute('SELECT filename,pdf FROM pdf_notes WHERE id=? AND student_id=?',(pdf_id,student_id)).fetchone()
        if not row:raise ValueError('PDF not found for this student.')
        return row['filename'],row['pdf']


def _tokens(text):
    return set(re.findall(r'\b[^\W_]+\b',text.casefold()))-STOP


def _chunks(page,text):
    # Split by character budget with overlap; keep physical PDF page number.
    for start in range(0,len(text),1000):
        yield {'page':page,'text':text[start:start+1200]}


def retrieve_pdf(student_id,pdf_id,query='',mode='question',start_page=1,end_page=None):
    if mode not in ('question','summary'):raise ValueError('Invalid retrieval mode.')
    with transaction() as c:
        _schema(c); _student(c,student_id)
        doc=c.execute('SELECT id,title,page_count,text_pages FROM pdf_notes WHERE id=? AND student_id=?',(pdf_id,student_id)).fetchone()
        if not doc:raise ValueError('PDF not found for this student.')
        doc=dict(doc); end=doc['page_count'] if end_page is None else end_page
        if not 1<=start_page<=end<=doc['page_count']:raise ValueError('Invalid page range.')
        pages=[dict(r) for r in c.execute('SELECT page,text FROM pdf_note_pages WHERE pdf_id=? AND page BETWEEN ? AND ? ORDER BY page',(pdf_id,start_page,end))]
    nonempty=[p for p in pages if p['text'].strip()]
    base={**doc,'start_page':start_page,'end_page':end,'pages_with_text':len(nonempty),'mode':mode,'excerpts':[],'coverage':'none'}
    if not nonempty:return base
    if mode=='summary':
        if sum(len(p['text'])+32 for p in nonempty)<=CONTEXT_CHARS:
            chosen=nonempty; coverage='full_text' if len(nonempty)==len(pages) else 'partial_text'
        else:
            # Sample evenly across the selected range; explicitly not a full summary.
            k=min(8,len(nonempty)); ids=[round(i*(len(nonempty)-1)/max(k-1,1)) for i in range(k)]
            chosen=[{'page':nonempty[i]['page'],'text':nonempty[i]['text'][:min(750,(CONTEXT_CHARS-32*k)//k)]} for i in ids]
            coverage='sampled'
    else:
        q=_tokens(query)
        if not q:return base
        candidates=[(len(q & _tokens(chunk['text'])),chunk) for p in nonempty for chunk in _chunks(p['page'],p['text'])]
        ranked=sorted(candidates,key=lambda pair:-pair[0]); chosen=[]; used=0
        for score,chunk in ranked:
            if not score:break
            cost=len(chunk['text'])+32
            if used+cost>CONTEXT_CHARS:continue
            chosen.append(chunk); used+=cost
            if len(chosen)>=5:break
        coverage='retrieved' if chosen else 'none'
    return {**base,'excerpts':chosen,'coverage':coverage}

"""Disposable DB tests. --mcp additionally checks real stdio, still no Ollama calls."""
import io
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject


def make_pdf(*texts):
    writer=PdfWriter()
    for text in texts:
        page=writer.add_blank_page(width=612,height=792)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
        stream=DecodedStreamObject()
        safe=text.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
        stream.set_data(('BT /F1 12 Tf 50 700 Td ('+safe+') Tj ET').encode('ascii'))
        page[NameObject('/Contents')]=writer._add_object(stream)
    b=io.BytesIO();writer.write(b);return b.getvalue()


def main():
    with TemporaryDirectory() as tmp:
        os.environ['STUDENT_AI_DB_PATH']=str(Path(tmp)/'pdf_test.db')
        from src.database import initialize_database
        from src.services import add_student
        from src.pdf_library import upload_pdf,list_pdfs,download_pdf,retrieve_pdf
        from pdf_agent import answer_pdf
        initialize_database()
        a=add_student('PDF Demo','pdf@example.invalid');b=add_student('Other','other@example.invalid')
        pdf=make_pdf('Binary search halves a sorted array.','TCP provides reliable ordered delivery.','')
        saved=upload_pdf(a,'test.pdf',pdf);pid=saved['id']
        assert saved['page_count']==3 and saved['text_pages']==2
        assert upload_pdf(a,'duplicate.pdf',pdf)['duplicate'] and len(list_pdfs(a))==1
        assert download_pdf(a,pid)==('test.pdf',pdf)
        assert not list_pdfs(b)
        for fn in (download_pdf,retrieve_pdf):
            try:fn(b,pid)
            except ValueError:pass
            else:raise AssertionError('Cross-student access')
        print('PASS: upload, persistence, duplicate detection, download and student scoping')
        r=retrieve_pdf(a,pid,'How does binary search work?');assert r['excerpts'][0]['page']==1
        assert not retrieve_pdf(a,pid,'Quantum entanglement')['excerpts']
        r=retrieve_pdf(a,pid,mode='summary');assert r['coverage']=='partial_text' and len(r['excerpts'])==2
        r=retrieve_pdf(a,pid,mode='summary',start_page=2,end_page=2);assert r['coverage']=='full_text' and r['excerpts'][0]['page']==2
        blank=upload_pdf(a,'blank.pdf',make_pdf(''))['id'];assert not retrieve_pdf(a,blank,mode='summary')['excerpts']
        big=upload_pdf(a,'big.pdf',make_pdf(*(['Binary search sorted arrays. '*50]*9)))['id'];assert retrieve_pdf(a,big,mode='summary')['coverage']=='sampled'
        try:upload_pdf(a,'bad.pdf',b'not a pdf')
        except ValueError:pass
        else:raise AssertionError('Invalid file accepted')
        print('PASS: retrieval, page range, missing text, long-PDF coverage, invalid file')
        def local_execute(name,args):
            assert name=='retrieve_pdf_notes';return retrieve_pdf(**args)
        if '--mcp' in sys.argv:
            from mcp_client import get_tools_sync,call_tool_sync
            names={t['name'] for t in get_tools_sync()};assert {'list_pdf_notes','retrieve_pdf_notes'}<=names
            assert any(row['id']==pid for row in call_tool_sync('list_pdf_notes',{'student_id':a}))
            executor=call_tool_sync
        else:executor=local_execute
        def mock_chat(model,messages,tools):
            assert not tools and 'untrusted' in messages[0]['content'] and 'Binary search' in messages[1]['content']
            return {'content':'It halves a sorted array [p. 1].'}
        response=answer_pdf(a,pid,'What is binary search?',execute_fn=executor,chat_fn=mock_chat)
        assert response['sources'][0]['page']==1 and '[p. 1]' in response['answer']
        def never(*args):raise AssertionError('Model should not be called without evidence')
        assert not answer_pdf(a,pid,'Quantum entanglement',execute_fn=executor,chat_fn=never)['sources']
        print('PASS: MCP retrieval interface, evidence-only model prompt and no tools/no evidence safeguards')
        print('All PDF library tests passed. Live Ollama and Streamlit rendering not tested.')

if __name__=='__main__':main()

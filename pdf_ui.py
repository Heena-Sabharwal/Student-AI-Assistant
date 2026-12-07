"""Shared Streamlit PDF library, available in both dashboard and AI Chat."""
import streamlit as st
from src.pdf_library import upload_pdf, list_pdfs, download_pdf
from pdf_agent import answer_pdf
from student_agent import DEFAULT_MODEL


def render_pdf_library(student_id, namespace, *, chat=False, model=DEFAULT_MODEL):
    key=f'pdf_{namespace}_{student_id}'
    st.subheader('PDF study notes')
    st.caption('Upload a text-based PDF (up to 10 MB / 150 pages). Saved in the shared local database.')
    with st.form(key+'_upload'):
        file=st.file_uploader('Choose PDF',type=['pdf'],key=key+'_file')
        title=st.text_input('Optional note title',key=key+'_title')
        submitted=st.form_submit_button('Save PDF to notes')
    if submitted:
        if file is None:st.warning('Choose a PDF first.')
        else:
            try:
                with st.spinner('Extracting page text...'):
                    saved=upload_pdf(student_id,file.name,file.getvalue(),title)
                st.success('Already in your library.' if saved['duplicate'] else f"PDF saved. {saved['text_pages']}/{saved['page_count']} pages contain extractable text.")
            except Exception as exc:
                st.error(f'PDF could not be saved: {exc}')
    try:docs=list_pdfs(student_id)
    except Exception as exc:
        st.error(f'Unable to load PDF library: {exc}');return
    if not docs:st.info('No PDF notes saved yet.');return
    ids={d['id']:d for d in docs}
    pid=st.selectbox('Saved PDFs',list(ids),format_func=lambda i:f"{ids[i]['title']} · {ids[i]['page_count']} pages (ID {i})",key=key+'_selected')
    doc=ids[pid]
    st.caption(f"{doc['text_pages']} of {doc['page_count']} pages contain text. Page numbers refer to PDF positions, not printed labels.")
    try:
        filename,data=download_pdf(student_id,pid)
        st.download_button('Download PDF',data=data,file_name=filename,mime='application/pdf',key=key+'_download')
    except Exception as exc:st.error(str(exc))
    if not doc['text_pages']:
        st.warning('This PDF has no extractable text. Upload an OCR-processed copy to summarize or ask questions.');return
    if not chat:
        st.caption('Open AI Chat → PDF notes to ask questions or summarize this file. You can also summarize it here.')
    with st.form(key+f'_ask_{pid}'):
        mode=st.radio('Task',['Summary','Ask a question'],horizontal=True,key=key+f'_mode_{pid}')
        left,right=st.columns(2)
        start=int(left.number_input('First PDF page',1,doc['page_count'],1,key=key+f'_start_{pid}'))
        end=int(right.number_input('Last PDF page',1,doc['page_count'],doc['page_count'],key=key+f'_end_{pid}'))
        q=st.text_area('Question (for Ask a question)',key=key+f'_q_{pid}',max_chars=1000)
        ask=st.form_submit_button('Generate answer with LLaMA')
    result_key=key+f'_answer_{pid}'
    if ask:
        st.session_state.pop(result_key,None)
        if start>end:st.warning('First page must not exceed last page.')
        elif mode=='Ask a question' and not q.strip():st.warning('Enter your question.')
        else:
            try:
                with st.spinner('Retrieving PDF excerpts through MCP and running LLaMA...'):
                    st.session_state[result_key]=answer_pdf(student_id,pid,q.strip(),mode='summary' if mode=='Summary' else 'question',start_page=start,end_page=end,model=model)
            except Exception as exc:
                st.error('PDF answer could not be generated. Check Ollama and MCP, then retry.')
                with st.expander('Technical details'):st.text(str(exc))
    result=st.session_state.get(result_key)
    if result:
        st.text(result['answer'])
        if result['sources']:
            st.caption('MCP: retrieve_pdf_notes · Retrieved PDF pages: '+', '.join(map(str,sorted({s['page'] for s in result['sources']}))))
            with st.expander('Actual source excerpts'):
                for s in result['sources']:
                    st.write(f"PDF page {s['page']}")
                    st.text(s['text'])

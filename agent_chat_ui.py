"""Streamlit chat panel for the new MCP agent; legacy dashboard is untouched."""
import streamlit as st
from student_agent import DEFAULT_MODEL, run_agent, confirm_write


def render_message(message):
    with st.chat_message(message['role']):
        st.markdown(message['content'])
        trace = message.get('trace', [])
        if trace:
            executed=[x for x in trace if not x.get('component') and x.get('status')=='ok']
            if executed:
                st.caption('MCP execution: ' + ' → '.join(x['tool'] + (' (' + x['selection'] + ')' if x.get('selection') and x['selection'] != 'model' else '') for x in executed))
            else:
                st.caption('No successful MCP execution for this response.')
            with st.expander('Execution details', expanded=False):
                for call in trace:
                    st.write(f"**{call['tool']}** — {call['status']}")
                    st.json(call)
        elif message['role'] == 'assistant':
            st.caption('No MCP records retrieved in this response.')


def append_result(result):
    st.session_state.agent_history.append({'role': 'assistant', 'content': result['answer'], 'trace': result['trace']})
    st.session_state.agent_pending = result.get('pending')


def render_agent_chat(student_id):
    st.subheader('AI Chat — MCP Agent')
    st.caption('Model-selected and validated routes · Verified academic results · Confirmed writes')
    model = st.text_input('Ollama model', value=DEFAULT_MODEL, key='phase3_model')
    if st.session_state.get('agent_student_id') != student_id:
        st.session_state.agent_history = []
        st.session_state.agent_pending = None
        st.session_state.agent_student_id = student_id
    if 'agent_history' not in st.session_state:
        st.session_state.agent_history = []
    if 'agent_pending' not in st.session_state:
        st.session_state.agent_pending = None
    if st.button('Clear agent conversation', key='phase3_clear'):
        st.session_state.agent_history = []
        st.session_state.agent_pending = None
        st.rerun()
    if not st.session_state.agent_pending:
        mode = st.radio('Chat mode', ['Academic assistant', 'PDF notes'], horizontal=True, key=f'pdf_chat_mode_{student_id}')
        if mode == 'PDF notes':
            from pdf_ui import render_pdf_library
            render_pdf_library(student_id, 'chat', chat=True, model=model.strip() or DEFAULT_MODEL)
            return
    for message in st.session_state.agent_history:
        render_message(message)
    pending = st.session_state.agent_pending
    if pending:
        st.warning('Confirm this exact database change or cancel it.')
        st.json(pending)
        yes, no = st.columns(2)
        if yes.button('Confirm change', key='phase3_confirm', type='primary'):
            st.session_state.agent_pending = None  # consume before performing the write
            with st.spinner('Calling MCP...'):
                append_result(confirm_write(pending, student_id))
            st.rerun()
        if no.button('Cancel change', key='phase3_cancel'):
            st.session_state.agent_pending = None
            st.session_state.agent_history.append({'role': 'assistant', 'content': 'Cancelled. No change was made.'})
            st.rerun()
    prompt = st.chat_input('Ask about your academics or a general topic...', key='phase3_input', disabled=bool(pending))
    if prompt:
        history = st.session_state.agent_history.copy()
        st.session_state.agent_history.append({'role': 'user', 'content': prompt})
        with st.spinner('Thinking and contacting MCP if needed...'):
            append_result(run_agent(prompt, history, student_id, model.strip() or DEFAULT_MODEL))
        st.rerun()

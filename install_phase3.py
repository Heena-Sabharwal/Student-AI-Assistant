"""One guarded change to app.py; keep the old chat as an explicitly selected mode."""
from pathlib import Path
import shutil

path = Path('app.py')
old = 'if st.session_state.current_page == "AI Chat":'
marker = '# PHASE3_AGENT_MODE'
new = '''# PHASE3_AGENT_MODE
if st.session_state.current_page == "AI Chat":
    chat_mode = st.radio("Chat mode", ["MCP Agent", "Legacy chat"], horizontal=True, key="phase3_chat_mode")
    if chat_mode == "MCP Agent":
        from agent_chat_ui import render_agent_chat
        render_agent_chat(ACTIVE_STUDENT_ID)
    else:
        st.caption("Legacy mode: existing profile, grade and timetable edits. Uses the original handlers.")

if st.session_state.current_page == "AI Chat" and st.session_state.get("phase3_chat_mode") == "Legacy chat":'''
text = path.read_text(encoding='utf-8')
if marker in text:
    print('Phase 3 patch already present; no changes made.')
elif text.count(old) != 1 or not any(line == old for line in text.splitlines()):
    raise SystemExit('Chat anchor not found uniquely; no changes made. Send your app.py for adaptation.')
else:
    patched = text.replace(old, new, 1)
    compile(patched, str(path), 'exec')
    backup = path.with_name('app.py.before_phase3')
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(patched, encoding='utf-8')
    print('Phase 3 installed. Original dashboard and legacy chat preserved.')

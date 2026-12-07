"""Guarded dashboard integration; preserve chatbot and original dashboard."""
from pathlib import Path
import ast
import shutil

MARKER='# PHASE5_LIVE_DASHBOARD'
ANCHOR='if st.session_state.current_page == "Dashboard":'
PATCH='''# PHASE5_LIVE_DASHBOARD
if st.session_state.current_page == "Dashboard":
    st.radio("Dashboard view", ["Live records", "Original dashboard"], horizontal=True, key="phase5_dashboard_view")
    if st.session_state.phase5_dashboard_view == "Live records":
        from dashboard_ui import render_dashboard
        render_dashboard(ACTIVE_STUDENT_ID)

if st.session_state.current_page == "Dashboard" and st.session_state.get("phase5_dashboard_view") == "Original dashboard":'''


def patch(text):
    if MARKER in text:return text
    if text.splitlines().count(ANCHOR)!=1:
        raise ValueError('Expected dashboard anchor not found uniquely. No changes made.')
    tree=ast.parse(text)
    if not any(isinstance(n,ast.If) and text.splitlines()[n.lineno-1]==ANCHOR for n in tree.body):
        raise ValueError('Expected top-level dashboard not found. No changes made.')
    if '# PHASE3_AGENT_MODE' not in text:
        raise ValueError('Phase 3 integration marker missing. No changes made; check your branch.')
    updated=text.replace(ANCHOR,PATCH,1)
    compile(updated,'app.py','exec')
    return updated


def main():
    path=Path('app.py')
    text=path.read_text(encoding='utf-8')
    updated=patch(text)
    if updated==text:
        print('Phase 5 already installed.')
        return
    backup=path.with_name('app.py.before_phase5')
    if backup.exists():
        raise SystemExit('Backup already exists; inspect it before reinstalling. No changes made.')
    shutil.copy2(path,backup)
    path.write_text(updated,encoding='utf-8')
    print('Phase 5 installed. Live dashboard is default; original dashboard and chatbot preserved.')

if __name__=='__main__':main()

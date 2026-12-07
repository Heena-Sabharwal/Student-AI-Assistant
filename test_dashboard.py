"""Test dashboard data freshness and student scope using a disposable database."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date,timedelta
from install_phase5 import patch


def main():
    with TemporaryDirectory(prefix='phase5-') as tmp:
        path=Path(tmp)/'demo.db'
        os.environ['STUDENT_AI_DB_PATH']=str(path)
        from src.database import initialize_database,transaction,DB_PATH
        from src import services as s, write_services as w, study_services as study
        from dashboard_data import load_dashboard
        assert DB_PATH==path
        initialize_database()
        sid=s.add_student('Demo','demo@example.invalid')
        other=s.add_student('Other','other@example.invalid')
        ai=s.add_subject('Artificial Intelligence',4)
        ml=s.add_subject('Machine Learning',4)
        w.set_academic_profile(sid,current_year=4,current_semester=7)
        before=load_dashboard(sid)
        assert before['cgpa'] is None and before['attendance_pct'] is None and before['pending']==0
        assert before['profile']['current_semester']==7
        print('PASS: empty records and profile')
        w.upsert_semester_grade(sid,4,'Machine Learning',4,'B',8)
        w.upsert_semester_grade(sid,6,'Generative AI',3,'A+',10)
        w.upsert_semester_grade(sid,7,'Artificial Intelligence',4,'A',9)
        s.add_marks(sid,ai,85,100,7)
        s.add_marks(other,ml,99,100,7)
        for i in range(10):s.record_attendance(sid,ai,(date.today()-timedelta(days=i)).isoformat(),'Present' if i<8 else 'Absent')
        s.record_attendance(other,ml,date.today().isoformat(),'Absent')
        aid=s.add_assignment(sid,'Final Project',(date.today()+timedelta(days=3)).isoformat())
        s.add_assignment(sid,'Old project',(date.today()-timedelta(days=3)).isoformat())
        s.add_assignment(other,'Private assignment',date.today().isoformat())
        s.add_note(sid,'Revision','Attention mechanisms')
        study.add_study_session(sid,'Study AI',date.today().isoformat(),'18:00',60,ai)
        d=load_dashboard(sid)
        assert d['cgpa']==s.get_gpa(sid)['cgpa']==8.91 and d['current_sgpa']==9
        assert len(d['marks'])==1 and d['marks'][0]['score']==85
        assert d['attendance_pct']==80 and d['attendance_summary'][0]['Total']==10 and not d['timetable']
        assert len(d['assignments'])==2 and d['pending']==2 and d['overdue']==1
        assert len(d['notes'])==len(d['sessions'])==1
        print('PASS: fresh marks, GPA, attendance without timetable, assignments, notes and sessions; other student isolated')
        s.set_assignment_status(sid,aid,'Completed')
        w.set_academic_profile(sid,current_semester=8)
        w.upsert_semester_grade(sid,7,'Artificial Intelligence',4,'A+',10)
        d=load_dashboard(sid)
        assert d['pending']==1 and any(r['id']==aid and r['display_status']=='Completed' for r in d['assignments'])
        assert d['profile']['current_semester']==8 and d['current_sgpa'] is None and d['cgpa']==s.get_gpa(sid)['cgpa']
        print('PASS: updated records visible on next snapshot')
        raw=path.read_bytes();load_dashboard(sid);assert path.read_bytes()==raw
        try:load_dashboard(9999)
        except ValueError:pass
        else:raise AssertionError('unknown student allowed')
        missing=Path(tmp)/'missing.db'
        try:load_dashboard(sid,missing)
        except Exception:pass
        else:raise AssertionError('missing file should fail')
        assert not missing.exists()
        print('PASS: read-only snapshot and missing database safeguards')
    sample='''# PHASE3_AGENT_MODE
if st.session_state.current_page == "AI Chat":
    render_agent_chat(ACTIVE_STUDENT_ID)
if st.session_state.current_page == "Dashboard":
    st.title("Original dashboard")
st.caption("Footer")
'''
    result=patch(sample)
    assert 'render_agent_chat(ACTIVE_STUDENT_ID)' in result and 'st.title("Original dashboard")' in result and patch(result)==result
    assert 'render_dashboard(ACTIVE_STUDENT_ID)' in result
    try:patch('print("unrelated file")')
    except ValueError:pass
    else:raise AssertionError('unsafe installer')
    print('PASS: guarded installer, original dashboard preservation and idempotence')
    print('All dashboard data and installer checks passed. Streamlit rendering is not tested here.')

if __name__=='__main__':main()

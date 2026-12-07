"""Test confirmed writes on disposable SQLite. --mcp uses actual MCP stdio; otherwise service adapter."""
import os,sys,tempfile
from pathlib import Path
from datetime import date,timedelta
from test_phase41 import TOOLS, tool, I,S,N
from student_agent import run_agent,confirm_write,build_catalog

NUM={'type':'number'}
EXTRA=[tool('mark_attendance',{'subject_id':I,'attendance_date':S,'status':S},['subject_id','attendance_date','status']),tool('update_assignment_status',{'assignment_id':I,'status':S},['assignment_id','status']),tool('save_note',{'title':S,'content':S},['title','content']),tool('schedule_study_session',{'title':S,'study_date':S,'start_time':S,'duration_minutes':I,'subject_id':N,'notes':S},['title','study_date']),tool('update_study_session',{'session_id':I,'status':S},['session_id','status']),tool('set_academic_profile',{'current_year':N,'current_semester':N}),tool('upsert_semester_grade',{'semester':I,'subject_name':S,'credits':NUM,'grade':S,'grade_point':NUM},['semester','subject_name','credits','grade','grade_point']),tool('get_saved_record',{'kind':S,'record_id':I},['kind','record_id']),tool('create_subject',{'name':S,'credits':I},['name','credits'],student=False)]

def main():
    with tempfile.TemporaryDirectory(prefix='phase43-') as tmp:
        os.environ['STUDENT_AI_DB_PATH']=str(Path(tmp)/'test.db')
        from src import services as s, study_services as study, write_services as w
        from src.database import initialize_database,transaction
        initialize_database()
        student=s.add_student('Demo','demo@example.invalid');other=s.add_student('Other','other@example.invalid')
        ai=s.add_subject('Generative AI',3)
        foreign=s.add_assignment(other,'Private','2026-12-10')
        if '--mcp' in sys.argv:
            from mcp_client import get_tools_sync as discover,call_tool_sync as execute
        else:
            discover=lambda:TOOLS+EXTRA
            def execute(name,args):
                inserts={'create_assignment':(s.add_assignment,'assignment_id'),'record_marks':(s.add_marks,'mark_id'),'mark_attendance':(s.record_attendance,'attendance_id'),'save_note':(s.add_note,'note_id'),'create_subject':(s.add_subject,'subject_id'),'set_academic_profile':(w.set_academic_profile,'profile_id'),'upsert_semester_grade':(w.upsert_semester_grade,'grade_id')}
                if name in inserts:
                    fn,key=inserts[name];return {'success':True,key:fn(**args)}
                return {'list_subjects':s.list_subjects,'list_assignments':s.get_assignments,'get_saved_record':w.get_saved_record,'update_assignment_status':s.set_assignment_status,'schedule_study_session':study.add_study_session,'update_study_session':study.update_study_session_status,'get_semester_grades':s.get_semester_grades}[name](**args)
        def no_model(*a):raise AssertionError('Explicit command should not need model')
        def run(p):return run_agent(p,[],student,discover_fn=discover,execute_fn=execute,chat_fn=no_model)
        def snapshot():
            with transaction() as c:return {t:[tuple(row) for row in c.execute('SELECT * FROM '+t+' ORDER BY rowid')] for t in ('subjects','student_profile','semester_subject_grades','assignments','marks','attendance','notes','study_sessions')}
        def save(p):
            before=snapshot();r=run(p);assert r['pending'],r;assert snapshot()==before,'unconfirmed write'
            r=confirm_write(r['pending'],student,discover_fn=discover,execute_fn=execute);assert r['trace'][0]['status']=='ok' and r['trace'][-1]['status']=='ok',r
            print('PASS:',p);return r['trace'][0]['result']
        day=(date.today()+timedelta(days=1)).isoformat()
        save('Create subject named "Artificial Intelligence" with 4 credits')
        save('Record marks 85 out of 100 in Generative AI for semester 7')
        save(f'Mark attendance in Generative AI on {day} as Present')
        assignment=save(f'Create an assignment titled Demo due {day}')['assignment_id']
        save(f'Mark assignment ID {assignment} as Completed')
        save('Save note titled "Revision" with content "Review attention"')
        session=save(f'Schedule study session titled "Revision" on {day} at 18:00 for 60 minutes')['session_id']
        save(f'Mark study session ID {session} as Completed')
        save('Update my current semester to 8')
        save('Update my current year to 4')
        grade=save('Record semester grade A with grade point 9 and 4 credits in Artificial Intelligence for semester 7')['grade_id']
        grade2=save('Update semester grade A+ with grade point 10 and 4 credits in artificial intelligence for semester 7')['grade_id'];assert grade==grade2
        assert s.get_gpa(student)['cgpa']==10.0 and s.get_student_profile(student)['current_semester']==8
        before=snapshot()
        for p in ('Record marks 120 out of 100 in Generative AI for semester 7','Mark attendance in Unknown on 2026-12-07 as Present',f'Mark assignment ID {foreign} as Completed','Update my current semester to 0','Record semester grade A with grade point 12 and 4 credits in AI for semester 7'):
            r=run(p);assert not r['pending'],r
        assert snapshot()==before
        pending=run('Record marks 50 out of 100 in Generative AI for semester 7')['pending'];assert pending
        assert confirm_write(pending,other,discover_fn=discover,execute_fn=execute)['trace'][0]['status']=='error';assert snapshot()==before
        _,exposed=build_catalog(discover());assert not {'create_subject','set_academic_profile','upsert_semester_grade','get_saved_record'} & {t['function']['name'] for t in exposed}
        assert s.get_assignments(other)[0]['status']=='Pending'
        print('PASS: invalid data, unknown subjects, ownership, cross-student confirmation and restricted model catalogue')
        print('All Phase 4.3 checks passed ('+('live MCP stdio' if '--mcp' in sys.argv else 'direct service adapter; not MCP transport')+').')

if __name__=='__main__':main()

"""Real SQLite integration with mock LLM; --mcp additionally uses real MCP stdio.
Only touches a temporary database. Run as a fresh Python process.
"""
import os, sys, tempfile
from pathlib import Path
from datetime import date, timedelta
from test_phase41 import TOOLS, call
from student_agent import run_agent, confirm_write


def main():
    with tempfile.TemporaryDirectory(prefix='phase41-') as tmp:
        os.environ['STUDENT_AI_DB_PATH']=str(Path(tmp)/'test.db')
        from src import services as s
        from src.database import initialize_database, transaction
        initialize_database()
        student=s.add_student('Synthetic Student','test@example.com')
        subject=s.add_subject('Artificial Intelligence',4)
        with transaction(write=True) as c:
            c.execute('INSERT INTO student_profile(student_id,full_name,current_semester,current_year) VALUES (?,?,?,?)',(student,'Synthetic Student',7,4))
            c.executemany('INSERT INTO semester_subject_grades(student_id,semester,subject_name,credits,grade,grade_point) VALUES (?,?,?,?,?,?)',[(student,4,'ML',4,'B',8),(student,6,'GenAI',3,'A+',10),(student,7,'Artificial Intelligence',4,'A',9)])
        today=date.today().isoformat()
        for status in ['Present']*8+['Absent']*2: s.record_attendance(student,subject,today,status)
        if '--mcp' in sys.argv:
            from mcp_client import get_tools_sync as discover, call_tool_sync as execute
        else:
            discover=lambda:TOOLS
            def execute(name,a):
                if name=='create_assignment':return {'success':True,'assignment_id':s.add_assignment(**a)}
                funcs={'list_subjects':s.list_subjects,'check_attendance':s.get_attendance_percentage,'get_academic_gpa':s.get_gpa,'get_semester_grades':s.get_semester_grades,'list_assignments':s.get_assignments,'list_upcoming_assignments':s.get_upcoming_assignments}
                return funcs[name](**a)
        def run(prompt, response=None, history=()):
            def mock(*args):return response or {'role':'assistant','content':'No tool selected.'}
            return run_agent(prompt,history,student,discover_fn=discover,execute_fn=execute,chat_fn=mock)
        r=run('Hello! How are you?',call('get_student_profile'));assert not r['trace'],r
        r=run('What is my attendance in Artificial Intelligence?');assert '80.0%' in r['answer'] or '80%' in r['answer'],r
        assert [e['tool'] for e in r['trace']]==['list_subjects','check_attendance'],r
        print('PASS: subject-name lookup and attendance from SQLite')
        r=run('What is my CGPA?',call('get_academic_gpa',semester=7));assert '8.91' in r['answer'],r
        r=run('What is my SGPA for semester 7?',call('get_academic_gpa'));assert '9.00' in r['answer'],r
        r=run('Which subjects contributed to that CGPA?',call('get_semester_grades',semester=7));assert 'ML' in r['answer'] and 'GenAI' in r['answer'],r
        print('PASS: cumulative GPA, semester GPA and grade retrieval')
        deadline=(date.today()+timedelta(days=4)).isoformat()
        r=run(f'Create an assignment titled Demo due {deadline}',call('create_assignment',title='Demo',deadline=deadline));assert r['pending'],r
        assert s.get_assignments(student)==[]
        saved=confirm_write(r['pending'],student,discover_fn=discover,execute_fn=execute);assert saved['trace'][0]['status']=='ok',saved
        r=run('Show all my assignments',call('list_assignments'));assert 'Demo' in r['answer'],r
        assert len(s.get_assignments(student))==1
        print('PASS: confirmation before write and persisted assignment read-back')
        print('All integration checks passed using '+('real MCP stdio' if '--mcp' in sys.argv else 'direct service adapter (not MCP transport)')+' and real temporary SQLite; LLM simulated.')

if __name__=='__main__':main()

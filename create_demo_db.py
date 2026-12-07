"""Create an isolated, synthetic database for CLI/MCP testing, never overwrite a file."""
import argparse
import os
from pathlib import Path
from datetime import date,timedelta


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',default='demo_phase42.db')
    args=p.parse_args()
    path=Path(args.output).resolve()
    if path.name=='student.db':p.error('Refusing to use the main database filename.')
    # Exclusive creation prevents overwriting an existing file even on a race.
    with path.open('xb'):pass
    os.environ['STUDENT_AI_DB_PATH']=str(path)
    from src.database import initialize_database,transaction,DB_PATH
    from src import services as s
    if DB_PATH!=path: raise RuntimeError('Unexpected database path; no data inserted.')
    initialize_database()
    student=s.add_student('Demo Student','demo@example.invalid')
    ai=s.add_subject('Artificial Intelligence',4)
    s.add_subject('Machine Learning',4)
    s.add_subject('Generative AI',3)
    with transaction(write=True) as c:
        c.execute('INSERT INTO student_profile(student_id,full_name,institution,current_year,current_semester) VALUES (?,?,?,?,?)',(student,'Demo Student','Demo University',4,7))
        c.executemany('INSERT INTO semester_subject_grades(student_id,semester,subject_name,credits,grade,grade_point) VALUES (?,?,?,?,?,?)',[(student,4,'Machine Learning',4,'B',8),(student,6,'Generative AI',3,'A+',10),(student,7,'Artificial Intelligence',4,'A',9)])
    for i in range(10):
        s.record_attendance(student,ai,(date.today()-timedelta(days=10-i)).isoformat(),'Present' if i<8 else 'Absent')
    s.add_assignment(student,'Synthetic revision exercise',(date.today()+timedelta(days=7)).isoformat())
    s.add_marks(student,ai,85,100,7)
    print('Created synthetic database:',path)
    print('Demo student ID:',student)
    print('Expected: CGPA 8.91; semester 7 SGPA 9.00; AI attendance 80%.')
    print('Use the CLI with STUDENT_AI_DB_PATH set for this database; do not assume legacy dashboard respects that variable.')

if __name__=='__main__':main()

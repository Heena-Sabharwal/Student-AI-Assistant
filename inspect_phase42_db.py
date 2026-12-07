"""Inspect the existing database without creating or changing any files."""
import argparse
import sqlite3
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--student-id',type=int,default=18)
    p.add_argument('--db',default='student.db')
    args=p.parse_args()
    path=Path(args.db).resolve(strict=True)
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        print('Database:',path)
        print('Student ID:',args.student_id)
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ('student_profile','semester_subject_grades','attendance','assignments','marks','notes','study_sessions','semester_timetable'):
            if table not in tables:
                print(f'{table}: table missing');continue
            count=db.execute(f'SELECT COUNT(*) FROM {table} WHERE student_id=?',(args.student_id,)).fetchone()[0]
            print(f'{table}: {count} records for selected student')
        if 'subjects' in tables and 'attendance' in tables:
            print('\nSubject catalogue and selected student attendance counts:')
            for sid,name,total in db.execute('SELECT s.id,s.name,COUNT(a.id) FROM subjects s LEFT JOIN attendance a ON a.subject_id=s.id AND a.student_id=? GROUP BY s.id,s.name ORDER BY s.name',(args.student_id,)):
                print(f'{sid}: {name} — {total} classes')

if __name__=='__main__':main()

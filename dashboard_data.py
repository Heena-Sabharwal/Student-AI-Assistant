"""Fresh, student-scoped, read-only dashboard snapshot of the MCP database."""
from contextlib import closing
from datetime import date
from pathlib import Path
import math
import sqlite3

from src.database import DB_PATH


def _gpa(rows):
    if not rows:
        return None
    if any(not isinstance(r['credits'], (int, float)) or not math.isfinite(r['credits']) or r['credits'] <= 0 or not isinstance(r['grade_point'], (int, float)) or not math.isfinite(r['grade_point']) or not 0 <= r['grade_point'] <= 10 for r in rows):
        raise ValueError('Invalid stored credits or grade points; correct grade records first.')
    return round(sum(r['credits'] * r['grade_point'] for r in rows) / sum(r['credits'] for r in rows), 2)


def load_dashboard(student_id, db_path=None):
    """No cache, no model, no table initialization or writes. One SQLite snapshot."""
    path = Path(DB_PATH if db_path is None else db_path).resolve()
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=15)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA query_only=ON')
        conn.execute('BEGIN')
        def rows(sql, params=(student_id,)):
            return [dict(r) for r in conn.execute(sql, params)]
        student = rows('SELECT id,name FROM students WHERE id=?')
        if not student:
            raise ValueError('Active student does not exist in this database.')
        profiles = rows('SELECT full_name,institution,current_year,current_semester,semester_start_date FROM student_profile WHERE student_id=?')
        profile = profiles[0] if profiles else {}
        profile['full_name'] = profile.get('full_name') or student[0]['name']
        grades = rows('SELECT semester,subject_name,subject_code,credits,grade,grade_point FROM semester_subject_grades WHERE student_id=? ORDER BY semester,subject_name')
        marks = rows('SELECT m.id,COALESCE(s.name,\'Unknown subject\') AS subject,m.score,m.max_score,m.semester FROM marks m LEFT JOIN subjects s ON s.id=m.subject_id WHERE m.student_id=? ORDER BY m.id DESC')
        attendance = rows('SELECT a.id,a.subject_id,COALESCE(s.name,\'Unknown subject\') AS subject,a.date,a.status FROM attendance a LEFT JOIN subjects s ON s.id=a.subject_id WHERE a.student_id=? ORDER BY a.date DESC,a.id DESC')
        assignments = rows('SELECT id,title,deadline,status FROM assignments WHERE student_id=? ORDER BY deadline,id')
        notes = rows('SELECT id,title,content FROM notes WHERE student_id=? ORDER BY id DESC')
        sessions = rows('SELECT t.id,t.title,s.name AS subject,t.study_date,t.start_time,t.duration_minutes,t.status,t.notes FROM study_sessions t LEFT JOIN subjects s ON s.id=t.subject_id WHERE t.student_id=? ORDER BY t.study_date DESC,t.start_time,t.id DESC')
        timetable = rows('SELECT semester,subject_name,weekday,start_time,end_time,room,active FROM semester_timetable WHERE student_id=? ORDER BY semester,weekday,start_time')
        subjects = rows('SELECT id,name,credits FROM subjects ORDER BY name,id', ())
    # Aggregate only the selected student's actual attendance records, not catalogue size.
    groups = {}
    for row in attendance:
        g = groups.setdefault(row['subject_id'], {'Subject ID':row['subject_id'], 'Subject':row['subject'], 'Present':0,'Absent':0,'Total':0})
        g['Total'] += 1
        if row['status'] in ('Present','Absent'):
            g[row['status']] += 1
    for g in groups.values():
        g['Attendance (%)'] = round(100*g['Present']/g['Total'],2)
    grade_error = None
    try:
        cgpa = _gpa(grades)
        sgpas = [{'Semester':sem,'SGPA':_gpa([r for r in grades if r['semester']==sem])} for sem in sorted({r['semester'] for r in grades})]
    except ValueError as exc:
        cgpa,sgpas,grade_error = None,[],str(exc)
    current_sgpa = next((r['SGPA'] for r in sgpas if r['Semester']==profile.get('current_semester')),None)
    today = date.today().isoformat()
    for a in assignments:
        a['display_status'] = 'Overdue' if a['status']=='Pending' and a['deadline']<today else a['status']
    return dict(profile=profile,grades=grades,marks=marks,attendance=attendance,attendance_summary=list(groups.values()),assignments=assignments,notes=notes,sessions=sessions,timetable=timetable,subjects=subjects,cgpa=cgpa,current_sgpa=current_sgpa,sgpas=sgpas,grade_error=grade_error,attendance_pct=round(100*sum(r['status']=='Present' for r in attendance)/len(attendance),2) if attendance else None,pending=sum(a['status']=='Pending' for a in assignments),overdue=sum(a['display_status']=='Overdue' for a in assignments),credits=sum(r['credits'] for r in grades if isinstance(r['credits'],(int,float))),db_path=str(path))

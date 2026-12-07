"""Scoped profile/grade writes and exact read-back of individual saved rows."""
import math,re
from src.database import transaction
from src.services import require_student,positive_int,text_value

# Fixed identifiers only. All record values are parameterized.
RECORDS={
 'attendance':('attendance','id',('id','student_id','subject_id','date','status')),
 'marks':('marks','id',('id','student_id','subject_id','score','max_score','semester')),
 'assignment':('assignments','id',('id','student_id','title','deadline','status')),
 'note':('notes','id',('id','student_id','title','content')),
 'session':('study_sessions','id',('id','student_id','title','subject_id','study_date','start_time','duration_minutes','status','notes')),
 'grade':('semester_subject_grades','id',('id','student_id','semester','subject_name','subject_code','credits','grade','grade_point')),
 'profile':('student_profile','student_id',('student_id','current_year','current_semester')),
}

def get_saved_record(student_id,kind,record_id):
    positive_int(record_id,'Record ID')
    if kind not in RECORDS:raise ValueError('Unsupported record type')
    table,key,columns=RECORDS[kind]
    with transaction() as conn:
        require_student(conn,student_id)
        row=conn.execute(f'SELECT {",".join(columns)} FROM {table} WHERE {key}=? AND student_id=?',(record_id,student_id)).fetchone()
        if not row:raise ValueError('Record not found for this student')
        return dict(row)

def set_academic_profile(student_id,current_year=None,current_semester=None):
    changes={k:positive_int(v,k) for k,v in {'current_year':current_year,'current_semester':current_semester}.items() if v is not None}
    if not changes:raise ValueError('Specify year or semester')
    with transaction(write=True) as conn:
        require_student(conn,student_id)
        conn.execute('INSERT INTO student_profile(student_id) SELECT ? WHERE NOT EXISTS (SELECT 1 FROM student_profile WHERE student_id=?)',(student_id,student_id))
        conn.execute('UPDATE student_profile SET '+','.join(f'{k}=?' for k in changes)+',updated_at=CURRENT_TIMESTAMP WHERE student_id=?',(*changes.values(),student_id))
    return student_id

def upsert_semester_grade(student_id,semester,subject_name,credits,grade,grade_point):
    positive_int(semester,'Semester');subject_name=' '.join(text_value(subject_name,'Subject name').split());grade=text_value(grade,'Grade').upper()
    if not re.fullmatch(r'[A-Z][A-Z0-9+\-]{0,7}',grade):raise ValueError('Invalid grade label')
    if not math.isfinite(credits) or not 0<credits<=100 or not math.isfinite(grade_point) or not 0<=grade_point<=10:raise ValueError('Invalid credits or grade point')
    with transaction(write=True) as conn:
        require_student(conn,student_id)
        rows=conn.execute('SELECT id FROM semester_subject_grades WHERE student_id=? AND semester=? AND subject_name=? COLLATE NOCASE',(student_id,semester,subject_name)).fetchall()
        if len(rows)>1:raise ValueError('Ambiguous existing grade records; correct duplicates first')
        if rows:
            rid=rows[0]['id'];conn.execute('UPDATE semester_subject_grades SET credits=?,grade=?,grade_point=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND student_id=?',(credits,grade,grade_point,rid,student_id))
        else:
            rid=conn.execute('INSERT INTO semester_subject_grades(student_id,semester,subject_name,credits,grade,grade_point) VALUES (?,?,?,?,?,?)',(student_id,semester,subject_name,credits,grade,grade_point)).lastrowid
    return rid

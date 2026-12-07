"""Explicit, validated write commands; no model or direct database access."""
import re
import math
from datetime import date, datetime
from intent_routing import normalized

NUM=r'\d+(?:\.\d+)?'
DAY=r'\d{4}-\d{2}-\d{2}'
GUIDES={
 'record_marks':'Record marks 85 out of 100 in Generative AI for semester 7',
 'mark_attendance':'Mark attendance in Generative AI on 2026-12-07 as Present',
 'save_note':'Save note titled "Revision" with content "Review attention mechanisms"',
 'schedule_study_session':'Schedule study session titled "Revision" on 2026-12-10 at 18:00 for 60 minutes',
 'update_assignment_status':'Mark assignment ID 1 as Completed',
 'update_study_session':'Mark study session ID 1 as Completed',
 'set_academic_profile':'Update my current semester to 8',
 'upsert_semester_grade':'Record semester grade A with grade point 9 and 4 credits in Artificial Intelligence for semester 7',
 'create_subject':'Create subject named "Artificial Intelligence" with 4 credits',
}

def parse_write(prompt):
    """Return (tool, args, subject reference) or None; raises for invalid explicit values."""
    p=re.sub(r'^(?:please\s+|can you\s+|could you\s+|would you\s+)+','',prompt.strip(),flags=re.I).strip()
    if p.endswith(('.', '?', '!')): p=p[:-1].rstrip()
    def match(pattern):return re.fullmatch(pattern,p,re.I)
    def clean(t):
        t=t.strip()
        if len(t)>1 and t[0]==t[-1] and t[0] in ('"',"'"):t=t[1:-1].strip()
        if not t or len(t)>250 or re.search(r'\b(?:and then|and (?:create|add|delete|update|mark|record)|do not|don.t)\b',t,re.I):raise ValueError('Give one clear record name per request.')
        return t
    def day(x):
        if date.fromisoformat(x).isoformat()!=x:raise ValueError('Use a valid YYYY-MM-DD date.')
        return x
    def integer(x):
        n=int(x)
        if n<=0:raise ValueError('IDs, year, semester, credits and duration must be positive.')
        return n
    m=match(rf'(?:record|add|log) (?:my )?marks ({NUM}) (?:out of|/) ({NUM}) in (.+?) for semester (\d+)')
    if m:
        a,b=float(m[1]),float(m[2]);
        if not math.isfinite(a) or not math.isfinite(b) or not 0<=a<=b or b<=0:raise ValueError('Score must be between zero and a positive maximum.')
        return 'record_marks',{'score':a,'max_score':b,'semester':integer(m[4])},clean(m[3])
    m=match(rf'(?:mark|record|log) (?:my )?attendance in (.+?) on ({DAY}) as (Present|Absent)')
    if m:return 'mark_attendance',{'attendance_date':day(m[2]),'status':m[3].title()},clean(m[1])
    m=match(r'(?:mark|update|set) (?:my )?assignment ID (\d+) (?:as|to) (Pending|Completed)')
    if m:return 'update_assignment_status',{'assignment_id':integer(m[1]),'status':m[2].title()},None
    m=match(r'(?:mark|update|set) (?:my )?study session ID (\d+) (?:as|to) (Planned|Completed|Skipped)')
    if m:return 'update_study_session',{'session_id':integer(m[1]),'status':m[2].title()},None
    m=match(r'(?:save|add|create) (?:a )?(?:study )?note titled "([^"\n]+)" with content "([\s\S]+)"')
    if m:
        if not m[2].strip() or len(m[2])>12000:raise ValueError('Note content must contain 1–12000 characters.')
        return 'save_note',{'title':clean(m[1]),'content':m[2].strip()},None
    m=match(rf'schedule (?:a )?study session titled "([^"\n]+)" on ({DAY}) at (\d{{2}}:\d{{2}}) for (\d+) minutes')
    if m:
        if datetime.strptime(m[3],'%H:%M').strftime('%H:%M')!=m[3]:raise ValueError('Use a valid 24-hour HH:MM time.')
        return 'schedule_study_session',{'title':clean(m[1]),'study_date':day(m[2]),'start_time':m[3],'duration_minutes':integer(m[4])},None
    m=match(r'(?:update|set|change) my current (semester|year) to (\d+)')
    if m:return 'set_academic_profile',{'current_'+m[1].lower():integer(m[2])},None
    m=match(rf'(?:record|add|update) (?:my )?semester grade ([A-Za-z][A-Za-z0-9+\-]{{0,7}}) with grade point ({NUM}) and ({NUM}) credits in (.+?) for semester (\d+)')
    if m:
        point,credits=float(m[2]),float(m[3]);
        if not 0<=point<=10 or not 0<credits<=100:raise ValueError('Grade points must be 0–10 and credits must be positive (at most 100).')
        return 'upsert_semester_grade',{'grade':m[1].upper(),'grade_point':point,'credits':credits,'subject_name':clean(m[4]),'semester':integer(m[5])},None
    m=match(r'(?:create|add) (?:a )?subject named "([^"\n]+)" with (\d+) credits')
    if m:return 'create_subject',{'name':clean(m[1]),'credits':integer(m[2])},None
    return None

# These tools must never be selected autonomously by the model.
EXPLICIT_ONLY={'set_academic_profile','upsert_semester_grade','create_subject'}

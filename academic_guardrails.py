"""Narrow read-only safeguards and deterministic presentation of MCP records."""
import re
import json


def academic_intent(prompt, history=()):
    p = prompt.lower()
    personal = bool(re.search(r'\b(my|me|mine|i|am i)\b', p))
    follow = bool(re.search(r'\b(that|those|it|contributed)\b', p))
    if re.search(r'\b(add|record|mark|create|save|schedule|update|delete|change|complete|edit|cancel)\b', p) and not re.search(r'\b(show|what|which|how many|list)\b', p):
        return None
    if re.search(r'\b(subjects?|grades?)\b', p) and (personal or follow) and re.search(r'\b(cgpa|gpa|contributed)\b', p):
        return ('get_semester_grades', {'semester': None})
    if personal and re.search(r'\bcgpa\b|cumulative\s+gpa', p):
        return ('get_academic_gpa', {'semester': None})
    if personal and re.search(r'\bsgpa\b|semester\s+gpa', p) and not re.search(r'\bcgpa\b', p):
        m = re.search(r'\b(?:semester|sem)\s*[-:]?\s*(\d+)\b|\b(\d+)(?:st|nd|rd|th)\s+semester\b', p)
        if m:
            return ('get_academic_gpa', {'semester': int(m.group(1) or m.group(2))})
        # A missing semester must not be invented. All recorded SGPAs are safe to show.
        return ('get_academic_gpa', {'semester': None, '_sgpa_only': True})
    if personal and re.search(r'\b(current semester|which semester|what semester|current year|which year|my profile)\b', p):
        return ('get_student_profile', {})
    if personal and re.search(r'\bassignments?\b', p) and re.search(r'\b(upcoming|due|show|list|what|pending|overdue|completed)\b', p):
        if 'upcoming' in p:
            return ('list_upcoming_assignments', {})
        status = next((s for s in ('Overdue','Completed','Pending') if s.lower() in p), 'All')
        return ('list_assignments', {'status': status})
    if follow and re.search(r'\b(subjects?|grades?)\b',p):
        for item in reversed(history):
            for entry in item.get('trace', []):
                if entry.get('tool') == 'get_academic_gpa' and entry.get('status') == 'ok':
                    sem = entry.get('arguments', {}).get('semester')
                    return ('get_semester_grades', {'semester': sem})
    return None


def write_requested(prompt, history=()):
    pattern = r'\b(add|record|mark|create|save|schedule|update|complete|edit|change|set|log)\b'
    if re.search(pattern, prompt.lower()):
        return True
    # A short clarification may complete an earlier explicit write request.
    if len(prompt.split()) <= 20:
        for item in reversed(history[-4:]):
            if item.get('role') == 'assistant' and item.get('trace'):
                break
            if item.get('role') == 'user':
                return bool(re.search(pattern, str(item.get('content','')).lower()))
    return False


def academic_personal(prompt):
    p=prompt.lower()
    return bool(re.search(r'\b(my|mine|me|i)\b',p) and re.search(r'\b(cgpa|sgpa|gpa|marks|grades|attendance|assignments?|timetable|schedule|semester|profile|notes)\b',p))


def display(value):
    if value is None: return 'Not recorded'
    if isinstance(value, (dict,list)): return json.dumps(value,ensure_ascii=False,default=str)
    return str(value)


def format_read(entry, intent=None, prompt=""):
    name, v = entry['tool'], entry.get('result')
    if isinstance(v, list):
        if not v:
            return {'list_upcoming_assignments':'You have no upcoming pending assignments.', 'list_assignments':'No matching assignments were found.', 'get_semester_grades':'No semester grades are recorded for this request.', 'view_marks':'No numerical marks are recorded for this request.', 'get_timetable':'No timetable entries are recorded for this request.', 'find_notes':'No matching notes were found.', 'list_subjects':'No matching subjects were found.', 'get_study_schedule_tool':'No matching study sessions were found.'}.get(name,'No matching records were found.')
        labels = {'list_upcoming_assignments':'Upcoming assignments','list_assignments':'Assignments','get_semester_grades':'Recorded semester grades','view_marks':'Recorded marks','get_timetable':'Timetable','find_notes':'Study notes','list_subjects':'Matching subjects','get_study_schedule_tool':'Study sessions'}
        keys = {'list_upcoming_assignments':('title','deadline','status','id'), 'list_assignments':('title','deadline','status','id'), 'get_semester_grades':('subject_name','semester','grade','grade_point','credits','subject_code'), 'view_marks':('subject','score','max_score','semester'), 'get_timetable':('subject_name','weekday','start_time','end_time','room','semester'), 'find_notes':('title','content','id'), 'list_subjects':('name','id','credits'), 'get_study_schedule_tool':('title','study_date','start_time','duration_minutes','status','id','notes')}
        rows=[]
        for row in v[:25]:
            parts=[]
            for key in keys.get(name,tuple(row)):
                if key in row:
                    val=row[key]
                    if val is None or val == '': continue
                    if name=='get_timetable' and key=='weekday' and isinstance(val,int) and 0<=val<=6:
                        val=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][val]
                    parts.append(f'{key.replace("_"," ").capitalize()}: {display(val)[:1200]}')
            if name=='get_semester_grades' and row.get('subject_name'):
                rows.append(f'- **{row["subject_name"]}** — Semester {display(row.get("semester"))}; grade {display(row.get("grade"))} ({display(row.get("grade_point"))} points), {display(row.get("credits"))} credits')
            else:
                rows.append('- '+'; '.join(parts))
        suffix=f'\n\nShowing 25 of {len(v)} records. See MCP details for all records.' if len(v)>25 else ''
        return f'**{labels.get(name,"Records")} ({len(v)}):**\n\n'+'\n'.join(rows)+suffix
    if not isinstance(v,dict): return 'The tool returned: '+display(v)
    if name=='get_academic_gpa':
        sem=v.get('semester'); sgpa_only=bool(intent and intent[1].get('_sgpa_only'))
        if sem is not None:
            s=v.get('sgpa'); answer=f'Semester {sem} SGPA: **{s:.2f}**.' if s is not None else f'No SGPA is available for semester {sem}.'
        elif sgpa_only:
            answer='Recorded semester SGPAs:'
        else:
            c=v.get('cgpa'); answer=f'Your calculated CGPA is **{c:.2f}**.' if c is not None else 'No cumulative GPA is available from the recorded grades.'
        if sem is None and v.get('semesters'):
            answer+='\n\n'+'\n'.join(f'- Semester {r["semester"]}: SGPA {r["sgpa"]:.2f}' if r.get('sgpa') is not None else f'- Semester {r["semester"]}: not recorded' for r in v['semesters'])
        if sgpa_only and not v.get('semesters'): answer='No semester GPA records were found.'
        if sgpa_only: answer+='\n\nSpecify a semester if you want only that semester’s SGPA.'
        if v.get('subjects_recorded') is not None: answer+=f'\n\nBased on {v["subjects_recorded"]} recorded subject grade(s) and {display(v.get("credits_recorded"))} credits.'
        return answer+'\n\nCalculated from recorded grades only; this may not be your complete official GPA.'
    if name=='get_student_profile':
        p=prompt.lower()
        if re.search(r'\b(?:current semester|which semester|what semester)\b',p):
            return f'You are currently in **Semester {v["current_semester"]}**.' if v.get('current_semester') is not None else 'Your current semester is not recorded.'
        if re.search(r'\b(?:current year|which year|what year)\b',p):
            return f'You are currently in **Year {v["current_year"]}**.' if v.get('current_year') is not None else 'Your current year is not recorded.'
        if re.search(r'\bmy name\b',p): return 'Your recorded name is '+display(v.get('full_name'))+'.'
        if re.search(r'\bmy (?:institution|college|university)\b',p): return 'Your recorded institution is '+display(v.get('institution'))+'.'
        return '\n'.join(f'- **{label}:** {display(v.get(k))}' for k,label in [('full_name','Name'),('institution','Institution'),('current_year','Current year'),('current_semester','Current semester'),('semester_start_date','Semester start')])
    if name=='check_attendance':
        if not v.get('total_classes'): return 'No attendance records found for this subject. Attendance percentage is not yet available.'
        return f'Attendance: **{display(v.get("percentage"))}%** ({display(v.get("attended_classes"))} of {display(v.get("total_classes"))} recorded classes attended).'
    if name=='required_attendance':
        if not v.get('total_classes'): return 'No attendance records found. Record attendance before calculating required classes.'
        return f'Current attendance: **{display(v.get("current_percentage"))}%**. Target: {display(v.get("target_percentage"))}%. '+display(v.get('message'))
    if name=='calculate_average_percentage':
        return f'Weighted marks percentage reported by the tool: **{display(v.get("average_percentage"))}%**. This is not GPA. A zero may mean no marks have been recorded; check recorded marks.'
    return '\n'.join(f'- **{k.replace("_"," ").capitalize()}:** {display(x)}' for k,x in v.items())


def grounded_answer(trace, intent=None, prompt=""):
    good=[e for e in trace if e.get('status')=='ok']
    if intent:
        good=[e for e in good if e.get('tool')==intent[0]]
    if not good: return None
    # Subject lookup is supporting context, not an answer to attendance/marks.
    if len(good)>1: good=[e for e in good if e['tool']!='list_subjects'] or good
    return '\n\n---\n\n'.join(format_read(e,intent,prompt) for e in good)

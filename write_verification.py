"""Verification rules for confirmed writes, used only by the application."""
VERIFY={
 'record_marks':('marks','mark_id',{'subject_id':'subject_id','score':'score','max_score':'max_score','semester':'semester'}),
 'mark_attendance':('attendance','attendance_id',{'subject_id':'subject_id','attendance_date':'date','status':'status'}),
 'update_assignment_status':('assignment','assignment_id',{'assignment_id':'id','status':'status'}),
 'save_note':('note','note_id',{'title':'title','content':'content'}),
 'schedule_study_session':('session','session_id',{'title':'title','study_date':'study_date','start_time':'start_time','duration_minutes':'duration_minutes','subject_id':'subject_id','notes':'notes'}),
 'update_study_session':('session','session_id',{'session_id':'id','status':'status'}),
 'set_academic_profile':('profile','profile_id',{'current_year':'current_year','current_semester':'current_semester'}),
 'upsert_semester_grade':('grade','grade_id',{'semester':'semester','subject_name':'subject_name','grade':'grade','grade_point':'grade_point','credits':'credits'}),
}

def expected_matches(name, args, row):
    if not isinstance(row,dict):return False
    for source,dest in VERIFY[name][2].items():
        if source not in args:continue
        value=args[source];actual=row.get(dest)
        if source=='subject_name':
            if ' '.join(str(value).split()).casefold()!=' '.join(str(actual).split()).casefold():return False
        elif name=='schedule_study_session' and source=='start_time' and not value:
            if actual not in (None,''):return False
        elif source in ('title','content','notes') and isinstance(value,str):
            if actual!=value.strip():return False
        else:
            if actual!=value:return False
    return True

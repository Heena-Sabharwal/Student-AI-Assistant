"""Functional dashboard: no Ollama or database writes on page navigation."""
from datetime import datetime
import sqlite3
import pandas as pd
import streamlit as st
from dashboard_data import load_dashboard


def _table(rows, fields, empty):
    if not rows:
        st.info(empty)
        return
    data = [{label:r.get(key) for key,label in fields} for r in rows]
    st.dataframe(pd.DataFrame(data), hide_index=True, use_container_width=True)


def _metric(n, suffix=''):
    return 'Not recorded' if n is None else f'{n:.2f}{suffix}'


def render_dashboard(student_id):
    st.header('Academic dashboard')
    left,right=st.columns([4,1])
    left.caption('Live records • same SQLite database as the MCP agent')
    # Button itself causes a Streamlit rerun; query below is intentionally uncached.
    right.button('Refresh records', key='phase5_refresh', use_container_width=True)
    try:
        d=load_dashboard(student_id)
    except (sqlite3.Error, ValueError, OSError) as exc:
        st.error('Unable to load the academic database. No records were changed.')
        with st.expander('Diagnostic details'):
            st.text(str(exc))
        return
    p=d['profile']
    st.subheader(str(p['full_name']))
    st.text(f"{p.get('institution') or 'Institution not recorded'} · Year {p.get('current_year') or '—'} · Semester {p.get('current_semester') or '—'}")
    c=st.columns(4)
    c[0].metric('Calculated CGPA',_metric(d['cgpa']))
    c[1].metric('Current SGPA',_metric(d['current_sgpa']))
    c[2].metric('Recorded attendance',_metric(d['attendance_pct'],'%'))
    c[3].metric('Pending assignments',d['pending'],f"{d['overdue']} overdue",delta_color='off')
    st.caption(f"GPA from {len(d['grades'])} recorded grades / {d['credits']:g} credits; not necessarily official. Attendance covers all saved classes, not just the current semester.")
    if d['grade_error']:st.warning(d['grade_error'])
    tabs=st.tabs(['Grades & marks','Attendance','Assignments','Study workspace','Subjects & timetable'])
    with tabs[0]:
        st.subheader('Semester performance')
        if d['sgpas']:
            frame=pd.DataFrame(d['sgpas']).set_index('Semester')
            st.bar_chart(frame['SGPA'])
            st.dataframe(frame.reset_index(),hide_index=True,use_container_width=True)
        else:st.info('No valid semester GPA records yet.')
        st.subheader('Letter grades')
        _table(d['grades'], [('semester','Semester'),('subject_name','Subject'),('subject_code','Code'),('grade','Grade'),('grade_point','Grade point'),('credits','Credits')], 'No semester grades saved.')
        st.subheader('Numerical assessment marks')
        st.caption('These are separate from semester letter grades and do not automatically change GPA.')
        rows=[{**r,'percentage':round(100*r['score']/r['max_score'],2) if r['max_score'] and r['max_score']>0 else None} for r in d['marks']]
        _table(rows,[('id','Record ID'),('subject','Subject'),('semester','Semester'),('score','Score'),('max_score','Maximum'),('percentage','Percentage')],'No assessment marks saved.')
    with tabs[1]:
        st.subheader('Subject-wise attendance')
        if d['attendance_summary']:
            st.dataframe(pd.DataFrame(d['attendance_summary']),hide_index=True,use_container_width=True)
        else:st.info('No attendance records saved. This is not 0% attendance.')
        st.caption('Attendance is displayed even when no timetable has been configured.')
        st.subheader('Attendance register')
        _table(d['attendance'],[('id','Record ID'),('subject','Subject'),('date','Date'),('status','Status')],'No recorded classes.')
    with tabs[2]:
        st.subheader('All assignments')
        status=st.selectbox('Filter by status',['All','Pending','Overdue','Completed'],key='phase5_assignment_filter')
        assignments=[r for r in d['assignments'] if status=='All' or (r['status']=='Pending' if status=='Pending' else r['display_status']==status)]
        _table(assignments,[('id','Assignment ID'),('title','Title'),('deadline','Deadline'),('display_status','Status')],'No assignments match this filter.')
        st.caption('Use the assignment ID when asking AI Chat to mark an assignment completed.')
    with tabs[3]:
        st.subheader('Study notes')
        _table(d['notes'],[('id','Note ID'),('title','Title'),('content','Content')],'No notes saved.')
        from pdf_ui import render_pdf_library
        render_pdf_library(student_id, 'dashboard')
        st.subheader('Study sessions')
        _table(d['sessions'],[('id','Session ID'),('title','Title'),('subject','Subject'),('study_date','Date'),('start_time','Time'),('duration_minutes','Minutes'),('status','Status'),('notes','Notes')],'No study sessions saved.')
        st.caption('For stored file and marksheet downloads, choose the original dashboard view.')
    with tabs[4]:
        st.subheader('Subject catalogue')
        st.caption('Shared across this database, including existing test subjects. A catalogue entry does not imply enrolment.')
        _table(d['subjects'],[('id','Subject ID'),('name','Subject'),('credits','Credits')],'No subjects saved.')
        st.subheader('Current semester timetable')
        days=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
        tt=[{**r,'day':days[r['weekday']] if isinstance(r['weekday'],int) and 0<=r['weekday']<7 else 'Unknown'} for r in d['timetable'] if r['active'] and r['semester']==p.get('current_semester')]
        _table(tt,[('subject_name','Subject'),('day','Day'),('start_time','Start'),('end_time','End'),('room','Room')],'No active timetable for the current semester.')
    with st.expander('Data source & refresh details'):
        st.text(f"Student ID: {student_id}\nDatabase: {d['db_path']}\nLoaded: {datetime.now().astimezone().isoformat(timespec='seconds')}")
        st.caption('Fresh read-only snapshot on each page rerun. Switch back to Dashboard after confirming a change in AI Chat. No LLM calls are needed to load these records.')

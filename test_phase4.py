"""Offline regression tests. Never connects to Ollama, MCP or real student.db."""
from student_agent import run_agent, confirm_write

I={'type':'integer'}; S={'type':'string'}
N={'anyOf':[I,{'type':'null'}]}
def schema(name,fields,required):
    return {'name':name,'inputSchema':{'type':'object','properties':{'student_id':I,**fields},'required':['student_id',*required]}}
tools=[schema('get_academic_gpa',{'semester':N},[]),schema('get_semester_grades',{'semester':N},[]),schema('get_student_profile',{},[]),schema('list_upcoming_assignments',{},[]),schema('list_assignments',{'status':S},[]),schema('check_attendance',{'subject_id':I},['subject_id']),schema('create_assignment',{'title':S,'deadline':S},['title','deadline'])]
def call(name,**args):return {'role':'assistant','tool_calls':[{'function':{'name':name,'arguments':args}}]}
def reply(text):return {'role':'assistant','content':text}
def execute(name,args):
    if name=='get_academic_gpa':
        sem=args.get('semester'); return {'semester':sem,'cgpa':8.91 if sem is None else None,'sgpa':9 if sem else None,'semesters':[{'semester':7,'sgpa':9}], 'subjects_recorded':3 if sem is None else 1,'credits_recorded':11 if sem is None else 4}
    if name=='get_semester_grades':return [{'subject_name':'AI','semester':7,'grade':'A','grade_point':9,'credits':4}]
    if name=='get_student_profile':return {'current_semester':7,'full_name':'Demo'}
    if name=='check_attendance':return {'percentage':0,'total_classes':0,'attended_classes':0}
    if name=='create_assignment':return {'success':True,'assignment_id':42}
    return []
def run(prompt,responses,history=(),exec_fn=execute):
    calls=[]
    def wrapped(n,a):calls.append((n,a));return exec_fn(n,a)
    def chat(m,msg,t):return responses.pop(0)
    out=run_agent(prompt,history,18,discover_fn=lambda:tools,execute_fn=wrapped,chat_fn=chat)
    return out,calls

def check(label,fn):
    fn();print('PASS:',label)

def cgpa():
    o,c=run('What is my CGPA?',[call('get_academic_gpa',semester=7,student_id=999)])
    assert c==[('get_academic_gpa',{'student_id':18})] and '**8.91**' in o['answer'] and o['trace'][0]['selection']=='model' and 'argument_correction' in o['trace'][0]
check('CGPA filter and student-ID correction',cgpa)
def missing_gpa():
    o,c=run('What is my CGPA?',[call('get_academic_gpa')],exec_fn=lambda n,a:{'cgpa':None,'sgpa':9,'semester':None,'semesters':[]})
    assert 'No cumulative GPA' in o['answer'] and '9.00' not in o['answer']
check('NULL CGPA never replaced by SGPA',missing_gpa)
def sgpa():
    o,c=run('What is my SGPA for semester 7?',[call('get_academic_gpa',semester=6)])
    assert c[0][1]['semester']==7 and 'Semester 7 SGPA: **9.00**' in o['answer']
    o,c=run('What is my SGPA?',[call('get_academic_gpa',semester=6)])
    assert 'Semester 7: SGPA 9.00' in o['answer'] and '8.91' not in o['answer']
check('Explicit and unspecified SGPA',sgpa)
def fallback():
    o,c=run('What is my CGPA?',[reply('Your GPA is 10')]);assert '**8.91**' in o['answer'] and o['trace'][0]['selection']=='read-only fallback'
check('Labeled read-only fallback',fallback)
def followup():
    prev,_=run('What is my CGPA?',[call('get_academic_gpa')]);h=[{'role':'assistant','content':prev['answer'],'trace':prev['trace']}]
    o,c=run('Which subjects contributed to that CGPA?',[call('get_semester_grades',semester=7)],h)
    assert 'AI' in o['answer'] and c[0][1]=={'student_id':18}
check('Follow-up grade retrieval across semesters',followup)
def profile():
    o,c=run('Which semester am I in?',[call('get_student_profile')]);assert 'Current semester:** 7' in o['answer']
check('Profile grounded in stored semester',profile)
def empty():
    o,c=run('Show my upcoming assignments',[call('list_upcoming_assignments')]);assert 'no upcoming pending assignments' in o['answer']
    o,c=run('What is my attendance in AI?',[call('check_attendance',subject_id=1),reply('0%')]);assert 'not yet available' in o['answer']
check('Empty assignments and no attendance records',empty)
def general():
    o,c=run('Explain binary search',[reply('Repeatedly halve the search interval.')]);assert not c and 'halve' in o['answer']
    o,c=run('What is my attendance?',[reply('100%')]);assert not c and '100%' not in o['answer']
check('General knowledge and ungrounded personal claims',general)
def writes():
    o,c=run('Create an assignment titled Demo due 2026-12-10',[call('create_assignment',title='Demo',deadline='2026-12-10')]);assert not c and o['pending']
    bad=confirm_write(o['pending'],19,discover_fn=lambda:tools,execute_fn=execute);assert bad['trace'][0]['status']=='error'
    good=confirm_write(o['pending'],18,discover_fn=lambda:tools,execute_fn=execute);assert good['trace'][0]['status']=='ok'
    o,c=run('Hello',[call('create_assignment',title='Demo',deadline='2026-12-10'),reply('Done')]);assert not c and not o['pending']
check('Write confirmation and student scope',writes)
def clarify():
    o,c=run('Add my assignment',[call('create_assignment',title='Demo'),reply('When is it due?')]);assert not c and 'deadline' in o['answer']
check('Missing required arguments',clarify)
print('All 10 Phase 4 regression scenarios passed (mock model and MCP).')

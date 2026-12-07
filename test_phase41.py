"""Regression tests: mock model and MCP, no access to real student records."""
import unittest
from student_agent import run_agent, confirm_write
I={'type':'integer'}; S={'type':'string'}; N={'anyOf':[I,{'type':'null'}]}
def tool(name, fields=None, required=(), student=True):
    return {'name':name,'inputSchema':{'type':'object','properties':{**({'student_id':I} if student else {}),**(fields or {})},'required':(['student_id'] if student else [])+list(required)}}
TOOLS=[tool('get_student_profile'),tool('get_academic_gpa',{'semester':N}),tool('get_semester_grades',{'semester':N}),tool('list_subjects',{'query':S},student=False),tool('check_attendance',{'subject_id':I},['subject_id']),tool('required_attendance',{'subject_id':I,'target_percentage':{'type':'number'}},['subject_id']),tool('create_assignment',{'title':S,'deadline':S},['title','deadline']),tool('list_assignments',{'status':S}),tool('list_upcoming_assignments'),tool('record_marks',{'subject_id':I,'score':{'type':'number'},'max_score':{'type':'number'},'semester':I},['subject_id','score','max_score','semester'])]
def call(n,**args):return {'role':'assistant','tool_calls':[{'function':{'name':n,'arguments':args}}]}
def reply(s):return {'role':'assistant','content':s}
class Tests(unittest.TestCase):
    def setUp(self):
        self.calls=[];self.model_calls=[]; self.subjects=[{'id':42,'name':'Artificial Intelligence'},{'id':17,'name':'Machine Learning'}];self.responses=[]; self.assignments=[];self.total=10
    def execute(self,n,a):
        self.calls.append((n,a.copy()))
        if n=='list_subjects':return self.subjects
        if n=='check_attendance':return {'total_classes':self.total,'attended_classes':8 if self.total else 0,'percentage':80 if self.total else 0}
        if n=='required_attendance':return {'total_classes':10,'current_percentage':80,'target_percentage':a['target_percentage'],'message':'Attend the next 10 classes consecutively.'}
        if n=='get_academic_gpa':return {'semester':a.get('semester'),'cgpa':None if a.get('semester') else 8.91,'sgpa':9,'semesters':[{'semester':7,'sgpa':9}]}
        if n=='get_semester_grades':return [{'subject_name':'Artificial Intelligence','semester':7,'grade':'A','grade_point':9,'credits':4,'subject_code':''}]
        if n=='get_student_profile':return {'full_name':'Demo','current_semester':7}
        if n=='create_assignment':self.assignments.append(a);return {'success':True,'assignment_id':1}
        if n=='list_assignments':return self.assignments
        return []
    def chat(self,m,h,t):self.model_calls.append(t);return self.responses.pop(0) if self.responses else reply('No data')
    def run_prompt(self,p,history=()):return run_agent(p,history,18,discover_fn=lambda:TOOLS,execute_fn=self.execute,chat_fn=self.chat)
    def test_greeting(self):
        self.responses=[call('get_student_profile')];r=self.run_prompt('Hello! How are you?');self.assertIn('Hello',r['answer']);self.assertFalse(self.calls);self.assertFalse(self.model_calls)
    def test_general(self):
        self.responses=[reply('Binary search halves the range.')];r=self.run_prompt('Explain binary search');self.assertIn('halves',r['answer']);self.assertEqual(self.model_calls,[[]]);self.assertFalse(self.calls)
    def test_general_attendance(self):
        self.responses=[reply('Attendance is the proportion of classes attended.')];r=self.run_prompt('Explain attendance');self.assertFalse(self.calls);self.assertEqual(self.model_calls,[[]])
    def test_attendance_name(self):
        r=self.run_prompt('What is my attendance in Artificial Intelligence?');self.assertIn('80%',r['answer']);self.assertEqual(self.calls,[('list_subjects',{'query':''}),('check_attendance',{'subject_id':42,'student_id':18})]);self.assertEqual(r['trace'][1]['selection'],'verified attendance route')
    def test_missing_attendance(self):
        self.total=0;r=self.run_prompt('What is my attendance in AI?');self.assertIn('not yet available',r['answer']);self.assertNotIn('0%',r['answer'])
    def test_missing_subject(self):
        r=self.run_prompt('What is my attendance in Quantum Computing?');self.assertIn('No matching subject',r['answer']);self.assertEqual(len(self.calls),1)
    def test_ambiguous(self):
        self.subjects.append({'id':43,'name':'Applied Informatics'});r=self.run_prompt('What is my attendance in AI?');self.assertIn('Which subject',r['answer']);self.assertEqual(len(self.calls),1)
    def test_subject_clarification(self):
        p='What is my attendance?';r=self.run_prompt(p);self.assertIn('Which subject',r['answer']);self.assertFalse(self.calls);r=self.run_prompt('Artificial Intelligence',[{'role':'user','content':p},{'role':'assistant','content':r['answer']}]);self.assertIn('80%',r['answer'])
    def test_required(self):
        r=self.run_prompt('How many classes do I need to reach 90% attendance in AI?');self.assertEqual(self.calls[-1][1]['target_percentage'],90);self.assertIn('90',r['answer'])
    def test_gpa(self):
        self.responses=[call('get_academic_gpa',semester=7,student_id=999)];r=self.run_prompt('What is my CGPA?');self.assertIn('8.91',r['answer']);self.assertEqual(self.calls,[('get_academic_gpa',{'student_id':18})]);self.assertEqual(r['trace'][0]['selection'],'model')
    def test_sgpa(self):
        self.responses=[call('get_academic_gpa',semester=6)];r=self.run_prompt('What is my SGPA for semester 7?');self.assertIn('9.00',r['answer']);self.assertEqual(self.calls[-1][1]['semester'],7)
    def test_wrong_tool(self):
        self.responses=[call('get_student_profile'),reply('10')];r=self.run_prompt('What is my CGPA?');self.assertEqual(self.calls,[('get_academic_gpa',{'student_id':18})]);self.assertIn('8.91',r['answer']);self.assertEqual(r['trace'][-1]['selection'],'read-only fallback')
    def test_grades(self):
        self.responses=[call('get_semester_grades',semester=7)];r=self.run_prompt('Which subjects contributed to that CGPA?');self.assertIn('Artificial Intelligence',r['answer']);self.assertNotIn('Subject code',r['answer']);self.assertNotIn('semester',self.calls[-1][1])
    def test_confirmed_write(self):
        self.responses=[call('create_assignment',title='Demo',deadline='2026-12-10')];r=self.run_prompt('Create an assignment titled Demo due 2026-12-10');self.assertTrue(r['pending']);self.assertFalse(self.assignments);bad=confirm_write(r['pending'],19,discover_fn=lambda:TOOLS,execute_fn=self.execute);self.assertFalse(self.assignments);self.assertEqual(bad['trace'][0]['status'],'error');good=confirm_write(r['pending'],18,discover_fn=lambda:TOOLS,execute_fn=self.execute);self.assertEqual(len(self.assignments),1);self.assertEqual(good['trace'][0]['status'],'ok');self.responses=[call('list_assignments')];r=self.run_prompt('Show all my assignments');self.assertIn('Demo',r['answer'])
    def test_unverified_write_subject(self):
        self.responses=[call('record_marks',subject_id=99,score=90,max_score=100,semester=7),reply('Saved')];r=self.run_prompt('Record marks in Artificial Intelligence 90 out of 100 semester 7');self.assertFalse(r['pending']);self.assertFalse(self.calls)
    def test_read_never_writes(self):
        self.responses=[call('create_assignment',title='Fake',deadline='2026-12-10'),reply('Saved')];r=self.run_prompt('Show my upcoming assignments');self.assertFalse(r['pending']);self.assertFalse(self.assignments)
    def test_attendance_followup(self):
        p='What is my attendance in AI?';r=self.run_prompt(p);self.calls.clear();r=self.run_prompt('How many classes do I need to reach 90% attendance in that subject?',[{'role':'assistant','content':r['answer'],'trace':r['trace']}]);self.assertEqual(self.calls[-1][1]['subject_id'],42)
if __name__=='__main__':unittest.main(verbosity=2)

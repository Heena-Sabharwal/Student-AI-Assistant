"""Phase 4.2 regression tests; no live model or real records touched."""
import unittest
from unittest.mock import patch, Mock
from test_phase41 import Tests, TOOLS, call, reply
from student_agent import run_agent, confirm_write, model_chat

class Phase42(unittest.TestCase):
    def setUp(self):
        self.calls=[]; self.model_calls=[]; self.rows=[]; self.subjects=[{'id':18,'name':'AI Testing b671b5a0'},{'id':19,'name':'Generative AI'}]
    def execute(self,n,a):
        self.calls.append((n,a.copy()))
        if n=='list_subjects':return self.subjects
        if n=='get_student_profile':return {'full_name':'Synthetic Student','institution':'Demo University','current_semester':7,'current_year':4}
        if n=='create_assignment':self.rows.append({'id':27,**a});return {'success':True,'assignment_id':27}
        if n=='list_assignments':return self.rows
        if n=='get_academic_gpa':return {'cgpa':8.91,'semester':None}
        raise AssertionError(n)
    def model(self,m,h,t):
        self.model_calls.append((h,t));raise TimeoutError('Read timed out (read timeout=180)')
    def run_prompt(self,p,history=(),model=None):
        return run_agent(p,history,18,discover_fn=lambda:TOOLS,execute_fn=self.execute,chat_fn=model or self.model)
    def test_assignment_without_inference(self):
        r=self.run_prompt('Create an assignment titled Final Project due on 2026-12-10.')
        self.assertEqual(r['pending']['arguments'],{'student_id':18,'title':'Final Project','deadline':'2026-12-10'})
        self.assertFalse(self.model_calls);self.assertFalse(self.calls)
        r=confirm_write(r['pending'],18,discover_fn=lambda:TOOLS,execute_fn=self.execute)
        self.assertIn('Saved and verified',r['answer']);self.assertEqual([n for n,a in self.calls],['create_assignment','list_assignments']);self.assertEqual(len(self.rows),1)
    def test_invalid_date(self):
        r=self.run_prompt('Create an assignment titled Demo due on 2026-02-30.')
        self.assertIn('not a valid calendar date',r['answer']);self.assertIsNone(r['pending']);self.assertFalse(self.model_calls)
    def test_missing_assignment_fields_and_followup(self):
        r=self.run_prompt('Add an assignment.');self.assertIsNone(r['pending']);self.assertFalse(self.model_calls)
        r=self.run_prompt('Title: Report; deadline: 2026-12-10',[{'role':'assistant','content':r['answer']}]);self.assertEqual(r['pending']['arguments']['title'],'Report');self.assertFalse(self.model_calls)
    def test_no_ai_test_alias(self):
        for p in ['What is my attendance in AI?','What is my attendance in Artificial Intelligence?']:
            r=self.run_prompt(p);self.assertIn('No matching subject',r['answer'])
        self.assertEqual([n for n,a in self.calls],['list_subjects','list_subjects']);self.assertFalse(self.model_calls)
    def test_profile_specific(self):
        r=self.run_prompt('What is my current semester?',model=lambda *a:call('get_student_profile'))
        self.assertEqual(r['answer'],'You are currently in **Semester 7**.')
    def test_read_fallback_on_timeout(self):
        r=self.run_prompt('What is my CGPA?');self.assertIn('8.91',r['answer']);self.assertEqual(r['trace'][0]['component'],'model');self.assertEqual(r['trace'][-1]['selection'],'read-only fallback')
    def test_friendly_timeout(self):
        r=self.run_prompt('Explain binary search');self.assertIn('too long',r['answer']);self.assertNotIn('180',r['answer']);self.assertTrue(r['trace'])
    def test_missing_marks(self):
        r=self.run_prompt('Add my marks.');self.assertIn('maximum score',r['answer']);self.assertFalse(self.calls);self.assertFalse(self.model_calls)
    def test_write_scope(self):
        def bad(m,h,t):
            self.model_calls.append((h,t));return call('create_assignment',title='Fake',deadline='2026-12-10')
        r=self.run_prompt('Record marks in Generative AI 90 out of 100 semester 7',model=bad)
        self.assertIsNone(r['pending']);self.assertFalse(self.calls)
        self.assertEqual({x['function']['name'] for x in self.model_calls[0][1]},{'record_marks','list_subjects'})
    def test_readback_failure_no_retry(self):
        r=self.run_prompt('Create an assignment titled Demo due 2026-12-10');pending=r['pending']
        def fail(n,a):
            if n=='list_assignments':raise RuntimeError('read failure')
            return self.execute(n,a)
        r=confirm_write(pending,18,discover_fn=lambda:TOOLS,execute_fn=fail)
        self.assertIn('read-back verification failed',r['answer']);self.assertEqual(len(self.rows),1);self.assertEqual(r['trace'][-1]['status'],'error')
    def test_model_budget(self):
        response=Mock(ok=True);response.json.return_value={'message':reply('ok')}
        with patch('requests.post',return_value=response) as post:
            model_chat('llama3.2:3b',[],[{'type':'function'}]);cfg=post.call_args.kwargs['json'];self.assertEqual(cfg['options']['num_ctx'],4096);self.assertEqual(cfg['options']['num_predict'],256);self.assertEqual(cfg['keep_alive'],'30m')
            model_chat('llama3.2:3b',[],[]);self.assertEqual(post.call_args.kwargs['json']['options']['num_predict'],512)

if __name__=='__main__':unittest.main(verbosity=2)

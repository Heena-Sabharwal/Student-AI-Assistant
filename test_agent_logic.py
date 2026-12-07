"""Offline logic tests with fake Ollama and MCP responses; no real database writes."""
from student_agent import run_agent, confirm_write


def tool(name, properties, required):
    return {'name': name, 'description': name, 'inputSchema': {'type': 'object', 'properties': properties, 'required': required}}


integer = {'type': 'integer'}
string = {'type': 'string'}
tools = [tool('get_academic_gpa', {'student_id': integer}, ['student_id']),
         tool('create_assignment', {'student_id': integer, 'title': string, 'deadline': string}, ['student_id','title','deadline']),
         tool('list_upcoming_assignments', {'student_id': integer}, ['student_id'])]


def call(name, args):
    return {'role': 'assistant', 'tool_calls': [{'function': {'name': name, 'arguments': args}}]}


def simulate(responses):
    calls = []
    def chat(model, messages, offered):
        assert all('student_id' not in t['function']['parameters']['properties'] for t in offered)
        return responses.pop(0)
    def exec_tool(name, args):
        calls.append((name, args))
        if name == 'get_academic_gpa':
            return {'cgpa': 8.91}
        if name == 'list_upcoming_assignments':
            return []
        return {'success': True, 'assignment_id': 1}
    return calls, chat, exec_tool


def run(responses):
    calls, chat, exec_tool = simulate(responses)
    output = run_agent('test', [], 18, discover_fn=lambda: tools, execute_fn=exec_tool, chat_fn=chat)
    return output, calls, exec_tool


out, calls, _ = run([call('get_academic_gpa', {'student_id': 999}), {'role':'assistant','content':'Recorded CGPA is 8.91'}])
assert calls == [('get_academic_gpa', {'student_id':18})] and out['trace'][0]['result']['cgpa'] == 8.91
out, calls, _ = run([{'role':'assistant','content':'Hello'}])
assert not calls and out['answer'] == 'Hello'
out, calls, _ = run([call('list_upcoming_assignments', {}), {'role':'assistant','content':''}])
assert out['answer'] == 'No matching records were found.'
out, calls, exec_tool = run([call('create_assignment', {'title':'Demo', 'deadline':'2026-12-10'})])
assert not calls and out['pending'] is not None
confirmed = confirm_write(out['pending'], 18, discover_fn=lambda:tools, execute_fn=exec_tool)
assert len(calls) == 1 and confirmed['trace'][0]['status'] == 'ok'
out, calls, _ = run([call('create_assignment', {'title':'Demo'}), {'role':'assistant','content':'Please provide a deadline.'}])
assert not calls and out['pending'] is None and out['trace'][0]['status'] == 'error'
out, calls, _ = run([call('not_a_tool', {}), {'role':'assistant','content':'Done'}])
assert not calls and out['trace'][0]['status'] == 'error'
print('PASS: 6 mock scenarios — GPA, student binding, greeting, empty records, confirmed writes, missing arguments and unknown tools.')

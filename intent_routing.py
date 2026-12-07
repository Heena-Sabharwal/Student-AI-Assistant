"""High-confidence routing and subject resolution. No database access here."""
import re
import unicodedata
from academic_guardrails import academic_intent, academic_personal


def normalized(s):
    return ' '.join(re.findall(r'\w+', unicodedata.normalize('NFKC', str(s)).casefold()))


def greeting(prompt):
    p=normalized(prompt)
    return bool(re.fullmatch(r'(?:(?:hi|hello|hey|good morning|good afternoon|good evening)(?: there)?(?: how are you(?: doing)?)?|how are you(?: doing)?|thanks|thank you|good night)',p))


def explicit_write(prompt):
    p=normalized(prompt)
    return bool(re.match(r'(?:(?:please|can you|could you|would you|i want to|i need to) )*(?:add|record|mark|create|save|schedule|update|complete|edit|change|set|log)\b',p)) and not bool(re.match(r'(?:mark|record) (?:percentage|calculation)\b',p))


def subject_reference(prompt, history=()):
    # Only reuse a previous reference on an explicit attendance follow-up.
    m=re.search(r'\bsubject\s*(?:id\s*[:#]?\s*|#\s*)?(\d+)\b',prompt,re.I)
    if m: return int(m.group(1)), ''
    m=re.search(r'\b(?:in|for|of)\s+(?:the\s+)?(.+?)(?:\s+(?:today|this semester|to reach|at least|with a target)\b|[?!.,]|$)',prompt,re.I)
    if m:
        q=m.group(1).strip(' "\'')
        q=re.sub(r'\s+(?:subject|course|class)$','',q,flags=re.I)
        if normalized(q) not in {'me','my','this','that','this subject','that subject','it','today','this semester','all subjects','all my subjects'}:
            return None,q
    # A bare subject supplied after the explicit clarification.
    if history and history[-1].get('role')=='assistant' and history[-1].get('content','').startswith('Which subject should I check'):
        if len(prompt.split()) <= 8: return None,prompt.strip(' ?!.')
    if re.search(r'\b(?:that subject|this subject|it)\b',prompt,re.I):
        for item in reversed(history[-4:]):
            for e in reversed(item.get('trace', [])):
                if e.get('tool') in {'check_attendance','required_attendance'} and e.get('status')=='ok':
                    return e.get('arguments',{}).get('subject_id'),''
    return None,''


def attendance_request(prompt, history=()):
    p=normalized(prompt)
    if explicit_write(prompt): return None
    clarification=bool(history and history[-1].get('role')=='assistant' and history[-1].get('content','').startswith('Which subject should I check') and len(prompt.split())<=8)
    if not clarification and not (re.search(r'\battendance\b',p) and re.search(r'\b(my|me|i|check|show|in|for|classes|reach)\b',p)):
        return None
    if re.match(r'^(?:explain|define|what is the formula|how (?:is|does) attendance)\b',p) and not re.search(r'\b(my|me|i)\b',p): return None
    sid,q=subject_reference(prompt,history)
    target=re.search(r'(\d+(?:\.\d+)?)\s*(?:%|percent)',prompt,re.I)
    required=bool(re.search(r'\b(reach|required|needed|need|target|how many classes)\b',p))
    if clarification:
        # Carry the earlier target and mode through the clarification.
        for item in reversed(history[:-1]):
            if item.get('role')=='user':
                old=attendance_request(item.get('content',''))
                if old:
                    return (old[0],sid,q,old[3])
                break
    return ('required_attendance' if required else 'check_attendance',sid,q,float(target.group(1)) if target else 75.0)


def match_subject(rows, sid, query):
    valid=[r for r in rows if isinstance(r,dict) and isinstance(r.get('id'),int) and isinstance(r.get('name'),str)]
    if sid is not None: return [r for r in valid if r['id']==sid]
    q=normalized(query)
    if not q: return []
    exact=[r for r in valid if normalized(r['name'])==q]
    if exact: return exact
    acronym=[r for r in valid if ''.join(w[0] for w in normalized(r['name']).split())==q and len(q)>=2]
    # Never automatically bind a partial label to an unrelated test subject.
    return acronym


def read_intent(prompt, history=()):
    if explicit_write(prompt): return None
    intent=academic_intent(prompt,history)
    if intent: return intent
    p=normalized(prompt)
    personal=bool(re.search(r'\b(my|me|mine|i|show|list|check)\b',p))
    if not personal: return None
    sem=re.search(r'\b(?:semester|sem) (\d+)\b',p)
    semester=int(sem.group(1)) if sem else None
    if re.search(r'\b(?:my name|my institution|my college|my university|my current year|my student profile)\b',p): return ('get_student_profile',{})
    if re.search(r'\b(?:grades|letter grades)\b',p): return ('get_semester_grades',{'semester':semester})
    if re.search(r'\b(?:marks|scores)\b',p) and not re.search(r'\b(?:average|percentage)\b',p): return ('view_marks',{'semester':semester})
    if re.search(r'\b(?:marks|scores)\b',p) and re.search(r'\b(?:average|percentage)\b',p): return ('calculate_average_percentage',{'semester':semester})
    if re.search(r'\btimetable\b',p): return ('get_timetable',{'semester':semester})
    return None

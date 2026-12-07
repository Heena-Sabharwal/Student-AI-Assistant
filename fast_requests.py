"""Conservative fast paths for explicit requests. No database or LLM access."""
import re
from datetime import date
from intent_routing import normalized, explicit_write


def write_kind(prompt):
    if not explicit_write(prompt):
        return None
    p=normalized(prompt)
    if re.search(r'\bassignments?\b',p):
        return 'update_assignment_status' if re.search(r'\b(?:complete|update|mark|change|edit|set)\b',p.split('assignment',1)[0]) else 'create_assignment' if re.search(r'\b(?:create|add)\b',p.split('assignment',1)[0]) else None
    if re.search(r'\b(?:marks|scores)\b',p): return 'record_marks'
    if re.search(r'\battendance\b',p): return 'mark_attendance'
    if re.search(r'\b(?:study session|study schedule)\b',p):
        return 'update_study_session' if re.match(r'^(?:please )?(?:update|complete|mark|change)\b',p) else 'schedule_study_session'
    if re.search(r'\bnotes?\b',p): return 'save_note'
    return None


def assignment_request(prompt, history=()):
    """Return (recognized, arguments, clarification). Never guess a date/title."""
    p=prompt.strip()
    if history and history[-1].get('role')=='assistant' and str(history[-1].get('content','')).startswith('To create an assignment, please use:'):
        # Allow a structured reply, not arbitrary conversational text.
        if re.match(r'^title\s*:',p,re.I):
            p='Create an assignment titled '+re.sub(r'^title\s*:\s*','',p,flags=re.I)
            p=re.sub(r';\s*(?:deadline|due date)\s*:\s*',' due ',p,flags=re.I)
    if write_kind(p)!='create_assignment': return False,None,None
    help_text='To create an assignment, please use: Create an assignment titled [title] due YYYY-MM-DD. Nothing has been saved.'
    # Exact supported syntax, optional quoted title, optional "on", final punctuation.
    m=re.fullmatch(r'(?:(?:please|can you|could you|would you|i want to|i need to)\s+)*(?:create|add)\s+(?:an?\s+|my\s+)?assignment\s+(?:titled|called|named)\s+(.+?)\s+(?:due(?:\s+on)?|with\s+(?:a\s+)?deadline(?:\s+of|\s+on)?)\s+(\d{4}-\d{2}-\d{2})[.!?]?\s*',p,re.I)
    if not m: return True,None,help_text
    title=m.group(1).strip()
    if len(title)>=2 and title[0]==title[-1] and title[0] in '\"\'': title=title[1:-1].strip()
    # Do not treat a negation or multiple actions as a title.
    if not title or len(title)>250 or re.search(r'\b(?:and then|and (?:create|add|delete|update)|do not|don.t)\b',title,re.I): return True,None,help_text
    try: date.fromisoformat(m.group(2))
    except ValueError: return True,None,'That deadline is not a valid calendar date. '+help_text
    return True,{'title':title,'deadline':m.group(2)},None

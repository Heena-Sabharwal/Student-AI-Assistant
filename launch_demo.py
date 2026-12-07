"""Launch the project's existing synthetic database and live dashboard."""
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
db = root / 'demo_phase42.db'
env = dict(os.environ, STUDENT_AI_DB_PATH=str(db))
if not db.exists():
    subprocess.run([sys.executable, 'create_demo_db.py'], cwd=root, env=env, check=True)
if not db.is_file():
    raise SystemExit('Demo generator did not create demo_phase42.db')
with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as conn:
    students = conn.execute('SELECT id FROM students ORDER BY id').fetchall()
if len(students) != 1:
    raise SystemExit('Expected exactly one demo student; inspect the demo database before launching.')
app = root / 'app.py'
source = app.read_text(encoding='utf-8')
# Keep app.py unchanged on disk; execute it with the demo ID through a wrapper.
pattern = r'(?m)^([ \t]*ACTIVE_STUDENT_ID\s*=\s*)\d+\b'
updated, count = re.subn(pattern, lambda m: m.group(1) + str(students[0][0]), source)
if count != 1:
    raise SystemExit('Could not locate the numeric ACTIVE_STUDENT_ID in app.py; configure it manually.')
wrapper = root / '_demo_app.py'
if wrapper.exists():
    raise SystemExit('_demo_app.py already exists; remove it after checking its contents.')
wrapper.write_text(updated, encoding='utf-8')
try:
    subprocess.run([sys.executable, '-m', 'streamlit', 'run', str(wrapper), '--server.address', '0.0.0.0', '--server.port', '8501'], cwd=root, env=env, check=True)
finally:
    wrapper.unlink(missing_ok=True)

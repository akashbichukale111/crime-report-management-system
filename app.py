import os, random, functools, sqlite3, datetime as dt, pymysql
from flask import Flask, request, jsonify, g, send_from_directory
from werkzeug.security import generate_password_hash as gh, check_password_hash as ch
from werkzeug.utils import secure_filename
from itsdangerous import URLSafeTimedSerializer, BadSignature

B = os.path.dirname(os.path.abspath(__file__))
USE_SQLITE = bool(os.getenv('VERCEL') and not os.getenv('DB_HOST'))
UP = os.path.join('/tmp' if os.getenv('VERCEL') else B, 'uploads'); os.makedirs(UP, exist_ok=True)
SQLITE_DB = os.path.join('/tmp', 'crms.db')
app = Flask(__name__, static_folder=os.path.join(B, 'static'), static_url_path='')
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
app.json.default = lambda o: o.isoformat() if hasattr(o, 'isoformat') else str(o)
SER = URLSafeTimedSerializer(os.getenv('SECRET', 'crms-dev-secret-change-me'))
CFG = dict(host=os.getenv('DB_HOST', '127.0.0.1'), user=os.getenv('DB_USER', 'root'), password=os.getenv('DB_PASS', ''),
           charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor, autocommit=True)
ST = ['Submitted', 'Verified', 'Under Investigation', 'Action Taken', 'Closed']
ALL = ST + ['Rejected']

def q(sql, a=(), one=False, db='crms'):
    if USE_SQLITE:
        s = sql.replace("DATE_FORMAT(created_at,'%%Y-%%m')", "strftime('%Y-%m',created_at)").replace('DATE(c.incident_at)', 'date(c.incident_at)').replace('%s', '?')
        args = tuple(x.isoformat(sep=' ') if isinstance(x, dt.datetime) else x for x in a)
        c = sqlite3.connect(SQLITE_DB)
        c.row_factory = sqlite3.Row
        try:
            k = c.execute(s, args)
            if s.lstrip().upper().startswith('SELECT'):
                rows = [dict(r) for r in k.fetchall()]
                return (rows[0] if rows else None) if one else rows
            c.commit()
            return k.lastrowid
        finally:
            c.close()
    c = pymysql.connect(database=db, **CFG)
    try:
        with c.cursor() as k:
            k.execute(sql, a)
            if sql.lstrip().upper().startswith('SELECT'):
                return k.fetchone() if one else k.fetchall()
            return k.lastrowid
    finally:
        c.close()

def tl(cid, status, note, by): q("INSERT INTO updates(complaint_id,status,note,by_name) VALUES(%s,%s,%s,%s)", (cid, status, note, by))
def log(action, who=None): q("INSERT INTO logs(actor,action) VALUES(%s,%s)", (who or g.u['name'], action))

def auth(*roles):
    def d(f):
        @functools.wraps(f)
        def w(*a, **k):
            try: uid = SER.loads(request.headers.get('Authorization', '')[7:], max_age=172800)
            except BadSignature: return jsonify(error='Session expired. Please sign in again.'), 401
            u = q("SELECT id,name,email,role,active FROM users WHERE id=%s", (uid,), one=True)
            if not u: return jsonify(error='Unauthorized'), 401
            if not u.get('active', 1): return jsonify(error='Account is deactivated. Contact an administrator.'), 403
            if roles and u['role'] not in roles: return jsonify(error='Your role cannot do this'), 403
            g.u = u
            return f(*a, **k)
        return w
    return d

def session(uid):
    u = q("SELECT id,name,email,role,badge,station FROM users WHERE id=%s", (uid,), one=True)
    return jsonify(token=SER.dumps(uid), user=u)

@app.get('/')
def index(): return send_from_directory(app.static_folder, 'index.html')
@app.get('/uploads/<path:f>')
def uploads(f): return send_from_directory(UP, f)

@app.post('/api/signup')
def signup():
    d = request.json or {}
    n, e, p = (str(d.get(k, '')).strip() for k in ('name', 'email', 'password'))
    if len(n) < 2 or '@' not in e or len(p) < 8: return jsonify(error='Enter a name, a valid email and a password of 8+ characters'), 400
    if q("SELECT id FROM users WHERE email=%s", (e.lower(),), one=True): return jsonify(error='This email is already registered'), 409
    uid = q("INSERT INTO users(name,email,pw,role) VALUES(%s,%s,%s,'citizen')", (n, e.lower(), gh(p)))
    log('Citizen registered', n)
    return session(uid)

@app.post('/api/login')
def login():
    d = request.json or {}
    u = q("SELECT * FROM users WHERE email=%s", (str(d.get('email', '')).lower().strip(),), one=True)
    if not u or not ch(u['pw'], str(d.get('password', ''))): return jsonify(error='Incorrect email or password'), 401
    if not u.get('active', 1): return jsonify(error='Account is deactivated. Contact an administrator.'), 403
    log('Signed in', u['name'])
    return session(u['id'])

@app.get('/api/public/stats')
def pstats():
    return jsonify(total=q("SELECT COUNT(*) n FROM complaints", one=True)['n'],
                   closed=q("SELECT COUNT(*) n FROM complaints WHERE status='Closed'", one=True)['n'],
                   officers=q("SELECT COUNT(*) n FROM users WHERE role='officer'", one=True)['n'],
                   cities=q("SELECT COUNT(DISTINCT city) n FROM complaints", one=True)['n'])

@app.get('/api/track/<cid>')
def track(cid):
    c = q("SELECT c.id,c.cid,c.crime_type,c.status,c.location,c.city,c.created_at,u.name officer FROM complaints c "
          "LEFT JOIN users u ON u.id=c.assigned_to WHERE c.cid=%s", (cid.upper().strip(),), one=True)
    if not c: return jsonify(error='No complaint found with that ID'), 404
    c['updates'] = q("SELECT status,note,by_name,created_at FROM updates WHERE complaint_id=%s ORDER BY id", (c.pop('id'),))
    return jsonify(c)

@app.get('/api/complaints')
@auth()
def lst():
    a = request.args; w = ['1=1']; p = []
    if g.u['role'] == 'citizen': w.append('c.citizen_id=%s'); p.append(g.u['id'])
    if a.get('mine'): w.append('c.assigned_to=%s'); p.append(g.u['id'])
    if a.get('q'): w.append('(c.cid LIKE %s OR c.description LIKE %s OR u.name LIKE %s)'); p += [f"%{a['q']}%"] * 3
    if a.get('category'): w.append('c.crime_type=%s'); p.append(a['category'])
    if a.get('status'): w.append('c.status=%s'); p.append(a['status'])
    if a.get('from'): w.append('DATE(c.incident_at)>=%s'); p.append(a['from'])
    if a.get('to'): w.append('DATE(c.incident_at)<=%s'); p.append(a['to'])
    if a.get('location'): w.append('(c.location LIKE %s OR c.city LIKE %s)'); p += [f"%{a['location']}%"] * 2
    lim = min(int(a.get('limit', 500)), 1000)
    return jsonify(q("SELECT c.*,o.name officer,u.name citizen_name FROM complaints c JOIN users u ON u.id=c.citizen_id LEFT JOIN users o ON o.id=c.assigned_to WHERE "
                     + ' AND '.join(w) + f" ORDER BY (c.priority='urgent' AND c.status NOT IN ('Closed','Rejected')) DESC, c.created_at DESC LIMIT {lim}", p))

@app.post('/api/complaints')
@auth()
def create():
    f = request.form
    if any(not f.get(k, '').strip() for k in ('crime_type', 'incident_at', 'location', 'city', 'description')):
        return jsonify(error='Please complete all required fields'), 400
    ev = None; fl = request.files.get('evidence')
    if fl and fl.filename:
        ev = f"{int(dt.datetime.now().timestamp())}_{secure_filename(fl.filename)}"; fl.save(os.path.join(UP, ev))
    ps = (f.get('police_station') or '').strip() or None
    i = q("INSERT INTO complaints(citizen_id,crime_type,incident_at,location,city,police_station,description,evidence,priority) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
          (g.u['id'], f['crime_type'], f['incident_at'].replace('T', ' '), f['location'].strip(), f['city'].strip(), ps, f['description'].strip(), ev,
           'urgent' if f.get('urgent') else 'normal'))
    cid = f"CRMS-{dt.date.today().year}-{1000 + i}"
    q("UPDATE complaints SET cid=%s WHERE id=%s", (cid, i))
    tl(i, 'Submitted', 'Complaint registered. Awaiting verification by an officer.', g.u['name'])
    log(f'Filed complaint {cid}')
    return jsonify(cid=cid, crime_type=f['crime_type'], location=f['location'].strip(), city=f['city'].strip(),
                   police_station=ps, incident_at=f['incident_at'], citizen_name=g.u['name'],
                   created_at=dt.datetime.now().isoformat()), 201

@app.get('/api/complaints/<cid>')
@auth()
def one(cid):
    c = q("SELECT c.*,o.name officer,u.name citizen_name FROM complaints c LEFT JOIN users o ON o.id=c.assigned_to "
          "JOIN users u ON u.id=c.citizen_id WHERE c.cid=%s", (cid,), one=True)
    if not c or (g.u['role'] == 'citizen' and c['citizen_id'] != g.u['id']): return jsonify(error='Not found'), 404
    c['updates'] = q("SELECT status,note,by_name,created_at FROM updates WHERE complaint_id=%s ORDER BY id", (c['id'],))
    return jsonify(c)

@app.put('/api/complaints/<cid>')
@auth('officer', 'admin')
def upd(cid):
    d = request.json or {}; adm = g.u['role'] == 'admin'
    c = q("SELECT * FROM complaints WHERE cid=%s", (cid,), one=True)
    if not c: return jsonify(error='Not found'), 404
    if not adm and c['assigned_to'] not in (None, g.u['id']): return jsonify(error='This case is assigned to another officer'), 403
    s, p, note = [], [], (d.get('note') or '').strip()
    if d.get('status') in ALL: s.append('status=%s'); p.append(d['status'])
    if 'priority' in d: s.append('priority=%s'); p.append('urgent' if d['priority'] else 'normal')
    if adm:
        for k in ('crime_type', 'location', 'city', 'description'):
            if d.get(k): s.append(f'{k}=%s'); p.append(d[k])
        if 'assigned_to' in d and d['assigned_to'] != c['assigned_to']:
            o = q("SELECT name FROM users WHERE id=%s AND role='officer'", (d['assigned_to'],), one=True) if d['assigned_to'] else None
            s.append('assigned_to=%s'); p.append(d['assigned_to'] if o else None)
            tl(c['id'], d.get('status') or c['status'], f"Assigned to {o['name']}" if o else 'Unassigned', g.u['name'])
    if d.get('status') in ALL and (d['status'] != c['status'] or note):
        tl(c['id'], d['status'], note or f"Status changed to {d['status']}", g.u['name'])
    elif note: tl(c['id'], c['status'], note, g.u['name'])
    if s: q(f"UPDATE complaints SET {','.join(s)} WHERE id=%s", p + [c['id']])
    log(f'Updated {cid}')
    return jsonify(ok=True)

@app.delete('/api/complaints/<cid>')
@auth('admin')
def rm(cid):
    q("DELETE FROM complaints WHERE cid=%s", (cid,)); log(f'Deleted record {cid}')
    return jsonify(ok=True)

@app.get('/api/officers')
@auth('officer', 'admin')
def officers(): return jsonify(q("SELECT id,name,badge,station,rank_name FROM users WHERE role='officer' ORDER BY name"))

@app.get('/api/users')
@auth('admin')
def users():
    return jsonify(q("SELECT id,name,email,role,badge,station,rank_name,active,created_at FROM users WHERE role=%s ORDER BY id DESC", (request.args.get('role', 'citizen'),)))

@app.patch('/api/users/<int:uid>/toggle')
@auth('admin')
def toggle_user(uid):
    if uid == g.u['id']: return jsonify(error='You cannot deactivate your own account'), 400
    u = q("SELECT id,name,active FROM users WHERE id=%s", (uid,), one=True)
    if not u: return jsonify(error='User not found'), 404
    nxt = 0 if u['active'] else 1
    q("UPDATE users SET active=%s WHERE id=%s", (nxt, uid))
    log(f"{'Activated' if nxt else 'Deactivated'} user {u['name']}")
    return jsonify(active=bool(nxt))

@app.post('/api/users')
@auth('admin')
def mkofficer():
    d = request.json or {}
    if any(not str(d.get(k, '')).strip() for k in ('name', 'email', 'password', 'badge', 'station', 'rank')) or len(d['password']) < 8:
        return jsonify(error='All fields are required; password needs 8+ characters'), 400
    if q("SELECT id FROM users WHERE email=%s", (d['email'].lower(),), one=True): return jsonify(error='Email already in use'), 409
    q("INSERT INTO users(name,email,pw,role,badge,station,rank_name) VALUES(%s,%s,%s,'officer',%s,%s,%s)",
      (d['name'], d['email'].lower(), gh(d['password']), d['badge'], d['station'], d['rank']))
    log(f"Created officer {d['name']}")
    return jsonify(ok=True), 201

@app.delete('/api/users/<int:uid>')
@auth('admin')
def rmuser(uid):
    if uid == g.u['id']: return jsonify(error='You cannot delete your own account'), 400
    if q("SELECT id FROM complaints WHERE citizen_id=%s LIMIT 1", (uid,), one=True): return jsonify(error='This user has filed complaints and cannot be removed'), 409
    q("DELETE FROM users WHERE id=%s", (uid,)); log(f'Deleted user #{uid}')
    return jsonify(ok=True)

@app.get('/api/logs')
@auth('admin')
def logs(): return jsonify(q("SELECT * FROM logs ORDER BY id DESC LIMIT 200"))

@app.get('/api/analytics')
@auth()
def ana():
    w, p = ('WHERE citizen_id=%s', [g.u['id']]) if g.u['role'] == 'citizen' else ('', [])
    cat = q(f"SELECT crime_type k,COUNT(*) n FROM complaints {w} GROUP BY crime_type ORDER BY n DESC", p)
    st = q(f"SELECT status k,COUNT(*) n FROM complaints {w} GROUP BY status", p)
    mon = q(f"SELECT DATE_FORMAT(created_at,'%%Y-%%m') k,COUNT(*) n FROM complaints {w} GROUP BY k ORDER BY k", p)
    m = {x['k']: x['n'] for x in st}
    urg = q(f"SELECT COUNT(*) n FROM complaints {w + ' AND' if w else 'WHERE'} priority='urgent' AND status NOT IN ('Closed','Rejected')", p, one=True)['n']
    return jsonify(category=cat, status=st, monthly=mon, total=sum(m.values()), pending=m.get('Submitted', 0) + m.get('Verified', 0),
                   investigating=m.get('Under Investigation', 0) + m.get('Action Taken', 0), closed=m.get('Closed', 0), urgent=urg)

# ---------- seed ----------
DESC = {'Theft': 'Mobile phone snatched near the market by two men on a motorbike.',
        'Cybercrime': 'Phishing link clicked; Rs 48,000 debited from my bank account within minutes.',
        'Assault': 'Verbally and physically attacked outside a tea stall after a parking dispute.',
        'Fraud': 'Paid advance for a rental flat; the landlord vanished and the number is switched off.',
        'Missing Person': 'Elderly relative left home for a morning walk and has not returned.',
        'Vandalism': 'Parked car windows smashed overnight in the society parking lot.',
        'Domestic Violence': 'Repeated physical and verbal abuse reported at residence; immediate protection requested.',
        'Other': 'Suspicious abandoned vehicle parked outside the residential gate for three days.'}
CITIES = [('Mumbai', ['Andheri West', 'Bandra', 'Dadar', 'Colaba']), ('Pune', ['Kothrud', 'Hinjewadi', 'Shivajinagar']),
          ('Delhi', ['Connaught Place', 'Saket', 'Dwarka']), ('Bengaluru', ['Koramangala', 'Whitefield']),
          ('Hyderabad', ['Banjara Hills', 'Gachibowli']), ('Chennai', ['T. Nagar', 'Adyar']), ('Satara', ['Phaltan', 'Karad'])]

def seed():
    random.seed(7)
    ins = lambda n, e, pw, r, b=None, s=None, k=None: q("INSERT INTO users(name,email,pw,role,badge,station,rank_name) VALUES(%s,%s,%s,%s,%s,%s,%s)", (n, e, gh(pw), r, b, s, k))
    ins('Aarav Deshmukh', 'citizen@crms.in', 'Citizen@123', 'citizen')
    ins('Sneha Kulkarni', 'sneha@crms.in', 'Citizen@123', 'citizen'); ins('Rohan Mehta', 'rohan@crms.in', 'Citizen@123', 'citizen')
    ins('Priya Nair', 'priya@crms.in', 'Citizen@123', 'citizen')
    ins('Commissioner Vikram Rao', 'admin@crms.in', 'Admin@123', 'admin')
    offs = [ins('Insp. Rajesh Patil', 'officer@crms.in', 'Officer@123', 'officer', 'MH-2041', 'Andheri Police Station, Mumbai', 'Inspector'),
            ins('SI Meera Joshi', 'meera@crms.in', 'Officer@123', 'officer', 'MH-3310', 'Kothrud Police Station, Pune', 'Sub-Inspector'),
            ins('Insp. Arjun Singh', 'arjun@crms.in', 'Officer@123', 'officer', 'DL-1187', 'Saket Police Station, Delhi', 'Inspector'),
            ins('ACP Kavita Reddy', 'kavita@crms.in', 'Officer@123', 'officer', 'KA-0932', 'Koramangala Police Station, Bengaluru', 'ACP')]
    cits = [1, 2, 3, 4]
    notes = ['Complaint registered. Awaiting verification by an officer.', 'Identity and details verified with the complainant.',
             'Investigation started. Statements and CCTV being collected.', 'Suspect identified; action initiated as per law.', 'Case closed. Final report filed.']
    for _ in range(36):
        t = random.choice(list(DESC)); city, ar = random.choice(CITIES)
        stt = random.choices(ALL, [3, 3, 5, 3, 5, 1])[0]
        when = dt.datetime.now() - dt.timedelta(days=random.randint(0, 175), hours=random.randint(0, 23))
        off = random.choice(offs) if stt != 'Submitted' else None
        i = q("INSERT INTO complaints(citizen_id,assigned_to,crime_type,incident_at,location,city,description,status,priority,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
              (random.choice(cits), off, t, when - dt.timedelta(hours=5), random.choice(ar), city, DESC[t], stt,
               'urgent' if t in ('Assault', 'Missing Person') and random.random() < .6 else 'normal', when))
        q("UPDATE complaints SET cid=%s WHERE id=%s", (f'CRMS-{when.year}-{1000 + i}', i))
        upto = ALL.index(stt) if stt != 'Rejected' else 1
        for k in range(upto + 1):
            q("INSERT INTO updates(complaint_id,status,note,by_name,created_at) VALUES(%s,%s,%s,%s,%s)", (i, ST[k], notes[k], 'System' if k == 0 else 'Station Officer', when + dt.timedelta(days=k * 2)))
        if stt == 'Rejected': q("INSERT INTO updates(complaint_id,status,note,by_name,created_at) VALUES(%s,'Rejected','Insufficient details; complaint rejected after verification.','Station Officer',%s)", (i, when + dt.timedelta(days=3)))
    for a in ['System initialised with demo data', 'Admin signed in', 'Officer account created: MH-2041']: q("INSERT INTO logs(actor,action) VALUES('system',%s)", (a,))

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  pw TEXT NOT NULL, role TEXT DEFAULT 'citizen', badge TEXT, station TEXT, rank_name TEXT,
  active INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS complaints(
  id INTEGER PRIMARY KEY AUTOINCREMENT, cid TEXT UNIQUE, citizen_id INTEGER NOT NULL, assigned_to INTEGER,
  crime_type TEXT NOT NULL, incident_at TEXT NOT NULL, location TEXT NOT NULL, city TEXT NOT NULL,
  police_station TEXT, description TEXT NOT NULL, evidence TEXT,
  status TEXT DEFAULT 'Submitted', priority TEXT DEFAULT 'normal', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(citizen_id) REFERENCES users(id), FOREIGN KEY(assigned_to) REFERENCES users(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS updates(
  id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER NOT NULL, status TEXT, note TEXT, by_name TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(complaint_id) REFERENCES complaints(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT, action TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""

def init_db():
    if USE_SQLITE:
        c = sqlite3.connect(SQLITE_DB)
        c.executescript(SQLITE_SCHEMA)
        c.close()
    else:
        c = pymysql.connect(**CFG)
        with c.cursor() as k:
            for s in open(os.path.join(B, 'schema.sql'), encoding='utf8').read().split(';'):
                if s.strip(): k.execute(s)
        c.close()
    if not q("SELECT id FROM users LIMIT 1", one=True): seed(); print('Seeded demo data')

if USE_SQLITE:
    init_db()

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)

"""Internal staging service. Only a trusted gateway may assert principal."""
from contextlib import closing
import hashlib, hmac, json, re, sqlite3, uuid

def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()

def ident(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{32}',value):
        raise ValueError()
    return value

def create_app(path, token, run):
    if not re.fullmatch('[0-9a-f]{64}',token):
        raise ValueError("Provision a random 32-byte gateway key")
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS grants(user TEXT,project TEXT,PRIMARY KEY(user,project));
        CREATE TABLE IF NOT EXISTS files(project TEXT,id TEXT,bytes BLOB,PRIMARY KEY(project,id));
        CREATE TABLE IF NOT EXISTS jobs(user TEXT,project TEXT,id TEXT,digest TEXT,
            artifact TEXT UNIQUE,metadata BLOB,bytes BLOB,PRIMARY KEY(user,project,id));
        CREATE TABLE IF NOT EXISTS audit(time TEXT,user TEXT,project TEXT,action TEXT,target TEXT,status TEXT);
        """)

    def app(env,start):
        user=project=target=None
        action=env.get('PATH_INFO')
        mime='application/json'
        with closing(sqlite3.connect(path,timeout=65)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            try:
                if not hmac.compare_digest(env.get('HTTP_AUTHORIZATION','').encode(),('Bearer '+token).encode()):
                    raise PermissionError()
                if env['REQUEST_METHOD']!='POST' or action not in ('/files','/jobs','/metadata','/download','/viewer'):
                    raise ValueError()
                size=int(env['CONTENT_LENGTH'])
                if not 0<size<=(32*1024**2 if action=='/files' else 65536):
                    raise ValueError()
                raw=env['wsgi.input'].read(size)
                if len(raw)!=size: raise ValueError()
                q=({'principal':env['HTTP_X_PRINCIPAL'],'project_id':env['HTTP_X_PROJECT']}
                   if action=='/files' else json.loads(raw))
                if not isinstance(q['principal'],str) or not 0<len(q['principal'])<=254:
                    raise ValueError()
                user=q['principal']
                project=ident((q['job'] if action=='/jobs' else q)['project_id'])
                if not db.execute('SELECT 1 FROM grants WHERE user=? AND project=?',(user,project)).fetchone():
                    raise PermissionError()
                if action=='/files':
                    target=uuid.uuid4().hex
                    db.execute('INSERT INTO files VALUES(?,?,?)',(project,target,raw))
                    body=encode({'file_id':target})
                elif action=='/jobs':
                    j=q['job']
                    target=ident(j['request_id'])
                    file=ident(j['file_id'])
                    key=(user,project,target)
                    digest=hashlib.sha256(encode(q)).hexdigest()
                    prior=db.execute('SELECT digest,artifact FROM jobs WHERE user=? AND project=? AND id=?',key).fetchone()
                    if prior:
                        if prior[0]!=digest:raise ValueError()
                        artifact=prior[1]
                    else:
                        row=db.execute('SELECT bytes FROM files WHERE project=? AND id=?',(project,file)).fetchone()
                        if not row:raise PermissionError()
                        meta,data=run(q['operation'],row[0],j['options'])
                        artifact=uuid.uuid4().hex
                        db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',(*key,digest,artifact,encode(meta),data))
                    body=encode(dict(principal=user,project_id=project,file_id=file,request_id=target,
                                     operation=q['operation'],artifact_id=artifact))
                else:
                    target=ident(q['artifact_id'])
                    row=db.execute('SELECT metadata,bytes FROM jobs WHERE user=? AND project=? AND artifact=?',
                                   (user,project,target)).fetchone()
                    if not row:raise PermissionError()
                    body=row[0]
                    if action=='/viewer':
                        if set(q)!={'principal','project_id','artifact_id'}:raise ValueError()
                        meta=json.loads(row[0]);data=row[1]
                        if (meta.get('extension')!='.json' or meta.get('scale')!='CALIBRATED_CANDIDATE'
                            or meta.get('approval')!='NOT_APPROVED' or not isinstance(data,bytes)
                            or not 0<len(data)<=1024*1024
                            or hashlib.sha256(data).hexdigest()!=meta.get('output_sha256')):
                            raise ValueError()
                        model=json.loads(data)
                        provenance=model.get('provenance',{})
                        if (provenance.get('approval')!='NOT_APPROVED' or provenance.get('systems_design_allowed') is not False
                            or provenance.get('scale_status')!='CALIBRATED_CANDIDATE'
                            or provenance.get('source_sha256')!=meta.get('source_sha256')
                            or provenance.get('dxf_sha256')!=meta.get('dxf_sha256')):
                            raise ValueError()
                        body=encode(dict(principal=user,project_id=project,artifact_id=target,model=model))
                        if len(body)>1024*1024:raise ValueError()
                    if action=='/download' and row[1] is not None:
                        mime='application/octet-stream'
                        body=row[1]
                status='200 OK'
            except Exception as exc:
                db.rollback()
                status='403 Forbidden' if isinstance(exc,PermissionError) else '400 Bad Request'
                body=b'{"error":"unavailable"}'
            db.execute("INSERT INTO audit VALUES(datetime('now'),?,?,?,?,?)",
                       (user,project,action if action in ('/files','/jobs','/metadata','/download','/viewer') else '?',target,status))
        start(status,[('Content-Type',mime),('Cache-Control','no-store')])
        return [body]
    return app

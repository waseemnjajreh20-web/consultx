import hashlib,json,os,secrets,sqlite3,subprocess,tempfile,threading
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from wsgiref.simple_server import make_server
import fitz,ezdxf
from worker import run
from service import create_app

with tempfile.TemporaryDirectory() as tmp:
    dbpath=Path(tmp)/'store'
    token=secrets.token_hex(32)
    app=create_app(dbpath,token,run)
    a,b='a'*32,'b'*32
    with sqlite3.connect(dbpath) as db:
        db.executemany('INSERT INTO grants VALUES(?,?)',[('alice',a),('bob',b)])
    server=make_server('127.0.0.1',0,app)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    url='http://127.0.0.1:'+str(server.server_port)
    def post(path,data,user='alice',project=a,key=token,expected=200):
        headers={'Authorization':'Bearer '+key,'X-Principal':user,'X-Project':project}
        if isinstance(data,dict):data=json.dumps(dict(data,principal=user,project_id=project)).encode()
        try:
            with urlopen(Request(url+path,data,headers),timeout=70) as res:
                assert expected==res.status
                return json.load(res) if res.headers.get_content_type()=='application/json' else res.read()
        except HTTPError as e:
            assert e.code==expected
    with fitz.open() as doc:
        doc.new_page().draw_line((20,20),(100,20))
        pdf=doc.tobytes()
    post('/files',pdf,key='',expected=403)
    post('/files',pdf,user='bob',expected=403)
    file=post('/files',pdf)['file_id']
    def call(op,file,options):
        job=dict(project_id=a,file_id=file,request_id=secrets.token_hex(16),options=options)
        script="""
        import {cadAccess} from '../cloudflare-mcp/src/cad-access.mjs';
        import assert from 'node:assert/strict';
        import gateway from './gateway.mjs';
        const BACKEND={fetch:(url,r)=>fetch(process.env.URL+new URL(url).pathname,r)};
        const service={fetch:(url,r)=>gateway.fetch(new Request(url,r),
          {RELEASE_CHANNEL:'staging',BACKEND,GATEWAY_KEY:process.env.KEY})};
        const send=user=>cadAccess({RELEASE_CHANNEL:'staging',CAD_SERVICE:service},
          {auth:{scope:['mcp:drawings']},props:{email:user}});
        const [op,j]=JSON.parse(process.env.JOB);
        const result=await send('alice')(op,j);
        assert.ok(result.artifact_id);
        assert.deepEqual(await send('alice')(op,j),result);
        assert.ok((await send('alice')(op,{...j,options:{changed:true}})).error);
        assert.ok((await send('bob')(op,{...j,project_id:'b'.repeat(32)})).error);
        console.log(result.artifact_id);
        """
        artifact=subprocess.check_output(['node','--input-type=module','-e',script],
             env=dict(os.environ,URL=url,KEY=token,JOB=json.dumps([op,job])),text=True).strip()
        ref={'artifact_id':artifact}
        post('/download',ref,'bob',b,expected=403)
        meta=post('/metadata',ref)
        assert meta['approval']=='NOT_APPROVED'
        data=post('/download',ref)
        if isinstance(data,bytes):assert hashlib.sha256(data).hexdigest()==meta['output_sha256']
        return ref,meta,data
    assert call('pdf_inventory',file,{'page':1})[1]['vectors']==1
    with fitz.open(stream=call('pdf_note',file,dict(page=1,note='Review'))[2],filetype='pdf') as doc:
        assert list(doc[0].annots())
    _,meta,dxf=call('pdf_to_dxf',file,{'page':1})
    assert meta['scale']=='UNSCALED'
    drawing=post('/files',dxf)['file_id']
    call('dxf_inspect',drawing,{})
    def line(data):
        p=Path(tmp)/'review.dxf'
        p.write_bytes(data)
        return ezdxf.readfile(p).modelspace().query('LINE')[0]
    ref,_,edited=call('dxf_edit_line',drawing,dict(handle=line(dxf).dxf.handle,endpoint=[42,60,0]))
    assert tuple(line(edited).dxf.end)==(42,60,0)
    with db:
        assert db.execute('SELECT count(*) FROM jobs').fetchone()[0]==5
        db.execute('DELETE FROM grants WHERE user=?',('alice',))
    post('/download',ref,expected=403)
    server.shutdown()
    server.server_close()
    db.close()
    with sqlite3.connect(dbpath) as reopened:
        counts=dict(reopened.execute('SELECT status,count(*) FROM audit GROUP BY status'))
        assert counts=={'200 OK':22,'400 Bad Request':5,'403 Forbidden':13},counts
        print('PASS',counts)

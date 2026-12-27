"""Isolated browser smoke test. Uses a temporary DB, public model weights and synthetic text."""
import os, subprocess, sys, tempfile, time, secrets, socket, re
from pathlib import Path
import httpx
import importlib.util
import shutil
import threading
import uvicorn

root = Path(__file__).resolve().parents[1]
def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]

def wait_for(url):
    for _ in range(60):
        try:
            if httpx.get(url,trust_env=False).is_success: return
        except httpx.HTTPError: pass
        time.sleep(.5)
    raise RuntimeError('Server unavailable: '+url)

def test(page,base):
    post = page.request.post
    account = post(base+'/api/auth/register',data=dict(full_name='Browser Tester', email='smoke@example.com', password='Aa1!'+secrets.token_hex(10)))
    assert account.status==201, account.status
    token = account.json()['access_token']
    document = ('The main dataset used for question answering evaluation is SQuAD v1.1. '
                'SQuAD v1.1 contains 10,570 questions from 48 Wikipedia articles. '
                'The model used for answer extraction is BERT.')
    doc = post(base+'/api/documents/text',headers={'Authorization':'Bearer '+token},data={'title':'Sample','text':document})
    assert doc.status==201,doc.status
    page.goto(base)
    page.evaluate("(token)=>localStorage.setItem('evidenceqa_token', token)",token)
    page.goto(base+'/ask')
    page.set_default_timeout(45000)
    page.get_by_label(re.compile('Browser AI')).first.check()
    page.get_by_text('Browser AI',exact=True).first.wait_for()
    print('PASS Browser AI indicator',flush=True)
    questions = [
      ('Which dataset is used for question answering evaluation?', 'squad v1.1'),
      ('How many questions are in SQuAD v1.1?', '10,570'),
      ('How many Wikipedia articles are included?', '48'),
      ('Which model is used for answer extraction?', 'bert')]
    failures=[]
    for q,expected in questions:
        print('Testing',q,flush=True)
        page.locator('#question-input').fill(q)
        button=page.get_by_role('button',name='Ask Question',exact=True)
        with page.expect_response(lambda r:'/import-ai-results' in r.url and r.request.method=='POST',timeout=195000) as event:
            button.click()
        assert event.value.ok,event.value.status
        row=event.value.json()
        answer=row['best_answer']['answer_text']
        print('QA',q,repr(answer),row['verification']['label'],flush=True)
        if answer.strip().casefold() != expected.casefold():
            failures.append("Wrong answer: "+q)
        if row['verification']['label'] != 'SUPPORTED':
            failures.append("Unverified answer: "+q+" | "+row['verification']['claim_text'])
        page.get_by_text('Browser AI · MobileBERT',exact=True).first.wait_for()
        if q==questions[0][0]: first=row
    page.goto(base+'/history?selected='+str(first['question_id']))
    page.get_by_text(re.compile('Extracted Answer .*confidence')).first.wait_for()
    page.reload()
    page.get_by_text(re.compile('Extracted Answer .*confidence')).first.wait_for()
    assert first['best_answer']['answer_text'] in page.locator('body').inner_text()
    detail=page.request.get(base+'/api/qa/history/'+str(first['question_id']),headers={'Authorization':'Bearer '+token}).json()
    assert detail['mode_used']=='browser' and detail['verification']['label']==first['verification']['label']
    print('PASS history after reload',flush=True)
    page.goto(base+'/verification')
    page.get_by_label(re.compile('Browser AI')).first.check()
    for claim,expected in [('The main dataset used is SQuAD v1.1.','SUPPORTED'),
                           ('The main dataset used is ImageNet.','CONTRADICTED'),
                           ('SQuAD v1.1 was evaluated using an RTX 4090.','INSUFFICIENT_EVIDENCE'),
                           ('Penguins inhabit Antarctica.','NO_EVIDENCE_RETRIEVED')]:
        page.locator('textarea').first.fill(claim)
        results=[]
        def record(r):
            if r.url.endswith('/verification/claim') and r.request.method=='POST': results.append(r)
        page.on('response',record)
        with page.expect_response(lambda r:r.url.endswith('/verification/claim') and r.request.method=='POST'):
            page.get_by_role('button',name='Verify Claim',exact=True).click()
        page.get_by_role('button',name='Verify Claim',exact=True).wait_for(timeout=195000)
        page.remove_listener('response',record)
        result=results[-1].json()
        label=result.get('verification_status')
        print('CLAIM',claim,label,flush=True)
        if label!=expected: failures.append(claim)
    if failures: print("Review:", failures, flush=True)
    assert not failures, failures


def run_isolated(folder):
    # Start the backend in this child, never a Windows venv redirector subprocess.
    # When the child exits, all SQLite and native extension handles close together.
    driver = Path(folder, "driver")
    if driver.is_dir():
        sys.path.insert(0, str(driver))
    from playwright.sync_api import sync_playwright
    port,ui=free_port(),free_port()
    while ui==port: ui=free_port()
    api=f'http://127.0.0.1:{port}'
    base=f'http://127.0.0.1:{ui}'
    env=dict(os.environ,DATABASE_URL='sqlite:///'+Path(folder,'test.db').as_posix(),
             UPLOAD_DIR=str(Path(folder,'uploads')),JWT_SECRET_KEY=secrets.token_hex(32),
             EVIDENCEQA_BACKEND=api,VITE_API_BASE_URL='',CLOUD_AI_BASE_URL='',CLOUD_AI_API_KEY='')
    os.environ.update(env)
    sys.path.insert(0, str(root / 'backend'))
    server = uvicorn.Server(uvicorn.Config("app.main:app",host="127.0.0.1",port=port,access_log=False))
    thread = threading.Thread(target=server.run,daemon=True)
    frontend = None
    thread.start()
    try:
        wait_for(api+'/api/health')
        frontend=subprocess.Popen(['node','node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',str(ui),'--strictPort'],cwd=root/'frontend',env=env)
        wait_for(base+'/api/health')
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='msedge' if sys.platform=='win32' else None)
            page=browser.new_page()
            page.on('pageerror',lambda e:print('Browser error',str(e)[:180]))
            page.on('response',lambda r:print('HTTP',r.status,r.url.split('?')[0][:110]) if r.status>=400 else None)
            test(page,base)
            browser.close()
    finally:
        server.should_exit = True
        if frontend and frontend.poll() is None:
            frontend.terminate()
            try:
                frontend.wait(timeout=10)
            except subprocess.TimeoutExpired:
                frontend.kill()
                frontend.wait()
        thread.join(timeout=10)
        if thread.is_alive():
            raise RuntimeError("Backend did not stop cleanly")


def run_parent():
    folder = tempfile.mkdtemp(prefix="evidenceqa_smoke_")
    try:
        if sys.platform == "win32" and importlib.util.find_spec("playwright") is None:
            subprocess.run([sys.executable, "-m", "pip", "install", "--target",
                            str(Path(folder, "driver")), "playwright>=1.49,<2"], check=True)
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--child", folder])
    finally:
        for attempt in range(6):
            try:
                shutil.rmtree(folder)
                break
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.2 * (attempt+1))
    if result.returncode == 0:
        print("Results: all checks passed. Temporary files removed.")
    return result.returncode


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        run_isolated(sys.argv[2])
    else:
        sys.exit(run_parent())

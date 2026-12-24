import pathlib,tempfile,runpy,os
Store=runpy.run_path('store.py')['Store']
with tempfile.TemporaryDirectory() as d:
 os.chdir(d);s=Store()
 i=s.insert('An unusual bluebird')
 s.db.execute("update turns set response='a blue bird' where id=?",(i,));s.db.commit()
 s.manage(dict(action='branch',id=i,project='Nature'));assert s.current==2 and len(s.rows())==1
 s.manage(dict(action='update',key='pin',value=True));s.manage(dict(action='update',key='instructions',value='brief'))
 assert len(s.manage(dict(action='find',term='bluebird'))['hits'])==2
 s.manage(dict(action='new',project='New'));assert s.rows()==[]
 s.manage(dict(action='select',id=2));s.setting('theme','Dark');s.db.close()
 s=Store();assert s.current==2 and s.prefs['theme']=='Dark' and s.packet()['rooms'][0][5]=='brief'
 s.manage(dict(action='update',key='archive',value=True));assert s.packet()['rooms'][0][4]==1
 print('PASS project, branch, search, archive, instructions, pin, settings and restart')
# What the page sets is kept: every key it names is one the store accepts, and it is still there after the history is opened again.
import re
here=pathlib.Path(__file__).resolve().parent.parent;S=runpy.run_path(str(here/'store.py'));page=''.join(f.read_text() for f in [here/'studio.html',*here.glob('*.js')])
keys=sorted({*re.findall(r"setPref\('([\w.]+)'",page),*re.findall(r"[dD]ropdown\('[^']*','([\w.]+)'",page)});assert len(keys)>15 and 'hub.context' in keys,keys
assert not [k for k in keys if k not in S['PREFS']],[k for k in keys if k not in S['PREFS']]
with tempfile.TemporaryDirectory() as d:
 os.chdir(d);s=S['Store']();[s.manage(dict(action='pref',key=k,value='16384')) for k in keys];s.db.close();s=S['Store']();assert {k:s.prefs.get(k) for k in keys}==dict.fromkeys(keys,'16384');s.db.close();os.chdir('/')
print('PASS every preference of the page is kept')

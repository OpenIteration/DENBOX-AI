// DENBOX CompControl: the panel “Computer use” above the message box. It shows and asks; agent.py, gate.py and control.py decide what is done.
const comp={on:false,data:null,at:'',model:'',app:'',task:'',run:0,result:null,error:'',hear:'',words:'',perms:null,ran:''}
const compBox=()=>$('comp'),compLive=()=>agentUI.live?.guided?agentUI.live:null
const handsAsk=(op,args={})=>new Promise((ok,no)=>{let id=dev.next++;dev.waiting.set(id,[ok,no]);post('hands',{op,id,args})})
const compWhy=()=>{let r=comp.data?.route;return!comp.data?'':comp.data.no||(r?.why||'')}
// One word for what happens now, from what the app says and never from the model.
function compState(){
 let v=compLive();if(!v)return comp.hear?'Listening':comp.result?({done:comp.result.met==='yes'?'Completed':'Ended',stopped:'Stopped',failed:'Failed',interrupted:'Interrupted'}[comp.result.state]||'Ended'):'Ready'
 if(v.paused)return'Paused';if(v.waiting)return'Reviewing';let s=v.steps[v.steps.length-1];if(s?.state==='working')return['use_app','read_app','look','read_picture'].includes(s.name)?'Observing':'Acting'
 return/^Checking/.test(v.status)?'Verifying':/^(Loading|Waiting|Starting)/.test(v.status)?'Getting ready':'Planning'
}
async function compOpen(task){
 if(!comp.on){comp.on=true;if(!compLive())comp.result=null}
 if(task){comp.task=task;comp.chosen=false;comp.app=''}compDraw(true);$('comptask')?.focus();await compLoad()
}
function compToggle(){comp.on?compShut():compOpen()}
function compShut(){
 if(compLive())return message('The task is still running. Stop it first, or leave the panel open.')
 if(comp.hear)post('talk',{op:'stop'});comp.on=false;comp.hear='';compDraw(true);$('compButton').focus()
}
async function compLoad(){
 comp.at=compAt();try{comp.data=await askAgent('comp',{room:current,model:comp.model});comp.error=''}catch(e){comp.error=e.message}
 if(!comp.on)return;if(!comp.app)compGuess();compDraw(true)
 if(!compLive())handsAsk('status').then(v=>{comp.perms=v;if(comp.on&&!compLive())compDraw()},()=>{})
}
// Another chat or another model of the app: what the panel says about them is asked for again.
const compAt=()=>JSON.stringify([current,hubState?.active?.key,hubState?.route])
function compSync(){if(comp.on&&!compLive()&&!comp.testing&&!submitting&&comp.at!==compAt())compLoad()}
// The app that the task names, if there is one. It is only filled in: the person sees it and can choose another one.
function compGuess(){
 let t=' '+comp.task.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ')+' ',hit=(comp.data?.apps||[]).filter(a=>t.includes(' '+a.name.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()+' ')).sort((a,b)=>b.name.length-a.name.length)[0]
 if(hit&&!comp.chosen)comp.app=hit.bundle
}
const compReady=()=>!!(comp.task.trim()&&comp.app&&comp.data&&!compWhy()&&!busy&&!submitting&&comp.perms?.access!==false)
async function compStart(){
 if(!compReady())return;let a=comp.data.apps.find(a=>a.bundle===comp.app);if(!a)return
 comp.error='';comp.result=null;submitting=true;composer();compDraw(true)
 try{agentTake(await askAgent('start',{task:comp.task.trim(),mode:'Computer',app:{bundle:a.bundle},model:comp.model,shown:comp.data.route.key,room:current}));comp.ran=comp.task;comp.run=agentUI.live?.id||0;comp.model='';if(typeof routeShow==='function')routeShow()}   // the choice for one task is used up
 catch(e){hubRefresh().catch(()=>{});await compLoad();comp.error=e.message}   // with what is true now: the next press of Start uses what the panel shows then
 finally{submitting=false;composer();compDraw(true);compBox().querySelector('.compacts button:not(:disabled)')?.focus({preventScroll:true})}
}
async function compDone(id,met){
 let r=await agentTry('run',{run:id});if(!r)return;r.met=met;comp.result=r;let good=r.state==='done'&&met==='yes';comp.task=good?'':comp.ran;if(comp.on){let had=compBox().contains(document.activeElement);compDraw(true);if(had)compBox().querySelector('.compresult')?.focus({preventScroll:true})}
 announceText(({done:good?'The task is finished.':'The task has ended.',stopped:'The task was stopped.',failed:'The task has failed.'}[r.state]||'The task has ended.')+' '+r.answer.split('\n')[0]);if(comp.on)compLoad()
}
// A model that has not been tried for this yet: the twelve small made-up tasks, on this Mac, only when asked.
async function compTry(key){
 comp.testing=key;compDraw(true);let says='';try{let v=await hubAsk('controls',{key,what:'commands'});says=v.notice||'';hubState=v;}catch(e){says=e.message}
 comp.testing='';announceText(says);await compLoad();if(!/^Passed/.test(says)){comp.error=says;compDraw(true)}
}
function compModels(e){
 let c=comp.data?.models||[],now=comp.data?.route?.key,usual=comp.data?.usual
 menu(e,[...c.map(m=>[m.why?'circle-help':comp.model===m.key?'check':'cpu',(m.key===usual?.key?'':'Only this task: ')+m.name+(m.why?' · '+(m.failed?'failed the test':'not tested'):''),()=>{if(m.why)return compTry(m.key);comp.model=m.key===usual?.key?'':m.key;compLoad()},false,m.key===now]),
  c.length?'-':false,['folder-cog','Models…',()=>settings('Model')]])
}
function compDictate(){if(comp.hear)return post('talk',{op:comp.hear==='hearing'?'done':'stop'});comp.error='';post('talk',{op:'dictate'})}
// Words from the microphone go into the task box, where they are read and corrected. They start nothing.
function compHeard(v){
 if(v.comp){comp.hear='';compOpen(v.comp.text||'');return true}
 if(v.compdraft!==undefined){comp.hear='';let t=v.compdraft.trim();if(t)comp.task=(comp.task.trim()?comp.task.trim()+' ':'')+t;compGuess();compDraw(true);$('comptask')?.focus();return true}
 if(v.to!=='comp')return false
 if(v.canwrite!==undefined){if(comp.data){comp.data.dictate=v.canwrite;compDraw(true)}return true}
 if(v.level!==undefined)return true
 if(v.partial!==undefined){comp.words=v.partial;let n=$('compwords');if(n)n.textContent=v.partial;return true}
 if(v.state==='starting')comp.words='';if(v.ended){comp.hear='';let why=typeof TALKEND!=='undefined'&&TALKEND[v.ended];if(why)comp.error=why}else if(v.missed)comp.error='I could not make that out. Please say it again.';else if(v.state)comp.hear=v.state
 compDraw(true);return true
}
function compTakeOver(){agentTry('takeover').then(()=>announceText('Paused. The window is yours.'))}
// whole: draw everything anew. Otherwise only the words change, so that nobody who types or listens is interrupted.
function compDraw(whole){
 let box=compBox(),v=compLive();$('compButton').setAttribute('aria-expanded',comp.on);$('compButton').classList.toggle('on',comp.on);box.hidden=!comp.on;if(!comp.on){box.replaceChildren();return}
 let shape=[!!v,v?.paused,comp.result?.id,comp.hear,comp.testing,comp.error,comp.app,comp.data&&JSON.stringify([comp.data.route,comp.data.no]),comp.perms?.access].join('|')
 if(whole||box.dataset.shape!==shape||!box.firstChild){box.dataset.shape=shape;compAll(box,v)}
 let s=compState(),w=box.querySelector('.compstate');if(w.textContent!==s){w.textContent=s;w.dataset.is=s}
 let log=box.querySelector('.complog');if(v&&log){let had=log.dataset.asked;liveInto(log,log);let ask=log.querySelector('.approval');if(ask&&had!==log.dataset.asked)log.scrollTop=ask.offsetTop-log.offsetTop-4}   // a question is read from its first line
 let g=box.querySelector('.compstart');if(g)g.disabled=!compReady()
}
function compAll(box,v){
 let back=document.activeElement?.closest?.('#comp')?[document.activeElement.id,document.activeElement.dataset.is]:null,log=v&&box.querySelector('.complog'),at=$('comptask')&&[$('comptask').selectionStart,$('comptask').selectionEnd]
 box.replaceChildren();let h=el(box,'div','','comphead');icon(h,'app-window');el(h,'b','DENBOX CompControl');let st=el(h,'span',compState(),'compstate');st.dataset.is=st.textContent;el(h,'span','','grow');let x=btn(h,'x','',compShut,'Close');x.id='compclose'
 let r=comp.data?.route,a=comp.data?.apps?.find(a=>a.bundle===comp.app)
 if(v){
  el(box,'p',v.task||comp.ran,'comptold');let f=el(box,'div','','compfacts');for(let [k,t] of [['Model',v.model],['App',v.app],['Works through',v.guard?.engine||'macOS Accessibility'],['Actions',v.guard?v.guard.used+' of at most '+v.guard.of:'']])if(t){let d=el(f,'span');el(d,'small',k);el(d,'span',t)}
  if(!log){log=document.createElement('div');log.className='complog'}box.append(log)
  if(v.paused)el(box,'p',(v.byhand?'Paused, because you used '+(v.guard?.where||'the window')+' yourself. ':'Paused. ')+'Nothing is done until you press Resume. Then the window is read again and DENBOX asks again.','compnote')
  let acts=el(box,'div','','row compacts');let s=btn(acts,'square','Stop',()=>agentTry('stop'));s.className='danger compstop';s.id='compstop';let p=btn(acts,v.paused?'play':'pause',v.paused?'Resume':'Pause',()=>agentTry('pause',{on:!v.paused}));p.id='comppause';if(!v.paused){let t=btn(acts,'hand','Take over',compTakeOver);t.id='comptake';t.title='Pauses, and brings the window to the front for you'}
 }else{
  if(comp.result)compResult(box)
  let t=el(box,'textarea');t.id='comptask';t.rows=2;t.maxLength=4000;t.value=comp.task;t.placeholder='What should be done? For example: Multiply 24 by 7 in Calculator';t.setAttribute('aria-label','Task for DENBOX CompControl')
  t.oninput=()=>{comp.task=t.value;let was=comp.app;compGuess();if(was!==comp.app){let s=$('compapp');if(s)s.value=comp.app}box.querySelector('.compstart').disabled=!compReady()}
  t.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();compStart()}}
  let pick=el(box,'div','','comppick');let l=el(pick,'label');el(l,'small','App');let s=el(l,'select');s.id='compapp';el(s,'option','Choose an app…').value='';for(let [on,name] of [[true,'Open now'],[false,'On this Mac']]){let g=document.createElement('optgroup');g.label=name;for(let a of comp.data?.apps||[])if(a.open===on)el(g,'option',a.name).value=a.bundle;if(g.children.length)s.append(g)}s.value=comp.app;s.onchange=()=>{comp.app=s.value;comp.chosen=!!s.value;compDraw()}
  let m=el(pick,'div','','compmodel');el(m,'small','Model');let b=btn(m,'cpu',r?.name||'No model yet',compModels);b.id='compmodel';b.title='Choose another model for this task';if(r?.name)el(m,'small',r.source==='once'?'only for this task':r.about||'the model of this app')
  if(comp.data?.no)el(box,'p',comp.data.no,'compnote')
  else if(r?.why){let n=el(box,'div','','compnote');el(n,'span',(r.name?r.name+': ':'')+r.why);if(r.key&&r.test)btn(n,'flask-conical',comp.testing===r.key?'Testing…':'Test it now',()=>compTry(r.key)).disabled=!!comp.testing;else if(!r.name)btn(n,'cpu','Models…',()=>settings('Model'))}
  if(comp.perms&&!comp.perms.access){let n=el(box,'div','','compnote');el(n,'span','macOS does not allow DENBOX Control yet. It is needed to read the window and press its buttons. Only you can allow it.');btn(n,'shield-check','Ask macOS',()=>handsAsk('ask',{what:'access'}).then(v=>{comp.perms=v;compDraw(true)},e=>{comp.error=e.message;compDraw(true)}));btn(n,'refresh-cw','Check again',compLoad)}
  if(comp.hear)el(box,'p',({starting:'Starting the microphone…',asking:'macOS is asking for microphone access.',listening:'The microphone is on. Say what should be done.',hearing:'Hearing you…',writing:'Writing down what you said…',mute:'The microphone is sending no sound.'})[comp.hear]||'The microphone is on.','compnote live').setAttribute('role','status'),el(box,'p',comp.words||'','compwords').id='compwords'
  let acts=el(box,'div','','row compacts'),g=btn(acts,'play','Start',compStart);g.className='primary compstart';g.id='compgo';g.disabled=!compReady();if(comp.data?.dictate){let d=btn(acts,comp.hear?'mic-off':'mic',comp.hear?comp.hear==='hearing'?'Done talking':'Stop listening':'Dictate',compDictate);d.id='compmic';d.setAttribute('aria-pressed',!!comp.hear)}
  let say=el(acts,'label','','compsay'),c=el(say,'input');c.type='checkbox';c.id='compsay';c.checked=prefs.compsay==='On';c.onchange=()=>setPref('compsay',c.checked?'On':'');el(say,'span','Say the result aloud')
  el(box,'p',a?'Start lets DENBOX read the windows of '+a.name+' for this task, on this Mac only. You see the plan first, and nothing is pressed or typed without your yes.':'You see the plan first, and nothing is pressed or typed without your yes. The window is read on this Mac only.','compsmall')
 }
 if(comp.error)el(box,'p',comp.error,'toolerror').setAttribute('role','alert')
 icons();if(back){let n=back[0]&&$(back[0]);if(n&&!n.disabled){n.focus({preventScroll:true});if(n.id==='comptask'&&at)n.setSelectionRange(...at)}}
}
function compResult(box){
 let r=comp.result,a=el(box,'section','','compresult');a.tabIndex=-1;a.setAttribute('aria-label','Result');let said=el(a,'div','','assistant');renderText(said,r.answer);agentReport(a,said,r.noted,r.state==='done')
 if(r.steps.length){let d=el(a,'details','','agentsteps');el(d,'summary',r.steps.length+(r.steps.length===1?' step':' steps'));agentSteps(d,r.steps,true)}
 let t=el(a,'div','','tools');btn(t,'volume-2','Read aloud',()=>post('voice',{text:r.answer.split('\n')[0]}));btn(t,'redo-2','Use this task again',()=>{comp.task=comp.ran;comp.result=null;compDraw(true);$('comptask').focus()});btn(t,'x','Clear',()=>{comp.result=null;compDraw(true);$('comptask').focus()})
}
$('comp').addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.isComposing&&!compLive()&&!document.getElementById('menu')){e.stopPropagation();compShut()}})

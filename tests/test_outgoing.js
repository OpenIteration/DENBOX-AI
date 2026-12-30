// The question before a cloud answer, on a made-up page: run with jsc outgoing.js tests/test_outgoing.js
let failed=0
const is=(name,a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b)){failed++;print('FAIL '+name+'\n got '+JSON.stringify(a)+'\n want '+JSON.stringify(b))}}
const E=name=>({name,hidden:false,disabled:false,value:'',textContent:'',style:{},children:[],on:{},append(...c){this.children.push(...c)},setAttribute(k,v){this[k]=v},focus(){focused=this},addEventListener(k,f){this.on[k]=f},close(){this.open=false}})
let focused,posts,q,notice=E('notice'),modal,current,rows=[[7,'old']],submitting,submitTimer,draftTimer,draftSave,staged,skill,edit
const el=(p,t,s='',c='')=>{let a=E(t);a.textContent=s;a.className=c;p.append(a);return a},icons=()=>{},composer=()=>{},drawAttach=()=>{},clearTimeout=()=>{},setTimeout=()=>1
const fill=t=>{q.value=t},setEditing=(id,t)=>{edit=id;if(id)q.value=t},pickSkill=n=>{skill=n},post=(action,v)=>posts.push({action,...v})
const modalStart=t=>{modal=E('dialog');modal.open=true;el(modal,'h2',t)}
const command=(n,l,f)=>{let a=el(modal,'button',l);a.onclick=()=>{if(a.disabled)return;modal.close();f();modal.on.close?.()};return a}
const all=(n,r=modal)=>[...(r.name===n?[r]:[]),...r.children.flatMap(c=>all(n,c))],button=t=>all('button').find(b=>b.textContent===t)
let given=[];const computeOnce=new Map(),computeChip=()=>{},computeBack=(v,room)=>{given.push([v??null,room]);if(v)computeOnce.set(room,v)}   // Compute: settings for one answer wait again in their chat
let saved=0   // the made-up box counts when it is asked to save its text again, as the page's own does
const ask=(o={},secrets=[],text='')=>{posts=[];saved=0;q=E('q');q.oninput=()=>saved++;q.value=text;current=1;submitting=true;staged=[{id:'f'}];skill='';edit=0
 cloudQuestion({cloudAsk:{mark:'m1',model:'made-up/model',provider:'Hugging Face',parts:[{title:'Your message',text:'<b>hello</b>'},{title:'Earlier messages',text:'You: before'}],left:['Pictures are not sent.'],secrets},keep:'hello',retryRoom:1,...o})}
// The common form of the questions, simplified: tests/test_questions.py asks the real one, in a real page.
const askedFacts=(p,facts)=>facts.forEach(f=>el(p,'span',f.join(': '))),askedText=(p,t)=>el(p,'pre',t),askedGate=(p,boxes,change)=>change(true)
ask();let said=JSON.stringify(modal)
is('names the model, the provider, every part and what stays',['made-up/model','Hugging Face','<b>hello</b>','You: before','Pictures are not sent.','Nothing has been sent yet'].map(t=>said.includes(t)),Array(6).fill(true))
is('the safe button has the focus',focused.textContent,'Cancel');is('the text waits in the box',[q.value,submitting,posts],['hello',false,[]])
button('Cancel').onclick();is('cancel says no and keeps text and files',[posts,q.value,staged.length],[[{action:'cloudNo',mark:'m1'}],'hello',1])
given=[];ask({retryCompute:{threads:4}});is('settings for this one answer wait again, in the chat they were made for',given,[[{threads:4},1]]);button('Send to the cloud').onclick();is('sent, they do not wait for the next message',[...computeOnce],[])
ask();modal.on.close();is('Escape and a click outside say no',posts,[{action:'cloudNo',mark:'m1'}])
ask();button('Send to the cloud').onclick();is('send says yes once and empties the box',[posts,q.value,staged,submitting],[[{action:'cloudYes',mark:'m1',secrets:[]}],'',[],true])
ask({},[{id:'a',kind:'password',where:'your message',hint:'8 characters'},{id:'b',kind:'GitHub token',where:'your files',hint:'40 characters'}])
let [a,b]=all('input'),go_=button('Send to the cloud');is('each secret is named and undecided',[all('label').map(l=>l.children[1].textContent),a.checked||b.checked||false,go_.disabled],[['Send the password in your message (8 characters)','Send the GitHub token in your files (40 characters)'],false,true])
a.checked=true;a.onchange();go_.onclick();is('one of two is not enough',[go_.disabled,posts],[true,[]]);b.checked=true;b.onchange();go_.onclick();is('both decided',posts,[{action:'cloudYes',mark:'m1',secrets:['a','b']}])
ask({retryEdit:7});is('an edit stays an edit',[edit,q.value],[7,'hello']);ask({skill:'Pirate'});is('the skill is kept',skill,'Pirate')
ask({},[],'newer words');button('Send to the cloud').onclick();is('words typed meanwhile are not lost, and are saved again',[q.value,saved],['newer words',1])
ask({keep:undefined},[],'a draft');button('Send to the cloud').onclick();is('trying again leaves the box alone',[q.value,staged.length],['a draft',1])
ask({cloudAsk:{mark:'m2',model:'llama3.2:latest',program:'Ollama',provider:'Ollama at 192.0.2.7:11434, which is not this Mac',parts:[{title:'Your message',text:'hello'}],left:['The connection is not encrypted.'],secrets:[]}});said=JSON.stringify(modal)
is('another computer is named, and not called the cloud',['Send this to another computer?','Model: llama3.2:latest','Program: Ollama at 192.0.2.7:11434, which is not this Mac','not encrypted'].map(t=>said.includes(t)).concat(/cloud/i.test(modal.children.map(c=>c.textContent).join())),[true,true,true,true,false])
button('Send to Ollama').onclick();is('and has its own button',posts,[{action:'cloudYes',mark:'m2',secrets:[]}])
print(failed?'FAIL cloud question':'PASS cloud question: text, provider, secrets, cancel, Escape and edits');if(failed)throw 1

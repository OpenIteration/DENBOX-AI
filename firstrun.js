// The first start: "Get started", and the line above the message box that leads from the press to the first answer.
// What is suggested, and why, comes from firstrun.py. Nobody is asked and nothing is downloaded before a button is pressed.
let firstKey=null,firstReady=null,firstLook='',firstPick=false
const firstNow=()=>{let f=hubState?.first;return f?{...f,...hubProgress[f.key]}:null}
// 1 download, 2 check of the files, 3 test answer; then the model answers. Paused, failed and interrupted keep the text in the message box and offer the way on.
function setupLook(v){
 let name=modelName(v),here=v.installed||v.imported,why=(v.message||v.error||'').replace(/[^.!?]$/,'$&.')
 if(v.state==='DOWNLOADING')return{id:'load',icon:'download',text:`${name}, step 1 of 3: `+progressText(v)+'. You can write your question now.',bar:v,pause:true}
 if(v.state==='VERIFYING')return{id:'check',icon:'loader',text:`${name}, step 2 of 3: checking that the files are complete and unchanged.`}
 if(v.state==='LOADING'||v.state==='SMOKE TEST'||v.state==='READY'||v.state==='INSTALLED'&&hubProgress[v.key])return{id:'test',icon:'loader',text:`${name}, step 3 of 3: loading it and trying a test answer on this Mac.`}
 if(v.state==='INSTALLED')return{id:'cut',icon:'pause',text:`${name} is on this Mac. Its test answer was interrupted.`,go:['check','Test now']}
 if(v.state==='PAUSED')return{id:'pause',icon:'pause',text:`${name}: the download is paused. What was received is kept.`,go:['resume','Go on']}
 if(v.state==='FAILED')return here?{id:'bad',icon:'triangle-alert',text:`${name} did not pass its test on this Mac. ${why} Your text stays here. Close other apps and try again, or choose a smaller model.`,go:['check','Try again']}
  :{id:'fail',icon:'triangle-alert',text:`${name} is not here yet. ${why}`,go:['resume','Try again']}
 return null
}
function setupBar(){
 let b=$('setupBar'),v=firstNow(),here=routeNow();if(!b)return
 if(v)firstKey=v.key
 else if(firstKey){if(hubState?.active?.key===firstKey)firstReady=modelName(hubState.active);firstKey=null}
 let s=v?setupLook(v):firstReady?{id:'ready',icon:'circle-check',text:firstReady+' is ready. It passed its test answer on this Mac and works without internet. '+(here&&here.source!=='app'?'In this chat '+here.name+' answers, '+here.about+'.':q.value.trim()?'Your question is in the message box: press Send.':'Write your first question.')}:null
 b.hidden=!s;if(!s){b.replaceChildren();firstLook='';return}
 let look=s.id+(v?.key||'');if(look!==firstLook){   // drawn anew only when something else is shown, so that a focused button stays
  let had=b.contains(document.activeElement);firstLook=look;b.replaceChildren();b.dataset.step=s.id;icon(b,s.icon);let t=el(b,'div');el(t,'span');if(s.bar)el(t,'progress').setAttribute('aria-label','Download progress')
  let r=el(b,'div','','row'),run=(op,first)=>{hubProgress[v.key]={key:v.key,state:first,done:0,total:v.size};setupBar();hubAsk(op,{key:v.key}).catch(e=>{hubProgress[v.key]={key:v.key,state:'FAILED',message:e.message}}).then(()=>hubRefresh())}
  if(s.go)btn(r,'refresh-cw',s.go[1],()=>run(s.go[0],s.go[0]==='check'?'LOADING':'DOWNLOADING')).className='primary'
  if(s.pause){btn(r,'pause','Pause',()=>hubAsk('pause',{key:v.key}));btn(r,'x','Cancel',()=>hubAsk('cancel',{key:v.key}))}
  if(['pause','bad','fail','cut'].includes(s.id))btn(r,'list','Choose another',()=>getStarted())
  if(s.id==='ready')btn(r,'x','',()=>{firstReady=null;setupBar();q.focus()},'Close')
  icons();announceText(s.text);if(!modal.open&&(had||s.id==='ready'))(r.querySelector('.primary')||q).focus()
 }
 b.querySelector('span').textContent=s.text;if(s.bar)updateTransferBar(b.querySelector('progress'),s.bar)
}
go.addEventListener('click',()=>{if(firstReady&&!q.value){firstReady=null;setupBar()}})   // the first question is on its way
// Progress that comes in while "Get started" waits for a folder: the files are fine, the rest is shown above the message box.
function firstProgress(v){if(firstPick&&v.state==='LOADING'){firstPick=false;setPref('setup.done','1');if(modal.open)modal.close();hubRefresh()}else setupBar()}
// A question was sent and no model can answer: help to get one, or the list if there are some.
function noModel(){hubState&&!hubState.active&&!hubState.trouble&&!hubState.installed.length?getStarted():settings('Model')}
function getStarted(){
 modalStart('Get started with DENBOX AI');firstPick=false
 el(modal,'p','DENBOX AI answers with an AI model that runs on this Mac. What do you want to use it for first?','muted')
 let mine=el(modal,'div','','firststart'),about=el(mine,'p','Looking at this Mac…','muted'),tabs=el(mine,'div','','purposes'),card=el(mine,'section','','linkcard perm'),own=el(mine,'section','','linkcard perm'),v=null,purpose='everyday',picked=null,tried=false
 tabs.setAttribute('role','group');tabs.setAttribute('aria-label','What for');card.setAttribute('aria-live','polite');card.id='firstcard'
 let open=()=>modal.open&&modal.contains(mine)
 const keys=e=>{   // Tab goes round the buttons of this dialog
  if(!modal.contains(mine)||e.key!=='Tab'||e.altKey||e.ctrlKey||e.metaKey)return
  let all=[...modal.querySelectorAll('button:enabled')].filter(b=>b.getClientRects().length),i=all.indexOf(document.activeElement);if(!all.length)return
  e.preventDefault();all[i<0?(e.shiftKey?all.length-1:0):(i+(e.shiftKey?-1:1)+all.length)%all.length].focus()}
 modal.addEventListener('keydown',keys);modal.addEventListener('close',()=>{modal.removeEventListener('keydown',keys);if(!modal.open&&modal.contains(mine))q.focus()},{once:true})
 const problem=(box,text)=>{let p=el(box,'p',text,'toolerror');p.setAttribute('role','alert');return p}
 const folder=box=>{let r=el(box,'div','','row'),b=btn(r,'folder-input','Choose a model folder…',async()=>{
   box.querySelector('.toolerror')?.remove();$('doctor')?.remove();firstPick=true;b.disabled=true;let s=el(box,'small','Checking the files on this Mac…')
   try{let r=await hubAsk('import',{first:true});if(!open())return hubRefresh();firstPick=false;if(r.doctor){doctorReport=r.doctor;drawDoctor(box,r.doctor,(op,args)=>hubAsk(op,args).then(x=>x?.notice&&message(x.notice)).catch(e=>message(e.message)));doctorShown()}}catch(e){firstPick=false;if(open())problem(box,e.message)}finally{b.disabled=false;s.remove()}});return b}
 const start=async(o,about,line)=>{
  let b=line.querySelector('button');tried=true;card.querySelector('.toolerror')?.remove();line.nextSibling.textContent=line.nextSibling.textContent.replace('Nothing has been asked or downloaded yet. ','');b.disabled=true;let s=el(card,'small','Asking huggingface.co for '+o.name+'…')
  try{let r=await hubAsk('download',{repo:o.repo,about,first:true})
   if(r.larger){if(!open())return;b.remove();problem(card,'The download is '+gb(r.larger)+', more than the '+gb(o.about)+' expected here. Nothing was downloaded yet.');btn(line,'download','Download '+gb(r.larger),()=>start(o,r.larger,line)).className='primary';icons();line.querySelector('button').focus();return}
   hubProgress[r.key]={key:r.key,state:'DOWNLOADING',done:0,total:r.size};setPref('setup.done','1');if(open())modal.close();await hubRefresh();q.focus()
  }catch(e){if(open()){problem(card,e.message+' Nothing was downloaded. You can also use a model folder from a disk, below.');b.disabled=false;b.focus()}else message(e.message)}finally{s.remove()}}
 const draw=()=>{
  for(let b of tabs.children)b.setAttribute('aria-pressed',b.dataset.purpose===purpose)
  card.replaceChildren();own.replaceChildren();let p=v.purposes.find(p=>p.id===purpose)
  if(purpose==='own'){
   own.hidden=true;let ready=v.installed.filter(m=>m.state==='READY')
   for(let m of ready){let r=el(card,'div','','row');el(r,'b',modelName(m));btn(r,'check','Use this model',async()=>{try{await hubAsk('use',{key:m.key});setPref('setup.done','1');modal.close();await hubRefresh();q.focus()}catch(e){problem(card,e.message)}})}
   el(card,'b','Use a model that is on this Mac or on a disk');el(card,'small','A folder with an MLX model, or a GGUF file (Llama, Qwen, Gemma and others). The files are checked, then a test answer is tried. They stay where they are, and no internet is needed.');folder(card).className='primary'
   el(card,'small','Do you use Ollama or LM Studio? Connect it in Preferences, Models, and one of its models can answer.');btn(el(card,'div','','row'),'plug','Open Preferences, Models',()=>{setPref('setup.done','1');settings('Model')})
  }else{
   own.hidden=false;let o=picked||p.options[0]
   el(card,'small',(o===p.options[0]?'Suggested for: ':'Your choice for: ')+p.label);el(card,'b',o.name);el(card,'span',o.why);el(card,'small',o.memory+' Download about '+gb(o.about)+'; '+gb(v.available)+' are free.');el(card,'small',o.tested)
   if(o.doubt)problem(card,o.doubt)
   let line=el(card,'div','','row')
   if(o.short)btn(line,'refresh-cw','Check the disk again',()=>load(true));else btn(line,'download','Download and set up',()=>start(o,o.about,line)).className='primary'
   el(card,'small',(tried?'':'Nothing has been asked or downloaded yet. ')+'This button asks huggingface.co for this model, downloads it and tries a test answer on this Mac. After that it works without internet.')
   el(card,'b','Or');for(let x of p.options)if(x!==o){let r=el(card,'div','','firstother'),t=el(r,'div');el(t,'span',x.name+' · about '+gb(x.about));el(t,'small',x.why+(x.doubt?' '+x.doubt:''));btn(r,'','Choose this one',()=>{picked=x;draw();card.querySelector('button').focus()},'Choose '+x.name)}
   el(own,'b','No internet, or a model on a disk');el(own,'small','Copy a model folder from another Mac, for example on a USB disk, and choose it here. Nothing is downloaded.');folder(own)
  }
  icons()}
 const load=async again=>{
  try{let r=await hubAsk('firstrun');if(!open())return;v=r;hubState=r}catch(e){if(open())problem(card,e.message);return}
  about.textContent=[v.chip||'This Mac',v.memory+' GB memory',gb(v.available)+' free storage'].join(' · ')
  if(!tabs.children.length)for(let p of v.purposes){let b=btn(tabs,'',p.label,()=>{purpose=p.id;picked=null;draw()});b.dataset.purpose=p.id}
  let old=picked&&v.purposes.find(p=>p.id===purpose).options.find(o=>o.repo===picked.repo);picked=old||null;draw();if(again)card.querySelector('button').focus();else if(!modal.contains(document.activeElement)||document.activeElement===modal||document.activeElement.dataset.first)tabs.querySelector('[aria-pressed=true]').focus()}
 let end=el(mine,'div','','row firstend')
 btn(end,'search','Browse AI models',()=>{hubOpen=true;setPref('setup.done','1');settings('Model')},'Browse AI models on huggingface.co')
 btn(end,'cloud','Set up cloud',()=>{setPref('setup.done','1');settings('Model')},'Use a cloud model, no download')
 btn(end,'circle-help','Help me choose',()=>helpOpen('no-model'))
 el(mine,'small','Browse asks huggingface.co. A cloud model gets your messages, each time only after your yes, and can cost money.','muted')
 command('x','Skip for now',()=>setPref('setup.done','1')).dataset.first=1;icons();modal.querySelector('[data-first]').focus();load()
}

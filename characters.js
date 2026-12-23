// Characters: a companion with a look, moods and settings of its own. characters.py holds what he is and how he answers;
// bundle.py puts its public part into CHARS. store.py links a chat to a character (rooms.character, all[i][13]).
// This file draws him and his settings. It decides nothing about permissions, and nothing here listens or watches.
const CHARS=/*CHARACTERS*/null
const charNow={mood:'idle',mode:'',at:Date.now(),speaking:false,small:false,sound:null}
const charPref=(who,k)=>{let v=prefs[who+'.'+k];return k in CHARS.free?(v||''):CHARS.choices[k].of.includes(v)?v:CHARS.choices[k].usual}
const charAll=()=>Object.keys(CHARS.list).filter(w=>charPref(w,'on')==='On')
const charOf=id=>{let w=all.find(r=>r[0]===id)?.[13];return w&&CHARS.list[w]&&charPref(w,'on')==='On'?w:''}

// His portrait: a lantern with a lit face, drawn here from simple shapes. The lamp colour and the eyes follow the mood.
const CHAR_EYES={
 open:'<rect x="46" y="51" width="7" height="14" rx="3.500"/><rect x="67" y="51" width="7" height="14" rx="3.500"/>',
 wide:'<circle cx="49" cy="58" r="7"/><circle cx="71" cy="58" r="7"/><circle cx="51" cy="55.500" r="2" fill="#fff"/><circle cx="73" cy="55.500" r="2" fill="#fff"/>',
 arc:'<path d="M43 61q6.500-10 13 0M64 61q6.500-10 13 0" fill="none" stroke-width="4" stroke-linecap="round"/>',
 up:'<rect x="46" y="46" width="7" height="12" rx="3.500"/><rect x="67" y="46" width="7" height="12" rx="3.500"/><path d="M44 66h32" stroke-width="2.500" stroke-linecap="round" opacity=".35"/>',
 tilt:'<rect x="46" y="51" width="7" height="14" rx="3.500"/><circle cx="71" cy="57" r="6"/><path d="M63 45q7-4 14 0" fill="none" stroke-width="3" stroke-linecap="round"/>',
 low:'<rect x="46" y="55" width="7" height="10" rx="3.500"/><rect x="67" y="55" width="7" height="10" rx="3.500"/><path d="M42 51l12-4M78 51l-12-4" stroke-width="3" stroke-linecap="round"/>',
 narrow:'<rect x="43" y="55" width="13" height="6" rx="3"/><rect x="64" y="55" width="13" height="6" rx="3"/>',
 wink:'<rect x="46" y="51" width="7" height="14" rx="3.500"/><path d="M64 59q6.500-7 13 0" fill="none" stroke-width="4" stroke-linecap="round"/>',
 shut:'<path d="M43 57q6.500 6 13 0M64 57q6.500 6 13 0" fill="none" stroke-width="3.500" stroke-linecap="round"/>',
 cross:'<path d="M44 52l10 10M54 52l-10 10M66 52l10 10M76 52l-10 10" fill="none" stroke-width="4" stroke-linecap="round"/>'}
function charFace(p,who,mood,px){
 let c=CHARS.list[who],m=CHARS.moods[mood]||CHARS.moods.idle,l=c.look,b=el(p,'span','','charface');b.style.width=px+'px';b.setAttribute('role','img');b.setAttribute('aria-label',c.name+', '+m.says.toLowerCase())
 b.innerHTML='<svg aria-hidden="true" viewBox="0 0 120 132" xmlns="http://www.w3.org/2000/svg">'+
  '<circle cx="60" cy="58" r="50" fill="'+m.lamp+'" opacity=".2"/>'+
  '<path d="M50 14a10 10 0 0 1 20 0" fill="none" stroke="'+l.copperDark+'" stroke-width="4"/>'+
  '<path d="M27 36c2-14 16-22 33-22s31 8 33 22z" fill="'+l.copper+'"/><path d="M35 31c4-8 13-12 22-12" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="3" stroke-linecap="round"/>'+
  '<rect x="22" y="35" width="76" height="7" rx="3.500" fill="'+l.copperDark+'"/>'+
  '<rect x="29" y="42" width="62" height="36" rx="9" fill="'+l.glass+'"/><rect x="29" y="42" width="62" height="36" rx="9" fill="'+m.lamp+'" opacity=".8"/>'+
  '<path d="M34 72V50q0-4 4-4h5" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="2.500" stroke-linecap="round"/>'+
  '<g fill="'+l.line+'" stroke="'+l.line+'" stroke-width="0">'+CHAR_EYES[m.eyes]+'</g>'+
  '<rect x="24" y="77" width="72" height="7" rx="3.500" fill="'+l.copperDark+'"/>'+
  '<path d="M31 84h58l5 28q0 6-6 6H32q-6 0-6-6z" fill="'+l.teal+'"/><path d="M27 105h66l1 7q0 6-6 6H32q-6 0-6-6z" fill="'+l.tealDark+'"/>'+
  '<circle cx="60" cy="96" r="7.500" fill="'+l.copper+'"/><path d="M56.500 92.500h7l-4 7.500" fill="none" stroke="'+l.glass+'" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'+
  '<path d="M29 90q-13 3-13 15" fill="none" stroke="'+l.tealDark+'" stroke-width="6" stroke-linecap="round"/><path d="M91 90q13-3 14-16" fill="none" stroke="'+l.tealDark+'" stroke-width="6" stroke-linecap="round"/>'+
  '<path d="M105 74V52" stroke="'+l.copperDark+'" stroke-width="3" stroke-linecap="round"/><path d="M106 52l12 5-12 6z" fill="'+l.copper+'"/>'+
  '<rect x="37" y="117" width="16" height="9" rx="4" fill="'+l.copperDark+'"/><rect x="67" y="117" width="16" height="9" rx="4" fill="'+l.copperDark+'"/></svg>'
 return b
}

// Bell tones are made here from sine waves; there are no recordings. Nothing sounds unless the owner chose bells.
function charBell(who,mood,quietly){
 let way=CHARS.talk[charPref(who,'talk')],notes=CHARS.moods[mood]?.bells||[];if(!way.bells||!notes.length)return false
 try{
  let a=charNow.sound||(charNow.sound=new AudioContext()),v=parseInt(charPref(who,'bellvolume'))/100*(quietly?.5:1);a.resume()
  notes.forEach((hz,i)=>{for(let [times,loud,long] of [[1,.22,1.1],[2.01,.08,.6],[2.99,.04,.35]]){let o=a.createOscillator(),g=a.createGain(),t=a.currentTime+.03+i*.17;o.frequency.value=hz*times;g.gain.setValueAtTime(.0001,t);g.gain.exponentialRampToValueAtTime(Math.max(.0002,loud*v),t+.012);g.gain.exponentialRampToValueAtTime(.0001,t+long);o.connect(g).connect(a.destination);o.start(t);o.stop(t+long+.05)}})
  return true
 }catch{return false}
}
// What he is doing now. The app's own state comes first, then the mood of the last message, then resting.
function charMood(at=Date.now()){
 if(talk.on)return {hearing:'listening',listening:'listening',mute:'confused',speaking:'speaking',thinking:'thinking',writing:'processing'}[talk.state]||'waiting'
 if(charNow.speaking)return 'speaking'
 if(busy)return stream&&stream.textContent!=='Working…'?'processing':'thinking'
 let rest=(at-charNow.at)/1000
 return rest>900?'sleepy':rest>240?'idle':rest>60&&charNow.mood!=='error'?'waiting':charNow.mood
}
function charShow(){
 let bar=$('charbar'),chip=$('charChip');if(!bar||!CHARS)return
 let who=charOf(current);chip.hidden=!who;bar.hidden=!who||charPref(who,'place')==='Hidden'||!rows.length
 if(!who)return
 let c=CHARS.list[who],mood=charMood(),m=CHARS.moods[mood],mode=charPref(who,'mode'),shown=mode==='Automatic'&&charNow.mode?'Automatic: '+charNow.mode:mode
 chip.querySelector('span').textContent=c.name;chip.title=c.name+' answers in this chat. Behaviour: '+shown+'. Click to change it.';chip.setAttribute('aria-label',chip.title)
 if(bar.hidden)return
 let key=[who,mood,shown,charPref(who,'size'),charPref(who,'place'),busy].join();if(bar.dataset.key===key)return
 bar.dataset.key=key;bar.replaceChildren();bar.classList.toggle('right',charPref(who,'place')==='Right');bar.style.setProperty('--lamp',m.lamp)
 charFace(bar,who,mood,{Small:36,Medium:52,Large:84}[charPref(who,'size')])
 let t=el(bar,'div','','charsays');el(t,'b',c.name);el(t,'small',m.says+' · '+shown)
 let ideas=el(bar,'div','','charideas');if(!busy&&!talk.on)for(let s of m.ideas)btn(ideas,null,s,()=>fill(s))
}
setInterval(()=>{if(!document.hidden)charShow()},20000)
function charReceive(v){
 if(v.speaking!==undefined)charNow.speaking=!!v.speaking
 if(v.small!==undefined)charNow.small=v.small
 if(v.mood&&(v.room===undefined||v.room===current)){charNow.mood=v.mood;charNow.at=Date.now();if(v.mode)charNow.mode=v.mode}
 if(v.ready){
  let who=charOf(v.room),tell=who&&charPref(who,'notices'),away=!document.hasFocus()
  if(who&&(tell==='Always'||tell==='When another window is in front'&&away))charBell(who,v.mood==='error'?'error':'done')
  else if(who&&v.room===current&&!away)charBell(who,v.mood,true)
 }
 charShow()
}
function charNew(who){modal.close();newChat('',false,null,who)}
const charSmall=()=>{post('companionWindow',{small:!charNow.small});if(!charNow.small!==focus)focusMode()}
const charSet=(id,who)=>post('character',{id,character:who})
function charMenu(e,who){
 let tick=(k,v)=>[charPref(who,k)===v?'check':k==='mode'?CHARS.modes[v]?.icon||'wand-sparkles':'minus',v,()=>setPref(who+'.'+k,v)]
 menu(e,[...CHARS.choices.mode.of.map(v=>tick('mode',v)),'-',['message-circle','How he communicates…',()=>charOpen(who)],['picture-in-picture-2',charNow.small?'Back to the usual window':'Small window on top',charSmall],['user-round-x','Answer without '+CHARS.list[who].name+' here',free(()=>charSet(current,''))],['settings-2',CHARS.list[who].name+'’s settings…',()=>charOpen(who)]])
}
// An empty chat with him: his portrait, a greeting and things to start with.
function charEmpty(a,who){
 let c=CHARS.list[who];charFace(a,who,'happy',{Small:96,Medium:132,Large:176}[charPref(who,'size')])
 el(a,'h1',c.name);el(a,'p',charPref(who,'talk')==='Professional'?'How can I help?':c.greetings[current%c.greetings.length])
 let box=el(a,'div','','examples');for(let [n,l,v] of c.examples)btn(box,n,l,()=>fill(v))
}

let charPage=''
function charOpen(who=''){charPage=who;settings('Characters')}
PAGES.Characters=()=>{
 if(charPage&&CHARS.list[charPage])return charSettings(charPage)
 el(pane,'p','Choose who answers. A character changes the tone, never what the app may do or what it asks you first. You can change it for each chat.','muted')
 let grid=el(pane,'div','','charcards'),first=Object.keys(CHARS.list).find(w=>charPref(w,'on')==='On'&&charPref(w,'default')==='On')
 let d=el(grid,'section','','charcard'),pic=logo.cloneNode();pic.removeAttribute('id');pic.alt='';d.append(pic);el(d,'b','DENBOX');el(d,'small','The usual assistant: neutral and to the point.')
 let r=el(d,'div','','row');btn(r,'message-square-plus','New chat',()=>{modal.close();newChat('',false,null,'')},'New chat with the usual assistant')
 let use=btn(r,first?'circle':'circle-check',first?'Use for new chats':'Used for new chats',()=>{if(first)setPref(first+'.default','Off');settings('Characters')});use.setAttribute('aria-pressed',!first)
 for(let [w,c] of Object.entries(CHARS.list)){
  let on=charPref(w,'on')==='On',k=el(grid,'section','','charcard');charFace(k,w,on?'happy':'sleepy',88);el(k,'b',c.name);el(k,'small',c.tagline);let r=el(k,'div','','row')
  if(on){btn(r,'message-square-plus','New chat',()=>charNew(w),'New chat with '+c.name);let u=btn(r,first===w?'circle-check':'circle',first===w?'Used for new chats':'Use for new chats',()=>{setPref(w+'.default',first===w?'Off':'On');settings('Characters')});u.setAttribute('aria-pressed',first===w)}
  else btn(r,'power','Switch on',()=>{setPref(w+'.on','On');draw();settings('Characters')},'Switch '+c.name+' on')
  btn(r,'settings-2','Profile and settings',()=>charOpen(w),c.name+': profile and settings')
 }
 el(pane,'p','Helpers with your own instructions are under Assistants.','muted');btn(pane,'bot','Open Assistants',()=>settings('Assistants'));icons()
}
function charVoices(){
 let a=$('charvoice');if(!a)return;a.replaceChildren();el(a,'option','Same as in Voice').value='';for(let [n,l] of [...talk.voices].sort((x,y)=>x[1].localeCompare(y[1])||x[0].localeCompare(y[0])))el(a,'option',n+' · '+l.replace('_','-')).value=n;a.value=prefs[a.dataset.who+'.voice']||''
}
function charSettings(who){
 let c=CHARS.list[who],again=()=>settings('Characters'),pick=(...names)=>{for(let k of names){let o=CHARS.choices[k],id='char-'+k;el(pane,'label',o.label).htmlFor=id;let a=el(pane,'select');a.id=id;for(let v of o.of)el(a,'option',v);a.value=charPref(who,k);a.onchange=()=>{setPref(who+'.'+k,a.value);if(k==='on'||k==='size')draw();if(['on','talk','mode','default'].includes(k))again()}
  let says=k==='talk'?CHARS.talk[a.value].says:k==='mode'?(CHARS.modes[a.value]?.says||'He picks a behaviour from the words of each message. The bar above the message box shows which.'):'';if(says)el(pane,'small',says,'muted')}}
 btn(pane,'arrow-left','All characters',()=>charOpen(''))
 let card=el(pane,'section','','charprofile');charFace(card,who,'happy',128);let t=el(card,'div');el(t,'h3',c.full);el(t,'small',c.kind+' · made for DENBOX AI');el(t,'p',c.story)
 let facts=el(t,'dl');for(let [k,v] of c.facts){el(facts,'dt',k);el(facts,'dd',v)}el(t,'small','His story is fiction. He is an AI, and he can do only what this app can do.','muted')
 pick('on','default')
 if(charPref(who,'on')==='On'){
  el(pane,'h3','Character');pick('mode','personality','humor','energy','formality','length','language')
  el(pane,'label','What he calls you').htmlFor='charcall';let n=el(pane,'input');n.id='charcall';n.maxLength=CHARS.free.callme;n.value=charPref(who,'callme');n.placeholder='Your name or nickname, if you like';n.onchange=()=>setPref(who+'.callme',n.value.trim())
  el(pane,'h3','Talking');pick('talk')
  let way=CHARS.talk[charPref(who,'talk')]
  if(way.voice){el(pane,'label','His voice').htmlFor='charvoice';let a=el(pane,'select');a.id='charvoice';a.dataset.who=who;charVoices();a.onchange=()=>setPref(who+'.voice',a.value);pick('voicevolume');btn(pane,'play','Hear a sample',()=>post('voice',{text:c.greetings[0],who}));el(pane,'small','These are the voices of your Mac. Some of them ignore the volume.','muted');post('talk',{op:'voices'})}
  if(way.bells){pick('bellvolume','notices');btn(pane,'bell','Ring his bells',()=>charBell(who,'proud')||message('No sound could be played'))}
  el(pane,'h3','Look');pick('size','place');btn(pane,'palette','Use his colours for the app',()=>{setPref('accent','');setPref('theme','Lighthouse');message('Copper and teal it is')})
  el(pane,'h3','Window');pick('top','menubar');btn(pane,'picture-in-picture-2',charNow.small?'Back to the usual window':'Small window on top',()=>{modal.close();charSmall()})
  el(pane,'h3','Memory and privacy');pick('memory')
  el(pane,'small','He knows only this chat and the notes you wrote yourself under Memory. Nothing is added without you. This app has no account and does not sync: his settings stay on this Mac. He never listens unless you start voice chat.','muted')
  btn(pane,'notebook-pen','Open Memory',()=>settings('Memory'))
 }
 btn(pane,'rotate-ccw','Reset '+c.name+' to defaults',()=>confirmBox('Reset '+c.name+'?','All his settings go back to the usual ones. Your chats and notes stay.','Reset',()=>{for(let k of Object.keys(prefs))if(k.startsWith(who+'.'))delete prefs[k];post('characterReset',{character:who});applyPrefs();setTimeout(again,150)}));icons()
}

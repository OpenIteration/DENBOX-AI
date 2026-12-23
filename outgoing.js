// The question before every answer of a cloud model, or of Ollama or LM Studio on another computer: the exact text, where it goes, and a decision for each thing that looks like a secret.
// Nothing has been sent when it appears. Closing it in any way means no. The app checks the answer again (outgoing.py).
function cloudQuestion(v){
 let a=v.cloudAsk,decided=false,boxes=[],send
 // What was typed goes back into the message box, so a no loses nothing.
 if(v.keep!==undefined){submitting=false;if(!q.value&&(v.retryRoom==null||v.retryRoom===current)){if(v.retryEdit&&rows.some(r=>r[0]===v.retryEdit))setEditing(v.retryEdit,v.keep);else fill(v.keep)}if(v.skill)pickSkill(v.skill);if(v.retryModel)routeOnce=v.retryModel;composer()}
 notice.hidden=true;modalStart(a.program?'Send this to another computer?':'Send this to the cloud?')
 el(modal,'p','For this one answer, the text below goes to the model '+a.model+(a.program?' in ':' through ')+a.provider+'. Nothing has been sent yet.')
 for(let [n,p] of a.parts.entries()){let d=el(modal,'details','','cloudpart');d.open=!n;el(d,'summary',p.title+' · '+p.text.length.toLocaleString()+' characters');el(d,'pre',p.text).tabIndex=0}
 for(let t of a.left)el(modal,'p',t,'muted')
 if(a.secrets.length){let w=el(modal,'p',a.secrets.length===1?'This looks like a secret. Tick it only if you want to send it, or cancel and take it out.':'These look like secrets. Tick each one only if you want to send it, or cancel and take them out.','toolerror');w.setAttribute('role','alert')
  for(let s of a.secrets){let row=el(modal,'label','','removepick'),c=el(row,'input');c.type='checkbox';c.value=s.id;el(row,'span','Send the '+s.kind+' in '+s.where+' ('+s.hint+')');boxes.push(c);c.onchange=()=>{send.disabled=!boxes.every(b=>b.checked)}}}
 send=command(a.program?'send':'cloud',a.program?'Send to '+a.program:'Send to the cloud',()=>{decided=true
  if(v.keep!==undefined&&v.retryRoom===current&&q.value===v.keep){clearTimeout(draftTimer);draftSave=null;setEditing(0);q.value='';q.style.height='auto';staged=[];routeOnce='';pickSkill('');submitting=true;clearTimeout(submitTimer);submitTimer=setTimeout(()=>{if(submitting){submitting=false;composer()}},15000);drawAttach()}
  post('cloudYes',{mark:a.mark,secrets:boxes.map(b=>b.value)})})
 send.className='primary';send.disabled=!!boxes.length
 command('x','Cancel',()=>{}).focus()
 modal.addEventListener('close',()=>{if(!decided)post('cloudNo',{mark:a.mark})},{once:true});icons()
}

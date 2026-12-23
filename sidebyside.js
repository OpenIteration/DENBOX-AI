// Comparing models: "Answer again with another model…" asks one other model on this Mac for a new version of an answer,
// without changing the model chosen in Preferences. "Side by side" shows every version of an answer with the model
// that wrote it and how long it took. studio.py runs the request (HARBOR_MODEL); store.py lists the versions.
async function answerWith(id,q,now){
 let v;try{v=await hubRefresh()}catch(e){return message(e.message)}
 let others=(v.installed||[]).filter(m=>m.state==='READY'&&m.runtime!=='cloud'&&modelName(m)!==now)
 if(!others.length)return message('No other model on this Mac is ready to answer. Add one in Preferences, Models: download one, or use a model folder already on this Mac.','Open Models',()=>settings('Model'))
 modalStart('Answer again with')
 el(modal,'p','A new version of this answer, written by the model you pick. The model chosen in Preferences stays as it is; trying this version again asks the same model. You can see the versions side by side afterwards.','muted')
 for(let m of others){
  let b=command(m.kind==='vision'?'image':'cpu',modelName(m),free(()=>post('ask',{q,replace:id,model:m.key,shown:m.key})))
  el(b,'small',[gb(m.size),m.runtime==='omlx'?'your installed checkpoint':m.imported?'a folder on this Mac':'downloaded'].join(' · '))
 }
 command('x','Cancel',()=>{});icons()
}
const statLine=s=>[s.tokens!=null&&s.tokens+' tokens',s.speed!=null&&s.speed+' per second',s.read!=null&&'read '+s.read,s.load!=null&&'model loaded in '+s.load+' s'].filter(Boolean).join(' · ')
function sideBySide(id){post('versions',{id})}
function sideReceive(v){
 if(!v.answers.length)return message('This answer is no longer there.')
 modalStart('Side by side');modal.classList.add('wide','sidebyside')
 el(modal,'p',v.answers.length+' versions of this answer, oldest first.','muted')
 let grid=el(modal,'div','','sidegrid');grid.style.gridTemplateColumns='repeat('+Math.min(v.answers.length,3)+',minmax(0,1fr))'
 for(let [k,[i,text,s]] of v.answers.entries()){
  let col=el(grid,'section','','sidecol');el(col,'b',(s.model||'Model not recorded')+' · version '+(k+1))
  let line=statLine(s);if(line)el(col,'small',line,'muted')
  renderText(el(col,'div','','assistant'),text)
  btn(col,'check','Use this version',free(()=>{modal.close();showVersion(v.id,i)}),'Make version '+(k+1)+' the one shown in the chat')
 }
 command('x','Close',()=>{});icons()
}
function showVersion(id,target){post('version',{id:target,target})}   // the store checks it answers a message in the open chat

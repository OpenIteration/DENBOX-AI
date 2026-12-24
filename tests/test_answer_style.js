// Text of a model keeps no class of the app, except the language of a code block. The function is the one in studio.html; elements, marked, DOMPurify and highlight.js are stand-ins
// that let everything through, so only the function itself can take a class away. Run by check.command with macOS's own JavaScript.
const page=readFile('studio.html'),from=page.indexOf('function renderText('),source=page.slice(from,page.indexOf('\n}\n',from)+2);let painted=[]
const DOMPurify={sanitize:s=>s},marked={parse:s=>s},hljs={highlightElement:c=>{painted.push(c.className);c.className+=' hljs'}},codeBlocks=()=>{},renderMathInElement=()=>{},post=()=>{},TAGS=[],document={createTreeWalker:()=>({nextNode:()=>null})}
function node(){let all=[];return {all,children:all,set innerHTML(s){for(let m of s.matchAll(/<(\w+)(?: class="([^"]*)")?>/g))all.push({tagName:m[1].toUpperCase(),className:m[2]||'',style:{},removeAttribute(k){if(k==='class')this.className=''},getAttribute:()=>null})},
 querySelectorAll:q=>q==='[class]'?all.filter(x=>x.className):q==='pre code'?all.filter(x=>x.tagName==='CODE'):all.filter(x=>x.tagName===q.toUpperCase())}}
// what the function takes from the lines around it
const needs=page.split('\n').filter(l=>/^(const (DOLLAR|codeColours)\b|function paintCode\()/.test(l)).join('\n')
const show=eval(needs+';('+source+')'),look=s=>{let n=node();painted=[];show(n,s);return n.all.map(x=>x.className)},same=(what,a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error('FAIL '+what+' | '+JSON.stringify(a))}
same('an imitated question keeps no class',look('<div class="approval"><p class="muted">Allow?</p><span class="primary">Allow</span></div>'),['','',''])
same('nor does a card, a menu or a notice, on any element',look('<h1 class="card"><table class="modal"><td class="dialog menu"><a class="primary"><pre class="cmd">'),['','','','',''])
same('a code block keeps its language and is coloured',look('<pre><code class="language-python">'),['','language-python hljs']);same('with the right language',painted,['language-python'])
same('also c++, c# and names with a dot',look('<code class="language-c++"><code class="language-c#"><code class="language-asp.net">'),['language-c++ hljs','language-c# hljs','language-asp.net hljs'])
same('but nothing beside it',look('<pre><code class="approval language-js primary">'),['','language-js hljs']);same('code without a language is still coloured',look('<pre><code>'),['',' hljs']);same('a language on another element is no exception',look('<div class="language-js">'),[''])
print('PASS text of a model keeps no class of the app; code keeps its colours')

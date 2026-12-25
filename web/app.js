"use strict";
const $ = id => document.getElementById(id);
const icons = {
  database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7"/>',
  panel:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/>',
  settings:'<circle cx="12" cy="12" r="3"/><path d="m10 2-.7 2.8-2.5 1.4L4 5.5 2 9l2 2.1v2L2 15.2l2 3.5 2.8-.7 2.5 1.4.7 2.6h4l.7-2.6 2.5-1.4 2.8.7 2-3.5-2-2.1v-2l2-2.1-2-3.5-2.8.7-2.5-1.4L14 2z"/>',
  moon:'<path d="M20.9 13.3A9 9 0 0 1 10.7 3.1a9 9 0 1 0 10.2 10.2z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4m0-14.2-1.4 1.4M6.3 17.7l-1.4 1.4"/>',
  "chevron-down":'<path d="m6 9 6 6 6-6"/>',"chevron-right":'<path d="m9 6 6 6-6 6"/>',
  upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 16v4h16v-4"/>',
  "arrow-right":'<path d="M4 12h15m-6-6 6 6-6 6"/>',"arrow-up":'<path d="M12 20V4m-6 6 6-6 6 6"/>',
  paperclip:'<path d="m20 11-8 8a5 5 0 0 1-7-7L15 2a3 3 0 0 1 4 4L9 16a1 1 0 0 1-2-2l8-8"/>',
  x:'<path d="m6 6 12 12M18 6 6 18"/>',table:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 10v10M15 10v10"/>',
  dots:'<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  edit:'<path d="m13 5 6 6M4 20l5-1L21 7l-4-4L5 15z"/>',trash:'<path d="M4 7h16M9 7V4h6v3m3 0-1 14H7L6 7m4 4v6m4-6v6"/>',
  copy:'<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  download:'<path d="M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  play:'<path d="m8 5 12 7-12 7z"/>',refresh:'<path d="M20 7v5h-5M4 17v-5h5M5 9a8 8 0 0 1 13-4l2 3M19 15a8 8 0 0 1-13 4l-2-3"/>',
  chart:'<path d="M4 3v17h17M8 16v-6m5 6V5m5 11V9"/>',file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h8"/>',
  check:'<path d="m5 12 4 4 10-10"/>',info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>'
};
function icon(name) {
  const span = document.createElement("span");
  span.dataset.icon = name;
  span.setAttribute("aria-hidden","true");
  span.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">'+(icons[name] || "")+'</svg>';
  return span;
}
function el(tag, cls="", value=null) {
  const node=document.createElement(tag);
  if(cls) node.className=cls;
  if(value!==null && value!==undefined) node.textContent=String(value);
  return node;
}
function button(text, handler, kind="secondary", glyph=null) {
  const b=el("button","btn "+kind);b.type="button";
  if(glyph)b.append(icon(glyph)); b.append(document.createTextNode(text));
  b.onclick=handler;return b;
}
function iconButton(name,label,handler) {
  const b=el("button","icon-btn");b.type="button";b.title=label;b.setAttribute("aria-label",label);b.append(icon(name));b.onclick=handler;return b;
}
function mountIcons(){document.querySelectorAll("[data-icon]:empty").forEach(n=>n.append(...icon(n.dataset.icon).childNodes));}
async function api(path, body, method="POST"){
  const opts=body===undefined?{}:{method,headers:{"X-Local-App":"1"},body};
  if(body!==undefined && !(body instanceof FormData)){opts.headers["Content-Type"]="application/json";opts.body=JSON.stringify(body);}
  const res=await fetch("/api/"+path,opts);
  const data=await res.json();
  if(!res.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed. Please check your input.");
  return data;
}
let state, mode="Auto", pollTimer, busy=false, menu=null, toastTimer, dialogTab="", plotlyPromise=null;
const resultUI=new Map();
function toast(text){$("toast").textContent=text;$("toast").hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").hidden=true,4200);}
function feedback(text="",error=false){const f=$("dialog-feedback");f.hidden=!text;f.textContent=text;f.classList.toggle("error",error);}
function showError(error){if($("modal").open)feedback(error.message,true);else toast(error.message);}
async function mutate(path,body,{scroll=false}={}){
  try{state=await api(path,body);render(scroll);return true;}catch(e){showError(e);return false;}
}
function setSidebar(open){
  const shell=document.querySelector(".app-shell");
  if(matchMedia("(max-width:760px)").matches){shell.classList.toggle("mobile-open",open);$("scrim").hidden=!open;}
  else{shell.classList.toggle("collapsed",!open);}
}
function closeMobile(){if(matchMedia("(max-width:760px)").matches)setSidebar(false);}
function hasData(){return Object.keys(state?.data.tables||{}).length>0;}
function formatNum(v){return v===null||v===undefined?"—":typeof v==="number"?v.toLocaleString(undefined,{maximumFractionDigits:8}):typeof v==="object"?JSON.stringify(v):String(v);}
function providerReady(){const p=state.provider;return !!p.model&&(!p.requires_key||p.has_key);}
function chatAction(action,id,title){closeMenu();return mutate("chat",{action,id,title},{scroll:true});}
function closeMenu(){menu?.remove();menu=null;}
function chatMenu(anchor,c){
  closeMenu();menu=el("div","menu");
  menu.append(
    button("Rename",()=>{closeMenu();confirmDialog("Rename chat","Choose a name for this conversation.",c.title,"Save",v=>chatAction("rename",c.id,v));},"ghost","edit"),
    button("Delete",()=>{closeMenu();confirmDialog("Delete chat?","This conversation will be removed from local history.",null,"Delete",()=>chatAction("delete",c.id));},"danger-ghost","trash"));
  document.body.append(menu);const r=anchor.getBoundingClientRect(),m=menu.getBoundingClientRect();
  menu.style.left=Math.max(8,Math.min(r.left,innerWidth-m.width-8))+"px";menu.style.top=Math.max(8,Math.min(r.bottom+4,innerHeight-m.height-8))+"px";
  menu.querySelector("button").focus();
}
function confirmDialog(title,text,value,action,fn){
  $("confirm-title").textContent=title;$("confirm-text").textContent=text;$("confirm-input").replaceChildren();
  let input=null;if(value!==null){input=el("input");input.value=value;input.maxLength=100;input.setAttribute("aria-label","Chat name");const l=el("label","field");l.append(input);$("confirm-input").append(l);}
  $("confirm-ok").textContent=action;$("confirm-ok").className="btn "+(action==="Delete"?"danger":"primary");
  $("confirm-ok").onclick=async()=>{const v=input?.value; if(input&&!v.trim()){input.focus();return;}$("confirm").close();await fn(v);};
  $("confirm").showModal();input?.focus();
}
function renderHistory(){
  const q=$("search").value.toLowerCase().trim(), area=$("history");area.replaceChildren();
  let group="";
  for(const c of state.chats.filter(c=>c.title.toLowerCase().includes(q))){
    if(c.group!==group){group=c.group;area.append(el("div","history-group",group));}
    const row=el("div","history-row"+(c.id===state.active.id?" active":""));
    const open=el("button","chat-link",c.title);open.title=c.title;open.disabled=busy;
    if(c.id===state.active.id)open.setAttribute("aria-current","page");
    open.onclick=async()=>{await chatAction("open",c.id);closeMobile();};
    const more=iconButton("dots","Chat options",e=>chatMenu(e.currentTarget,c));more.disabled=busy;
    row.append(open,more);area.append(row);
  }
  if(!area.children.length)area.append(el("p","muted",q?"No matching chats.":"No conversations yet."));
}
function renderShell(){
  const dark=state.theme==="dark";document.documentElement.dataset.theme=state.theme;
  $("theme-toggle").replaceChildren(icon(dark?"sun":"moon"),el("span","",dark?"Light mode":"Dark mode"));
  $("chat-title").textContent=state.active.title;$("chat-title").title=state.active.title;
  $("model-name").textContent=state.provider.model?state.provider.model.split("/").pop():"Configure model";
  $("model-button").title=state.provider.model||"Configure AI provider";
  $("model-provider").textContent=state.provider.name;
  $("model-button").querySelector(".status-dot").classList.toggle("off",!providerReady());
  const tables=Object.keys(state.data.tables),n=tables.length;
  $("source-count").textContent=n?String(n):"";
  $("sidebar-sources").replaceChildren();
  for(const t of tables.slice(0,6)){
    const row=el("button","source-item");row.title=t;row.append(icon("table"),el("span","truncate",t));
    row.disabled=busy;row.onclick=()=>openSources("Connected",t);$("sidebar-sources").append(row);
  }
  if(n>6)$("sidebar-sources").append(button("View all "+n+" tables",()=>openSources("Connected"),"ghost small"));
  $("composer-source").textContent=n?n===1?tables[0]:n+" tables connected":"";
  $("composer-source").title=tables.join(", ");
  $("composer-note").textContent=busy?"Working on your question…":!n?"Connect a data source to get started.":!providerReady()?"Configure an AI model for SQL generation.":"Enter to send · Shift + Enter for a new line";
  $("question").placeholder=state.active.messages.length?"Ask a follow-up question…":"Ask a question about your data…";
  for(const id of ["new-chat","settings-nav","theme-toggle","model-button","data-top","data-nav","connect-welcome","attach","question"])$(id).disabled=busy;
  document.querySelectorAll("[data-mode]").forEach(b=>{b.disabled=busy;b.setAttribute("aria-pressed",String(b.dataset.mode===mode));});
  renderHistory();updateSend();
}
function updateSend(){$("send").disabled=busy||!$("question").value.trim();}
function render(scroll=false){
  busy=!!state.job;
  renderShell();
  const hasChat=state.active.messages.length>0||busy;
  $("workspace-body").classList.toggle("has-chat",hasChat);
  $("workspace-body").setAttribute("aria-busy",String(busy));
  $("welcome").hidden=hasChat;$("messages").hidden=!hasChat;
  $("connect-card").hidden=hasData();$("suggestions").hidden=!hasData();
  if(hasData()&&!hasChat){
    $("suggestions").replaceChildren();
    for(const [name,glyph,q] of [["Explore tables","table","Show the connected tables and row counts."],["Summarize metrics","chart","Summarize the key totals and counts in the dataset."],["Find insights","search","Give me actionable insights using SQL queries."]]){
      const b=el("button","suggestion");b.append(icon(glyph),el("span","",name));b.onclick=()=>{$("question").value=q;resizeQuestion();submit();};$("suggestions").append(b);
    }
  }
  renderMessages();
  if(scroll)requestAnimationFrame(()=>$("scroll-area").scrollTop=$("scroll-area").scrollHeight);
  if(busy)schedulePoll();else clearTimeout(pollTimer);
}
function prose(text){
  // A deliberately small safe renderer: no HTML or executable links from model output.
  const div=el("div","prose");
  for(const line of String(text||"").split(/\n/)){
    if(!line.trim())continue;
    const p=el("p");const content=line.replace(/^#{1,6}\s+/,"");
    const re=/(\*\*[^*]+\*\*|`[^`]+`)/g;let from=0;
    for(const match of content.matchAll(re)){p.append(document.createTextNode(content.slice(from,match.index)));p.append(el(match[0].startsWith("**")?"strong":"code","",match[0].slice(match[0].startsWith("**")?2:1,match[0].startsWith("**")?-2:-1)));from=match.index+match[0].length;}
    p.append(document.createTextNode(content.slice(from)));div.append(p);
  }
  return div;
}
function tableView(data){
  if(!data||!data.columns?.length)return el("div","table-note","No rows to display.");
  const wrap=el("div","table-scroll"),table=el("table"),thead=el("thead"),head=el("tr"),body=el("tbody");
  for(const [idx,col] of data.columns.entries()){const values=(data.data||[]).map(r=>r[idx]).filter(v=>v!==null);const h=el("th",values.length&&values.every(v=>typeof v==="number")?"num":"",col);h.scope="col";head.append(h);}
  thead.append(head);table.append(thead);
  for(const row of data.data||[]){const tr=el("tr");for(const v of row){const text=formatNum(v);const td=el("td",typeof v==="number"?"num":"",text);td.title=text;tr.append(td);}body.append(tr);}
  table.append(body);wrap.append(table);const nRows=data.data?.length||0,nCols=data.columns.length;const result=el("div");result.append(wrap,el("div","table-note",nRows.toLocaleString()+" displayed "+(nRows===1?"row":"rows")+" · "+nCols+" "+(nCols===1?"column":"columns")));return result;
}
const SQL_TOKEN_RE=/(--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|"(?:""|[^"])*"|\b(?:SELECT|FROM|WHERE|JOIN|LEFT|RIGHT|INNER|OUTER|CROSS|FULL|ON|AS|AND|OR|NOT|IN|IS|NULL|LIKE|ILIKE|BETWEEN|CASE|WHEN|THEN|ELSE|END|GROUP|BY|HAVING|ORDER|ASC|DESC|LIMIT|OFFSET|TOP|DISTINCT|UNION|INTERSECT|EXCEPT|ALL|WITH|RECURSIVE|OVER|PARTITION|ROWS|RANGE|UNBOUNDED|PRECEDING|FOLLOWING|CURRENT|ROW|CAST|COALESCE|NULLIF|ROUND|COUNT|SUM|AVG|MIN|MAX|EXTRACT|DATE_TRUNC|TRUE|FALSE|EXISTS)\b|\b\d+(?:\.\d+)?\b)/gi;
function codeBlock(sql){
  const area=el("div","code-area"),pre=el("pre"),code=el("code"),src=String(sql||"");
  let last=0;SQL_TOKEN_RE.lastIndex=0;
  for(const m of src.matchAll(SQL_TOKEN_RE)){
    if(m.index>last)code.append(document.createTextNode(src.slice(last,m.index)));
    const tok=m[0];
    const cls=tok.startsWith("--")||tok.startsWith("/*")?"tok-com":tok.startsWith("'")?"tok-str":/^\d/.test(tok)?"tok-num":tok.startsWith('"')?"":"tok-kw";
    code.append(cls?el("span",cls,tok):document.createTextNode(tok));
    last=m.index+tok.length;
  }
  if(last<src.length)code.append(document.createTextNode(src.slice(last)));
  pre.append(code);area.append(pre);return area;
}
function details(title,body){const d=el("details","details"),s=el("summary","",title);d.append(s,body);return d;}
function assistantFrame(){const wrapper=el("div","message"),header=el("div","answer-header"),mark=icon("database");mark.classList.add("brand-mark");header.append(mark,el("span","","Text-to-SQL Agent"));const content=el("div","answer-content");wrapper.append(header,content);return [wrapper,content];}
function copy(text){navigator.clipboard.writeText(text).then(()=>toast("Copied to clipboard."),()=>toast("Clipboard unavailable. Select and copy the text manually."));}
function loadPlotly(){
  if(window.Plotly)return Promise.resolve(window.Plotly);
  if(!plotlyPromise)plotlyPromise=new Promise((resolve,reject)=>{const script=el("script");script.src="/plotly.js";script.onload=()=>resolve(window.Plotly);script.onerror=()=>{plotlyPromise=null;reject(Error("Chart library unavailable."));};document.head.append(script);});
  return plotlyPromise;
}
async function drawChart(host,cid,idx,kind){
  try{
    const [plotly,fig]=await Promise.all([loadPlotly(),api("result/"+encodeURIComponent(cid)+"/"+idx+"/chart?kind="+encodeURIComponent(kind))]);
    if(!host.isConnected)return;
    host.replaceChildren();
    if(!fig){host.append(el("div","chart-error","No compatible chart for this result."));return;}
    fig.layout={...fig.layout,autosize:true,height:undefined,width:undefined};
    await plotly.react(host,fig.data,fig.layout,{responsive:true,displaylogo:false,scrollZoom:false});
  }catch(e){if(host.isConnected)host.replaceChildren(el("div","chart-error","Chart unavailable. Result table is still available."));}
}
function download(cid,idx,format,kind){const a=el("a");a.href="/api/result/"+encodeURIComponent(cid)+"/"+idx+"/export?format="+encodeURIComponent(format)+"&kind="+encodeURIComponent(kind||"Auto");a.download="";document.body.append(a);a.click();a.remove();}
function resultPanel(m,cid,idx){
  const panel=el("div","result-panel");
  const key=cid+":"+idx, scalarOnly=!!(m.kpis?.length&&m.table?.data?.length===1&&m.sql);
  const prefs=resultUI.get(key)||{tab:m.chart_types?.length>1?"Chart":scalarOnly?"SQL":m.table?"Table":"SQL",kind:m.chart_types?.includes(m.chart_hint)?m.chart_hint:"Auto"};
  resultUI.set(key,prefs);
  if(m.kpis?.length){const kpis=el("div","kpis");for(const k of m.kpis){const item=el("div","kpi"),valStr=String(k.value??""),isNum=/^[-+$€£₹]?\d[\d,.\s]*%?$/.test(valStr.trim());item.append(el("div","kpi-label",k.label),el("div","kpi-value"+(isNum?"":" kpi-value--text"),valStr));kpis.append(item);}panel.append(kpis);}
  const available=[];if(m.table)available.push("Table");if(m.table&&m.chart_types?.length>1)available.push("Chart");if(m.sql)available.push("SQL");
  if(!available.length)return panel;
  if(!available.includes(prefs.tab))prefs.tab=available[0];
  const toolbar=el("div","result-toolbar"),tabs=el("div","tabs result-tabs"),right=el("div","actions"),body=el("div","result-body");toolbar.append(tabs,right);panel.append(toolbar,body);
  function select(tab){prefs.tab=tab;tabs.replaceChildren();right.replaceChildren();body.querySelectorAll(".js-plotly-plot").forEach(n=>window.Plotly?.purge(n));body.replaceChildren();
    for(const t of available){const b=el("button",t===tab?"active":"",t);b.setAttribute("aria-pressed",String(t===tab));b.onclick=()=>select(t);tabs.append(b);}
    if(tab==="SQL"){body.append(codeBlock(m.sql));right.append(button("Copy",()=>copy(m.sql),"ghost small","copy"),button("SQL file",()=>download(cid,idx,"sql"),"secondary small","download"));}
    if(tab==="Table"){body.append(tableView(m.table));right.append(button("CSV",()=>download(cid,idx,"csv"),"secondary small","download"),button("Excel",()=>download(cid,idx,"xlsx"),"secondary small","download"));}
    if(tab==="Chart"){const chooser=el("select","select-small");chooser.setAttribute("aria-label","Chart type");for(const t of m.chart_types){const o=el("option","",t);o.value=t;chooser.append(o);}chooser.value=prefs.kind;const host=el("div","chart-host");host.append(el("div","chart-error","Loading chart…"));body.append(host);chooser.onchange=()=>{prefs.kind=chooser.value;drawChart(host,cid,idx,prefs.kind);};right.append(chooser,button("HTML",()=>download(cid,idx,"html",prefs.kind),"secondary small","download"));requestAnimationFrame(()=>drawChart(host,cid,idx,prefs.kind));}
  }
  select(prefs.tab);return panel;
}
function renderMessages(){
  const area=$("messages");area.querySelectorAll(".js-plotly-plot").forEach(n=>window.Plotly?.purge(n));area.replaceChildren();
  if(area.hidden)return;
  const cid=state.active.id, messages=state.active.messages;
  if(state.active.dataset_names?.length&&!hasData())area.append(el("p","metadata","Previous data is not connected. Reconnect the source to run new queries."));
  messages.forEach((m,idx)=>{
    if(m.role==="user"){const row=el("div","message user-message");row.append(el("div","user-bubble",m.content));area.append(row);return;}
    const [wrap,content]=assistantFrame();
    if(m.error){content.append(el("div","error-box",m.error));if(m.sql)content.append(details("Last attempted SQL",codeBlock(m.sql)));if(idx===messages.length-1&&!busy)content.append(button("Retry",()=>submit(true),"secondary small","refresh"));}
    else{
      const scalar=m.kpis?.length&&m.table?.data?.length===1;
      if(m.insight&&!scalar)content.append(prose(m.insight));
      if(m.table||m.sql||m.kpis?.length)content.append(resultPanel(m,cid,idx));
      if(scalar&&m.insight){const text=m.insight.replace(/\*\*/g,"");if(!m.kpis.every(k=>text.includes(k.value)))content.append(prose(m.insight));}
      if(m.queries?.length){const group=el("div");for(const q of m.queries){const b=el("div");b.append(codeBlock(q.sql));if(q.table)b.append(tableView(q.table));group.append(details(q.title,b));}content.append(group);}
      if(!m.executed&&m.sql){const active=m.source_id===state.data.source_id;const run=button("Run SQL",async()=>{run.disabled=true;run.textContent="Running…";await mutate("result/"+encodeURIComponent(cid)+"/"+idx+"/run",{});},"primary small","play");run.disabled=busy||!active;const bar=el("div","actions");bar.append(run,el("span","metadata",active?"Review the validated read-only query before execution.":"Reconnect and regenerate this query for the current source."));content.append(bar);}
      const meta=[];if(m.row_count!==null&&m.row_count!==undefined){const rc=Number(m.row_count);meta.push(formatNum(m.row_count)+(m.truncated?"+":"")+" "+(rc===1&&!m.truncated?"row":"rows"));}if(m.cached)meta.push("Cached");else if(m.exec_ms!==null&&m.exec_ms!==undefined)meta.push(formatNum(m.exec_ms)+" ms");if(m.retries)meta.push(m.retries+" "+(m.retries===1?"correction":"corrections"));
      if(meta.length)content.append(el("div","metadata",meta.join(" · ")));
      if(!m.insight&&!m.sql&&!m.table&&!m.queries?.length)content.append(prose("No rows or explanation were returned."));
    }
    const notes=[...(m.warnings||[]).map(n=>"Warning: "+n),...(m.assumptions||[]).map(n=>"Assumption: "+n),...(m.verification?.notes||[]),...(m.steps||[]),...(m.attempts||[]).map(a=>"Attempt "+a.attempt+": "+a.error)];
    if(m.ai_calls)notes.push("AI calls: "+m.ai_calls+" · Tokens: "+(m.token_usage?.total_tokens||0));
    if(notes.length||m.plan_notes){const b=el("div","details-body");for(const item of notes)b.append(el("p","",item));if(m.plan_notes)b.append(codeBlock(m.plan_notes));content.append(details("Details & validation",b));}
    area.append(wrap);
  });
  if(busy){const [wrap,content]=assistantFrame(),line=el("div","loading-line");line.append(el("span","spinner"),el("span","",state.job.status));line.lastChild.id="job-status";content.append(line);area.append(wrap);}
  else if(messages.at(-1)?.role==="user"){const [wrap,content]=assistantFrame();content.append(el("div","error-box","No assistant response was recorded for this question."),button("Run question",()=>submit(true),"secondary small","play"));area.append(wrap);}
}
function schedulePoll(){
  clearTimeout(pollTimer);pollTimer=setTimeout(async()=>{
    try{const d=await api("status");if(d.job){state.job=d.job;if($("job-status"))$("job-status").textContent=d.job.status;schedulePoll();}
    else{state=await api("state");render(true);$("question").focus();}}
    catch(e){if($("job-status"))$("job-status").textContent="Connection interrupted. Reconnecting…";schedulePoll();}
  },900);
}
async function submit(retry=false){
  if(busy)return;
  if(!hasData()){openSources("Upload files");return;}
  const q=$("question").value.trim();if(!retry&&!q)return;
  busy=true;renderShell();
  try{state=await api("ask",{question:q,mode,retry});if(!retry){$("question").value="";resizeQuestion();}render(true);}
  catch(e){busy=false;renderShell();toast(e.message);}
}
function resizeQuestion(){$("question").style.height="auto";$("question").style.height=Math.min($("question").scrollHeight,180)+"px";updateSend();}
function openDialog(title,subtitle,tabs,selected,renderer){
  $("dialog-title").textContent=title;$("dialog-subtitle").textContent=subtitle;feedback();
  const nav=el("div","tabs dialog-tabs"),panel=el("div","dialog-panel");
  $("dialog-content").replaceChildren(nav,panel);
  function show(tab){dialogTab=tab;feedback();nav.replaceChildren();for(const t of tabs){const b=el("button",t===tab?"active":"",t);b.setAttribute("aria-pressed",String(t===tab));b.onclick=()=>show(t);nav.append(b);}panel.replaceChildren();renderer(tab,panel);}
  show(selected);if(!$("modal").open)$("modal").showModal();
}
function field(label,value="",opts={}){
  const l=el("label","field"),caption=el("span","",label),input=el(opts.type==="select"?"select":opts.type==="textarea"?"textarea":"input");
  if(opts.type==="select"){for(const entry of opts.options||[]){const [id,txt]=Array.isArray(entry)?entry:[entry,entry];const o=el("option","",txt);o.value=id;input.append(o);}}
  else if(opts.type!=="textarea")input.type=opts.type||"text";
  if(opts.placeholder)input.placeholder=opts.placeholder;
  if(opts.min!==undefined)input.min=opts.min;if(opts.max!==undefined)input.max=opts.max;
  if(opts.autocomplete)input.autocomplete=opts.autocomplete;
  input.value=value??"";l.append(caption,input);if(opts.help)l.append(el("small","",opts.help));return [l,input];
}
function check(label,description,value){const l=el("label","check-row"),i=el("input");i.type="checkbox";i.checked=value;const d=el("div");d.append(el("strong","",label));if(description)d.append(el("p","",description));l.append(i,d);return [l,i];}
async function modalWork(panel,label,fn){
  const controls=Array.from(panel.querySelectorAll("button,input,select,textarea")),initial=controls.map(n=>n.disabled);
  controls.forEach(n=>n.disabled=true);feedback(label);
  try{await fn();}catch(e){feedback(e.message,true);}finally{controls.forEach((n,i)=>n.disabled=initial[i]);}
}
function openSources(tab="Connected",preview=null){
  if(busy)return;closeMobile();
  openDialog("Data sources","Connect and inspect the data available to your SQL workspace.",["Connected","Upload files","Connect database"],tab,(t,panel)=>{
    if(t==="Upload files"){uploadPanel(panel);return;}if(t==="Connect database"){databasePanel(panel);return;}connectedPanel(panel,preview);
  });
}
function uploadPanel(panel){
  const wrap=el("div","form"),drop=el("label","drop-area"),input=el("input");input.type="file";input.multiple=true;input.accept=".csv,.tsv,.xlsx,.xls,.json,.parquet";input.setAttribute("aria-label","Choose dataset files");
  drop.append(icon("upload"),el("strong","","Choose files or drag them here"),el("span","muted","CSV, TSV, Excel, JSON or Parquet · 100 MB per file"),input);
  const list=el("div","file-list");let files=[];const [replace,rep]=check("Replace current data","Otherwise, new tables are added to uploaded files. A database connection will be replaced.",false);
  const load=button("Load files",()=>modalWork(panel,"Loading files…",async()=>{const data=new FormData();files.forEach(f=>data.append("files",f));data.append("replace",String(rep.checked));state=await api("upload",data);render();openSources("Connected");feedback("Data loaded successfully.");}),"primary","upload");load.disabled=true;
  function showFiles(){list.replaceChildren();for(const f of files){const row=el("div","file-chip");row.append(icon("file"),el("span","truncate",f.name),el("span","muted",(f.size/1024).toFixed(1)+" KB"));list.append(row);}load.disabled=!files.length;}
  input.onchange=()=>{files=Array.from(input.files);showFiles();};drop.ondragover=e=>{e.preventDefault();drop.classList.add("drag");};drop.ondragleave=()=>drop.classList.remove("drag");drop.ondrop=e=>{e.preventDefault();drop.classList.remove("drag");files=Array.from(e.dataTransfer.files);showFiles();};
  const actions=el("div","form-actions");actions.append(load);wrap.append(drop,list,replace,actions);panel.append(wrap);
}
function connectedPanel(panel,preview){
  const names=Object.keys(state.data.tables);
  if(!names.length){panel.append(el("p","muted","No tables connected. Upload a dataset or connect a database to get started."));const a=el("div","actions");a.append(button("Upload files",()=>openSources("Upload files"),"primary","upload"),button("Connect database",()=>openSources("Connect database"),"secondary","database"));panel.append(a);return;}
  panel.append(el("h3","",state.data.label+" · "+state.data.dialect.toUpperCase()),el("p","muted",names.length+" table(s) · Read-only queries"));
  const list=el("div","form-section"),detail=el("div");
  async function inspect(t){detail.replaceChildren(el("h3","",t),el("p","muted","Loading preview…"));try{const d=await api("preview?table="+encodeURIComponent(t));detail.replaceChildren(el("h3","",t));const box=el("div","table-detail");box.append(tableView({columns:["Column","Type","Key"],data:state.data.tables[t].map(c=>[c.column,c.type,c.primary_key?"Primary":""])}));detail.append(box);const prev=el("div","table-detail");prev.append(tableView(d));detail.append(el("p","metadata","First 25 rows"),prev);}catch(e){detail.append(el("p","error-box",e.message));}}
  for(const t of names){const row=el("div","table-item"),desc=el("div","description");desc.append(el("strong","",t),el("small","",(state.data.counts[t]!==undefined?formatNum(state.data.counts[t])+" rows · ":"")+state.data.tables[t].length+" columns"));row.append(icon("table"),desc,button("Inspect",()=>inspect(t),"secondary small"));if(!state.data.database)row.append(iconButton("trash","Remove "+t,()=>confirmDialog("Remove table?","The uploaded table will be disconnected.",null,"Remove",async()=>{if(await mutate("source/remove",{table:t}))openSources("Connected");})));list.append(row);}
  const actions=el("div","form-actions");actions.append(button("Disconnect all",()=>confirmDialog("Disconnect data?","Conversation history remains saved locally.",null,"Disconnect",async()=>{if(await mutate("source/remove",{}))openSources("Connected");}),"secondary"),button("Add data",()=>openSources("Upload files"),"primary","plus"));panel.append(list,actions,detail);
  if(state.data.relationships.length){const b=el("div","details-body");for(const r of state.data.relationships)b.append(el("p","",r.from_table+"."+r.from_column+" = "+r.to_table+"."+r.to_column+" · "+r.kind));panel.append(details("Relationships ("+state.data.relationships.length+")",b));}
  if(preview&&names.includes(preview))inspect(preview);
}
function databasePanel(panel){
  const form=el("div","form"),[type,select]=field("Database","sqlite",{type:"select",options:[["sqlite","SQLite"],["duckdb","DuckDB"],["postgresql","PostgreSQL"],["mysql","MySQL"],["mssql","SQL Server"]]}),fields=el("div","form");form.append(type,fields);
  let config={};function draw(){fields.replaceChildren();config={};const add=(label,key,value="",opts={})=>{const [l,i]=field(label,value,opts);fields.append(l);config[key]=i;};
    if(["sqlite","duckdb"].includes(select.value))add("Local database file path","path","",{placeholder:"C:/data/sales.db"});
    else{add("Host","host","localhost");add("Port","port",({postgresql:5432,mysql:3306,mssql:1433})[select.value],{type:"number"});add("Database name","database");add("Read-only username","username");add("Password","password","",{type:"password",autocomplete:"new-password"});if(select.value==="mssql")add("ODBC driver","odbc_driver","ODBC Driver 17 for SQL Server");}}
  select.onchange=draw;draw();const a=el("div","form-actions");a.append(button("Test & connect",()=>modalWork(panel,"Connecting to database…",async()=>{state=await api("database",{type:select.value,config:Object.fromEntries(Object.entries(config).map(([k,i])=>[k,i.value]))});render();openSources("Connected");feedback("Database connected.");}),"primary"));form.append(el("p","muted","Use read-only credentials. Database passwords are not saved to disk."),a);panel.append(form);
}
function openSettings(tab="AI providers"){
  if(busy)return;closeMobile();
  openDialog("Settings","Manage your agent and local workspace.",["AI providers","Privacy","Appearance","Glossary","Advanced"],tab,(t,panel)=>{
    if(t==="AI providers")providerPanel(panel);
    else if(t==="Privacy")privacyPanel(panel);
    else if(t==="Appearance")appearancePanel(panel);
    else if(t==="Glossary")glossaryPanel(panel);
    else advancedPanel(panel);
  });
}
function providerPanel(panel){
  const form=el("div","form");const [pLabel,pick]=field("AI provider",state.provider.id,{type:"select",options:state.providers.map(p=>[p.id,p.name])});
  const body=el("div","form");form.append(pLabel,body);panel.append(form);
  let generation=0;
  function populate(cfg){
    body.replaceChildren();const [keyLabel,key]=field(cfg.requires_key?"API key":"API key (optional)","",{type:"password",autocomplete:"new-password",placeholder:cfg.has_key?"Saved locally — leave blank to keep":"Enter API key",help:"Saved in the local .env file. Existing keys are never sent back to the browser."});
    const [urlLabel,url]=field("Base URL",cfg.base_url,{placeholder:"https://your-endpoint/v1"});
    const [modelLabel,model]=field("Model ID",cfg.model,{placeholder:"Select or enter a model ID"});
    const [discoverLabel,discover]=field("Available models","",{type:"select",options:[["","Choose a discovered model"],...(cfg.models||[]).map(x=>[x,x])]});
    discover.onchange=()=>{if(discover.value)model.value=discover.value;};
    const data=action=>({id:cfg.id,action,key:key.value,base_url:url.value,model:model.value});
    const tools=el("div","actions");
    tools.append(button("Refresh models",()=>modalWork(panel,"Fetching available models…",async()=>{const res=await api("provider",data("discover"));discover.replaceChildren(el("option","","Choose a discovered model"));discover.firstChild.value="";for(const m of res.models){const o=el("option","",m);o.value=m;discover.append(o);}if(!model.value&&res.models.length){model.value=res.models[0];discover.value=res.models[0];}feedback(res.models.length+" models found. Select one or enter a model ID.");}),"secondary","refresh"),
      button("Test connection",()=>modalWork(panel,"Testing connection…",async()=>{const r=await api("provider",data("test"));feedback(r.message,!r.ok);}),"secondary"));
    const footer=el("div","form-actions");
    const remove=button("Remove saved key",()=>confirmDialog("Remove API key?","The saved key for "+cfg.name+" will be removed from this device.",null,"Remove",()=>modalWork(panel,"Removing key…",async()=>{const r=await api("provider",data("remove"));key.value="";state=await api("state");render();populate(r);feedback("Saved key removed.");})),"danger-ghost");
    remove.disabled=!cfg.has_key;footer.append(remove,el("span","spacer"),button("Save configuration",()=>modalWork(panel,"Saving configuration…",async()=>{state=await api("provider",data("save"));render();populate(state.provider);feedback("Configuration saved locally.");}),"primary","check"));
    body.append(keyLabel,urlLabel,modelLabel,discoverLabel,tools,footer);
  }
  pick.onchange=async()=>{const n=++generation;body.replaceChildren(el("p","muted","Loading provider…"));try{const cfg=await api("provider/"+encodeURIComponent(pick.value));if(n===generation)populate(cfg);}catch(e){feedback(e.message,true);}};
  populate(state.provider);
}
function privacyPanel(panel){
  panel.append(el("p","muted","Cloud AI receives your questions and enabled context. Uploaded files and raw results stay local unless you enable sharing. Conversation history is stored on this device."));
  const form=el("div","form-section"),checks={};for(const [k,title,desc] of [["share_schema","Share schema metadata","Table names, column names, types and keys used to generate SQL."],["share_samples","Share sample values","Send up to three sample values per column to improve filtering."],["share_results","Share query results","Allow the AI provider to explain returned rows. Otherwise summaries are generated locally."]]){const [l,i]=check(title,desc,state.privacy[k]);form.append(l);checks[k]=i;}
  const a=el("div","form-actions");a.append(button("Clear chat history",()=>confirmDialog("Clear all chats?","All saved conversations will be deleted from this device.",null,"Delete",async()=>{if(await chatAction("clear"))feedback("Chat history cleared.");}),"danger"),el("span","spacer"),button("Save preferences",()=>modalWork(panel,"Saving…",async()=>{state=await api("preferences",{privacy:Object.fromEntries(Object.entries(checks).map(([k,i])=>[k,i.checked]))});render();feedback("Privacy preferences saved.");}),"primary"));panel.append(form,a);
}
function appearancePanel(panel){const [l,i]=field("Theme",state.theme,{type:"select",options:[["light","Light"],["dark","Dark"]]});panel.append(l);i.onchange=async()=>{if(await mutate("preferences",{theme:i.value}))feedback("Theme saved.");};}
function glossaryPanel(panel){
  if(!hasData()){panel.append(el("p","muted","Connect a data source before adding business definitions."));return;}
  panel.append(el("p","muted","Define business terms for this data source. Expressions are validated before use in generated SQL."));
  for(const [i,g] of state.glossary.entries()){const row=el("div","table-item"),d=el("div","description");d.append(el("strong","",g.term),el("small","",g.expression||g.description||"Business term"));row.append(d,iconButton("trash","Remove "+g.term,async()=>{if(await mutate("glossary",{action:"remove",index:i}))openSettings("Glossary");}));panel.append(row);}
  const form=el("div","form form-section"),inputs={};for(const [label,k] of [["Business term","term"],["SQL expression (optional)","expression"],["Preferred date column (optional)","preferred_date_col"],["Description (optional)","description"]]){const [l,i]=field(label,"");form.append(l);inputs[k]=i;}
  form.append(button("Add definition",()=>modalWork(panel,"Validating…",async()=>{state=await api("glossary",Object.fromEntries(Object.entries(inputs).map(([k,i])=>[k,i.value])));render();openSettings("Glossary");feedback("Definition added.");}),"primary","plus"));panel.append(form);
}
function advancedPanel(panel){
  const form=el("div","form"),[a,cache]=check("Enable local query cache","DuckDB and SQLite only.",state.query_settings.enable_cache),[b,plan]=check("Inspect complex query plans","Run a non-executing EXPLAIN when appropriate.",state.query_settings.run_explain),[c,ttl]=field("Remote cache TTL (seconds)",state.query_settings.remote_cache_ttl,{type:"number",min:0,max:300}),[d,max]=field("Maximum linked schema tables",state.query_settings.max_schema_tables,{type:"number",min:3,max:30});
  const actions=el("div","form-actions");actions.append(button("Clear caches",async()=>{if(await mutate("preferences",{clear_cache:true}))feedback("Local caches cleared.");},"secondary"),button("Save settings",()=>modalWork(panel,"Saving…",async()=>{state=await api("preferences",{query_settings:{enable_cache:cache.checked,run_explain:plan.checked,remote_cache_ttl:Number(ttl.value),max_schema_tables:Number(max.value)}});render();feedback("Query settings saved.");}),"primary"));form.append(a,b,c,d,actions);panel.append(form);
}
mountIcons();
$("question").addEventListener("input",resizeQuestion);
$("question").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit();}});
$("composer").onsubmit=e=>{e.preventDefault();submit();};
document.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>{mode=b.dataset.mode;renderShell();});
$("search").oninput=()=>state&&renderHistory();
$("new-chat").onclick=async()=>{await chatAction("new");closeMobile();$("question").focus();};
$("theme-toggle").onclick=()=>mutate("preferences",{theme:state.theme==="dark"?"light":"dark"});
$("settings-nav").onclick=()=>openSettings();$("model-button").onclick=()=>openSettings();
$("data-nav").onclick=()=>openSources();$("data-top").onclick=()=>openSources();
$("attach").onclick=()=>openSources("Upload files");$("connect-welcome").onclick=()=>openSources("Upload files");
$("open-sidebar").onclick=()=>setSidebar(true);$("collapse-sidebar").onclick=()=>setSidebar(false);$("scrim").onclick=()=>setSidebar(false);
$("close-modal").onclick=()=>$("modal").close();$("confirm-cancel").onclick=()=>$("confirm").close();
document.addEventListener("click",e=>{if(menu&&!menu.contains(e.target)&&!e.target.closest('[aria-label="Chat options"]'))closeMenu();});
document.addEventListener("keydown",e=>{if(e.key==="Escape")closeMenu();if(e.altKey&&e.key.toLowerCase()==="n"&&!busy&&state){e.preventDefault();chatAction("new");}});
(async()=>{try{state=await api("state");render(true);}catch(e){toast("Could not reach the local app. Restart the Python server and reload.");$("workspace-body").setAttribute("aria-busy","false");}})();

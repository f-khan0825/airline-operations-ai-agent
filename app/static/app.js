"use strict";
const $ = (id) => document.getElementById(id);
const html = (value) => String(value ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
const labels = {delayed:"Delayed",damaged:"Damaged",unlocated:"Unlocated",located:"Located",pending:"Pending review",approved:"Approved",rejected:"Rejected",executed:"Executed"};
const badge = (status) => '<span class="badge '+html(status)+'">'+html(labels[status] || status)+'</span>';
const date = (s) => s ? new Date(s).toLocaleString(undefined,{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}) : "";
const state = {cases:[],proposals:[],policies:[],caseId:null,proposalId:null,view:"workbench",busy:false,auditVersion:0,initialized:false};
const info = {
  workbench:["Case workbench","Baggage workbench","Review cases and coordinate AI-assisted resolutions."],
  approvals:["Approval queue","Approval queue","Review, approve, and track proposed baggage operations tasks."],
  policies:["Policy library","Policy library","Reference the fictional policies that ground AI recommendations."]
};

async function api(path, options={}) {
  const response = await fetch(path, { ...options, headers: {"Content-Type":"application/json", ...(options.headers || {})} });
  const data = await response.json().catch(()=>({}));
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "Request failed ("+response.status+").";
    throw new Error(detail);
  }
  return data;
}
const post = (path, body) => api(path,{method:"POST",body:JSON.stringify(body)});
const selectedCase = () => state.cases.find(c=>c.case_id===state.caseId);
const caseProposals = () => state.proposals.filter(p=>p.case_id===state.caseId);
const currentProposal = () => caseProposals().find(p=>p.proposal_id===state.proposalId) || caseProposals()[0];
function notify(message,kind="success") {
  $("notice").hidden = !message;
  $("notice").className = "notice "+kind;
  $("notice").textContent = message;
}
function connection(ok) {
  $("connection").className = "connection "+(ok?"online":"offline");
  $("connection").innerHTML = "<i></i>"+(ok?"API connected":"API unavailable");
}
function metrics() {
  const values = [
    ["▤","Open cases",state.cases.length,""],
    ["!","Unlocated bags",state.cases.filter(c=>c.status==="unlocated").length,"red"],
    ["◷","Pending reviews",state.proposals.filter(p=>p.status==="pending").length,"amber"],
    ["✓","Simulated tasks",state.proposals.filter(p=>p.status==="executed").length,"green"]
  ];
  $("nav-count").textContent = values[2][2];
  $("metrics").innerHTML = values.map(([icon,label,count,color])=>'<div class="metric"><div class="metric-icon '+color+'" aria-hidden="true">'+icon+'</div><div><label>'+label+'</label><strong>'+count+'</strong></div></div>').join("");
}
function renderQueue() {
  const query = $("case-search").value.toLowerCase().trim();
  const filter = $("status-filter").value;
  const cases = state.cases.filter(c=>(!filter || c.status===filter) && [c.case_id,c.route,c.bag_tag,c.last_known_location].join(" ").toLowerCase().includes(query));
  $("queue-count").textContent = cases.length+" of "+state.cases.length+" cases";
  $("case-list").innerHTML = cases.length ? cases.map(c=>'<button class="case-row '+(state.caseId===c.case_id?"selected":"")+'" data-case="'+html(c.case_id)+'" aria-pressed="'+(state.caseId===c.case_id)+'"><div class="case-top"><span class="case-id">'+html(c.case_id)+'</span>'+badge(c.status)+'</div><div class="case-route"><strong>'+html(c.route)+'</strong><span class="case-time">'+html(c.hours_since_report)+'h open</span></div><div class="case-where">'+html(c.last_known_location)+'</div></button>').join("") : '<div class="empty">No cases match your filters.</div>';
}
function detail() {
  const c = selectedCase();
  if (!c) {
    $("case-detail").innerHTML = '<div class="empty">Select a case to get started.</div>';
    return;
  }
  const [from,to] = c.route.split("→").map(x=>x.trim());
  $("case-detail").innerHTML = '<div class="detail-title"><div><div class="eyebrow">Baggage incident</div><h2>'+html(c.case_id)+'</h2></div>'+badge(c.status)+'</div><div class="route-line"><div class="airport"><strong>'+html(from)+'</strong><span>ORIGIN</span></div><div class="route-track"></div><div class="airport"><strong>'+html(to)+'</strong><span>DESTINATION</span></div></div><div class="case-fields"><div class="field"><label>Bag tag</label><strong>'+html(c.bag_tag)+'</strong></div><div class="field"><label>Time since report</label><strong>'+html(c.hours_since_report)+' hours</strong></div><div class="field"><label>Last known location</label><strong>'+html(c.last_known_location)+'</strong></div></div><div class="notes">'+html(c.notes)+'</div>';
}
function renderResult() {
  $("analyze-btn").disabled = state.busy || !selectedCase();
  $("analyze-btn").textContent = state.busy ? "Working…" : "✦  Analyze case";
  const p = currentProposal();
  $("audit-panel").hidden = !p;
  if (!p) {
    $("analysis-result").innerHTML = state.busy ? '<div class="loading"><span class="spinner"></span>Looking up the case and searching policies…</div>' : '<div class="empty"><div class="empty-icon">✦</div><strong>No recommendation yet</strong>Analyze this case to get a policy-grounded next step for review.</div>';
    return;
  }
  state.proposalId = p.proposal_id;
  const r = p.recommendation;
  const proposals = caseProposals();
  const chooser = proposals.length>1 ? '<label class="small" for="proposal-select">Recommendation history</label><select id="proposal-select">'+proposals.map(x=>'<option value="'+html(x.proposal_id)+'" '+(x.proposal_id===p.proposal_id?"selected":"")+'>'+html(date(x.created_at))+' · '+html(labels[x.status])+'</option>').join("")+'</select>' : "";
  let controls = "";
  if (p.status==="pending") {
    controls = '<div class="review-fields"><div><label for="reviewer">Reviewer (demo identity)</label><input id="reviewer" maxlength="80" value="demo-reviewer"></div><div><label for="review-note">Review note</label><textarea id="review-note" rows="2" maxlength="500" placeholder="Optional reason for your decision"></textarea></div></div><div class="button-row"><button class="button reject" data-decision="reject">Reject</button><button class="button approve" data-decision="approve">✓ Approve proposal</button></div>';
  } else if (p.status==="approved") {
    controls = '<div class="review-fields"><div><label for="operator">Operator (demo identity)</label><input id="operator" value="demo-operator" maxlength="80"></div></div><div class="button-row"><button class="button primary" data-execute="true">Execute simulated task</button></div>';
  } else if (p.status==="executed") {
    controls = '<div class="notice success">✓ Simulated task created locally. No external action occurred.</div><p class="small">Task ID: '+html(p.simulated_task?.task_id)+'</p>';
  } else {
    controls = '<div class="notice">Proposal rejected. No action was taken.</div>';
  }
  $("analysis-result").innerHTML = chooser+'<div class="section-title" style="margin-top:12px"><h3>Agent recommendation</h3>'+badge(p.status)+'</div>'+(state.busy?'<div class="loading"><span class="spinner"></span>Processing request…</div>':'')+'<div class="result-copy"><h4>Case summary</h4><p>'+html(r.summary)+'</p><div class="recommendation"><h4>Recommended next step</h4><p>'+html(r.recommended_action)+'</p></div><h4>Rationale</h4><p>'+html(r.rationale)+'</p><h4>Policy evidence</h4>'+r.citations.map(c=>'<details class="policy-cite"><summary>'+html(c.policy_id)+' · '+html(c.title)+'</summary><p>'+html(c.text)+'</p></details>').join("")+'</div><div class="review-box"><div class="section-title"><h3>Human review</h3>'+badge(p.status)+'</div><div class="planned-action"><strong>Simulated task</strong>'+html(p.planned_action)+'</div>'+controls+'<p class="small">This application only creates local simulation tasks; it does not contact customers or airlines.</p></div>';
  if(state.busy) $("analysis-result").querySelectorAll("button, input, textarea, select").forEach(el=>el.disabled=true);
}
async function renderAudit() {
  const p = currentProposal();
  const version = ++state.auditVersion;
  if (!p) {$("audit-panel").hidden=true;return;}
  $("audit-panel").hidden=false;
  $("audit-list").innerHTML = '<div class="loading"><span class="spinner"></span>Loading audit events…</div>';
  try {
    const events = await api("/proposals/"+encodeURIComponent(p.proposal_id)+"/audit");
    if (version!==state.auditVersion) return;
    const names = {proposal_created:"Recommendation created",approved:"Proposal approved",rejected:"Proposal rejected",simulation_executed:"Simulated task executed"};
    $("audit-list").innerHTML=events.map(e=>'<div class="audit-event"><span class="audit-dot"></span><div><strong>'+html(names[e.event_type]||e.event_type)+'</strong><p>'+html(e.note)+'</p><div class="audit-meta">'+html(e.actor)+' · '+html(date(e.occurred_at))+'</div></div></div>').join("") || '<div class="empty">No audit events.</div>';
  } catch(e) {
    if(version===state.auditVersion) $("audit-list").textContent=e.message;
  }
}
function renderApprovals(){
  const filter=$("approval-filter").value;
  const proposals=state.proposals.filter(p=>!filter||p.status===filter);
  $("approval-list").innerHTML=proposals.length?proposals.map(p=>'<div class="proposal-row"><div><h3>'+html(p.case_id)+badge(p.status)+'</h3><p>'+html(p.planned_action)+'</p><span class="small">'+html(date(p.created_at))+'</span></div><button class="button" data-open-proposal="'+html(p.proposal_id)+'">Review →</button></div>').join(""):'<div class="empty"><div class="empty-icon">✓</div><strong>No proposals found</strong>Analyze a baggage case to create a recommendation for review.</div>';
}
function renderPolicies(){
  $("policy-list").innerHTML=state.policies.map(p=>'<article class="panel policy-card"><div class="eyebrow">'+html(p.policy_id)+badge(p.category)+'</div><h2>'+html(p.title)+'</h2><p>'+html(p.text)+'</p></article>').join("") || '<div class="panel empty">No policies available.</div>';
}
function render(){
  metrics(); renderQueue(); detail(); renderResult(); renderApprovals(); renderPolicies(); renderAudit();
}
function setView(view){
  state.view=view;
  for(const key of Object.keys(info)) $(key).hidden=key!==view;
  document.querySelectorAll("[data-view]").forEach(el=>{el.classList.toggle("active",el.dataset.view===view);el.setAttribute("aria-current",el.dataset.view===view?"page":"false");});
  [$("breadcrumb").textContent,$("page-title").textContent,$("page-description").textContent]=info[view];
}
async function refresh(){
  try {
    const [cases,proposals,policies] = await Promise.all([api("/cases"),api("/proposals"),api("/policies")]);
    state.cases=cases;state.proposals=proposals;state.policies=policies;
    if(!state.caseId || !selectedCase()) state.caseId=cases[0]?.case_id || null;
    state.initialized=true;
    connection(true);render();
  } catch(e) {connection(false);notify("Unable to load operations data: "+e.message,"error");}
}
async function perform(operation,message,after){
  if(state.busy)return;
  state.busy=true;notify("","");renderResult();
  try{
    const result=await operation();
    if(after) after(result);
    await refresh();
    notify(message,"success");
  }catch(e){
    notify(e.message,"error");
    // Refresh status after a conflicting decision, without overwriting the error.
    if(state.initialized) await refresh();
  }finally{
    state.busy=false;renderResult();renderAudit();
  }
}
$("analysis-form").addEventListener("submit",e=>{
  e.preventDefault();
  if(!selectedCase()||state.busy)return;
  const caseId=state.caseId;
  const question=$("question").value.trim()||"What should the baggage operations team do next?";
  perform(()=>post("/agent/analyze",{case_id:caseId,question}),"AI recommendation created and queued for human review.",r=>{if(state.caseId===caseId)state.proposalId=r.proposal_id;});
});
$("case-search").addEventListener("input",renderQueue);
$("status-filter").addEventListener("change",renderQueue);
$("approval-filter").addEventListener("change",renderApprovals);
$("refresh").addEventListener("click",()=>{if(!state.busy){notify("","");refresh();}});
document.addEventListener("change",e=>{
  if(e.target.id==="proposal-select"){state.proposalId=e.target.value;renderResult();renderAudit();}
});
document.addEventListener("click",e=>{
  const button=e.target.closest("button");
  if(!button)return;
  if(button.dataset.view){setView(button.dataset.view);return;}
  if(button.dataset.case){state.caseId=button.dataset.case;state.proposalId=null;notify("","");renderQueue();detail();renderResult();renderAudit();return;}
  if(button.dataset.openProposal){
    const p=state.proposals.find(x=>x.proposal_id===button.dataset.openProposal);
    if(p){state.caseId=p.case_id;state.proposalId=p.proposal_id;setView("workbench");render();}return;
  }
  const p=currentProposal();
  if(!p||state.busy)return;
  if(button.dataset.decision){
    const reviewer=$("reviewer").value.trim(),note=$("review-note").value.trim();
    if(!reviewer){notify("Enter a demo reviewer name.","error");return;}
    const decision=button.dataset.decision;
    perform(()=>post("/proposals/"+encodeURIComponent(p.proposal_id)+"/decision",{decision,reviewer,note}),"Proposal "+(decision==="approve"?"approved":"rejected")+".");return;
  }
  if(button.dataset.execute){
    const operator=$("operator").value.trim();
    if(!operator){notify("Enter a demo operator name.","error");return;}
    perform(()=>post("/proposals/"+encodeURIComponent(p.proposal_id)+"/execute",{operator}),"Simulated task created. No external action was taken.");
  }
});
setView("workbench");
refresh();

"use strict";
(() => {
const DATA = JSON.parse(document.getElementById("evidence").textContent);
const T = DATA.tables;
const main = document.getElementById("content");
const nav = document.querySelector("#main-nav .frame");
const sections = {overview:"Overview",grounding:"Find objects",tracking:"Investigate tracking",design:"Compare designs",challenge:"Diagnostic challenge",results:"Results & reliability",components:"Components & files"};
const modes = {recorded:"Recorded investigation — original Claude calls already completed",fixed:"Recorded procedure — programmed checks",summary:"Archived results",now:"Computed now — deterministic check",synthetic:"Synthetic exercise"};
const names = {native:"Original boxes",single:"Claude · one model response",iterative:"Claude · inspection feedback",fixed2:"Always inspect both alternatives",conditional:"Conditional rule",fixed:"Programmed checklist",sam:"SAM2 refinement",dino:"Grounding DINO + SAM2",remove:"Removal checks",gate:"Overall qualification"};
const labels = {registration_only:"Registration persisted without a visible mask",restart_boundary:"Restart blocked at the boundary test",neither_route:"Neither method produced a mask between updates",both_routes:"Both methods produced a mask between updates",route_A_only:"Only method A produced a mask",route_B_only:"Only method B produced a mask",other_restart_failure:"Restart failed for another recorded reason",removal_failure:"Removal failed",registration_and_visibility:"Registration and visibility both persisted",neither_property:"Neither registration nor visibility persisted",visibility_only:"Visibility persisted without registration",mixed_routes:"The two saved configurations gave different results",needs_human:"Human review requested"};
const tools = {inspect_continuity_A:"method A’s continuity",inspect_continuity_B:"method B’s continuity",inspect_probe_steps:"restart probe steps",inspect_restart:"restart checks",inspect_removal:"removal checks",inspect_gate:"the qualification gate"};
const caseQuestions = {R01:"What blocked tracker qualification?",R02:"Does a registered ID still have a visible middle-frame location?",R03:"Did either method retain a visible mask in window 1?",R04:"Did either method retain a visible mask in window 2?",R05:"Did either method retain a visible mask in window 3?"};
const arms={A:["Named command","Claude"],B:["Menu number","Claude"],C:["Named command","Python"],D:["Menu number","Python"],F:["Ordered inspections","Python checklist"]};
const filters={all:"All trials",technical:"Completed without a recorded execution failure",format:"No invalid response format or menu choice",evidence:"Collected all required evidence",correct:"Returned the correct diagnosis",abstain:"Justified abstention",support:"Supported conclusion",invalid:"Invalid response format or menu choice"};
const state={};
let page,params,lastPage;
const escape = v => String(v ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const yes = x => x === true || String(x).toLowerCase()==="true" || x==="PASS";
const n = x => x===""||x==null ? "—":escape(x);
const js = x => escape(JSON.stringify(x,null,2));
const readable = s => labels[s] || names[s] || tools[s] || (s?String(s).replaceAll("_"," "):"Unresolved");
const head=(tag,title,body)=>`<header class="page-title"><p class="eyebrow">${tag}</p><h1>${title}</h1><p class="lede">${body}</p></header>`;
const tag=(x,amber=false)=>`<span class="chip${amber?" amber":""}">${escape(x)}</span>`;
const section=(title,desc,body,id="")=>`<section class="segment"${id?' id="'+id+'"':""}><div class="section-head"><h2>${title}</h2></div>${desc?`<p class="muted" style="margin:-4px 0 13px">${desc}</p>`:""}${body}</section>`;
const table=(headers,rows)=>`<div class="table-scroll"><table><thead><tr>${headers.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map((v,i)=>i===0?`<th scope="row">${v}</th>`:`<td>${v}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const raw=(x,title="Technical details")=>`<details class="data-box"><summary>${escape(title)}</summary><pre>${js(x)}</pre></details>`;
const note=(x,warn=false)=>`<div class="evidencenote${warn?" warn":""}">${x}</div>`;
const route=(pg,args={})=>"#"+pg+(Object.keys(args).length?"?"+new URLSearchParams(args).toString():"");
const link=(pg,args,title,cls="")=>`<a href="${escape(route(pg,args))}" class="${cls}">${title}</a>`;
const btn=(act,title,cls="",extra="")=>`<button type="button" data-do="${act}" class="${cls}" ${extra}>${title}</button>`;
const option=(v,label,selected)=>`<option value="${escape(v)}"${v===selected?" selected":""}>${escape(label)}</option>`;
const select=(id,label,choices,value)=>`<label>${label}<select data-select="${id}" id="sel-${id}">${choices.map(c=>option(c[0],c[1],value)).join("")}</select></label>`;
function cite(file,filter,key){
 const proto=file.startsWith("overnight/")?DATA.originalVerification.protocol_sha256:file.startsWith("rich/")?getTrace("R02/iterative").protocol_sha256:getTrace("C03/iterative").protocol_sha256;
 return `<div class="source"><span>Source · ${escape(file)}. ${escape(filter)}</span> ${key?btn("exporttable","Download records","textbtn",`data-key="${escape(key)}"`):""}
 <details><summary>Source and calculation</summary><p>The runner reads <code>${escape(file)}</code> in <code>demo/export_evidence.py</code>. Reproduce the numerical checks with <code>python3 demo/demo.py verify --data-only</code>.</p><pre>${js({filter,source_sha256:DATA.sources[file],protocol_sha256:proto})}</pre></details></div>`;
}
const technical=(id,label)=>link("components",{component:id},label);
const facts=pairs=>`<dl class="keyfacts">${pairs.map(([k,v])=>`<div><dt>${escape(k)}</dt><dd>${escape(v ?? "Unavailable")}</dd></div>`).join("")}</dl>`;
const boolText = v => v===""||v==null?"Unscored":yes(v)?"Yes":"No";
const fields=(options)=>Object.fromEntries(Object.entries(options).filter(([k,v])=>v!==undefined&&v!==null));
const stats = rows => [rows.filter(x=>yes(x.supported_success)).length,rows.length];
const sum = (rows,key) => rows.reduce((a,b)=>a+(Number(b[key])||0),0);
function parse(){
 const [s="",q=""] = location.hash.slice(1).split("?");
 page = Object.hasOwn(sections,s)?s:"overview";
 params = new URLSearchParams(q);
}
function go(pg,args={},scroll=false) {
 const hash = route(pg,args);
 if(location.hash!==hash){history.pushState(null,"",hash);}
 render(scroll);
}
function currentArgs(update={}) {return {...Object.fromEntries(params),...update};}
function boundedValue(value,choices,def){return choices.includes(value)?value:def;}
function getStep(tr){const s=Number(params.get("step")||0); return Number.isInteger(s)?Math.max(0,Math.min(tr.events.length,s)):0;}
function getTrace(key){return DATA.traces[key];}
const traceCases=()=>Object.keys(DATA.traces);
const traceLinks={C03:"grounding",C01:"grounding",C09:"tracking",R01:"tracking",R02:"tracking",R03:"tracking"};
function traceLink(key,step=0,label="Open recorded steps",cls=""){
 const id=key.split("/")[0];if(key.startsWith("T"))return link("design",{trace:key,step},label,cls);
 if(key.match(/^S\d{3}$/))return link("results",{tab:"archive",trace:key,step},label,cls);
 return link(traceLinks[id]||"results",id==="C09"?{case:"R01",trace:key,step}:{case:id,trace:key,step},label,cls);
}
function darkTimeline(){
 const steps=getTrace("R02/iterative").events;
 const fs=steps.find(e=>e.tool==="inspect_continuity_A" && e.event==="feedback").observation.frames;
 return `<figure class="evidence-figure"><div class="eyebrow-light">One three-frame tracking example</div><h3>The frame between updates</h3><div class="mini-grid"><span></span>${fs.map((f,i)=>`<span class="head ${i===1?"off":""}">F${f.frame}</span>`).join("")}<span class="rowlab">Registered IDs</span>${fs.map((f,i)=>`<span class="val ${i===1?"off":""}">${f.active_registration_count}</span>`).join("")}<span class="rowlab">Visible masks</span>${fs.map((f,i)=>`<span class="val ${i===1?"off absent":""}">${f.visible_count}</span>`).join("")}</div><figcaption class="figure-foot">Both saved tracker configurations retained one ID in frame 1. <b>The visible-mask count was zero in that frame.</b></figcaption></figure>`;
}
const compNames=["Evidence adapter","Claude planner","Python controller","Vision inspection","Feedback & state","Final decision","Independent evaluator"];
const compIds=["adapter","planner","controller","inspection","feedback","final","evaluator"];
function flow(active=""){
 return `<div class="flow" aria-label="Investigation workflow">${compNames.map((name,i)=>link("components",{component:compIds[i]},`<small>${i<3?"Inspect":i<5?"Observe":"Assess"}</small>${name}`,compIds[i]===active?"current":"")).join("")}</div><p class="flow-note">After an inspection, the controller adds the observation to the next request. The loop ends when a decision is reached, a response fails validation, or the budget is spent.</p>`;
}
function overview(){return `<div class="hero"><div><div class="eyebrow">Grounding-first industrial safety reasoning</div><h1>Can we trust the track?</h1><p class="lede">A rule about a worker approaching a forklift depends on knowing where both are between detections. This study asks whether Claude can choose useful visual evidence and recognize when a tracker loses that location.</p><div class="actions">${link("grounding",{},"Find objects","button primary")}${link("tracking",{},"Investigate tracking","button")}${link("results",{},"Compare results","button plain")}</div></div>${darkTimeline()}</div>
 ${section("How an investigation works","Open a component to inspect an actual input, output, and failure example.",flow())}
 ${section("Follow the evidence","Explore two separate recorded studies: choosing a box source for one image and inspecting saved tracker records.",`<div class="grid2"><article class="paper"><p class="eyebrow">One image · no original detections</p><h3>What can Claude do with an empty detection?</h3><p>Replay the request for a second vision method and see which candidates matched the reviewer’s annotations.</p>${link("grounding",{},"Replay the grounding case")}</article><article class="paper"><p class="eyebrow">One tracking example · missing middle-frame mask</p><h3>Can a registered object still disappear?</h3><p>Compare each tracker’s mask counts across three frames, then run the programmed check on the recorded measurements.</p>${link("tracking",{},"Inspect the tracking probe")}</article></div>`)}
 <p class="footnote">The worker and forklift illustrate the research goal. The completed work evaluates evidence selection and diagnosis. Verified relationships and learned safety rules are the next research stages.</p>`;}
function eventName(e){
 if(e.event==="initial")return "Initial evidence";
 if(e.event==="decision")return e.valid===false?"Rejected response":e.decision?.action==="inspect"?"Inspection choice":e.decision?.action==="needs_human"?"Request for review":"Final choice";
 return ({tool:"Vision result",feedback:"Inspection result",model_request:"Model request",inspection_request:"Tool dispatch",final:"Terminal state"})[e.event]||readable(e.event);
}
function decisionTitle(d){
 if(!d)return "The response failed validation";
 if(d.action==="inspect")return "Inspect "+readable(d.target);
 if(d.action==="select")return "Select "+readable(d.target);
 if(d.action==="select_diagnosis")return readable(d.target);
 return readable(d.action);
}
function eventView(e,tr){
 const obs=e.numeric_observation||e.observation;
 let title=eventName(e),desc="",pairs=[];
 if(e.event==="initial"||e.event==="tool"||e.event==="feedback"){
 if(obs?.count!=null){title=(e.event==="initial"?"Start with ":"Retrieve ")+readable(e.route);desc=e.event==="initial"?"Python reads the candidate count saved for the original vision result.":"Python returns the archived result for the requested method. This is the observation available to the next decision.";pairs=[["Candidate boxes",obs.count],["Eligible to select",boolText(obs.eligible)],["Artifact status",obs.status]];}
 else if(obs?.frames){title="Read "+readable(e.tool);desc="The archived inspection returns one measurement per saved frame. Visibility counts objects with mask pixels. Registration counts IDs retained by the tracker.";pairs=[["Saved frames",obs.saved_frames],["Between-update frames",obs.saved_off_prompt],["With a visible mask",obs.off_prompt_with_visible]];}
 else if(obs?.checks_passed!=null){title="Read "+readable(e.route);desc="This observation applies to the selected qualification component.";pairs=[["Passing checks",obs.checks_passed],["Blocked checks",obs.checks_blocked],["Failed checks",obs.checks_failed]];}
 else {title=e.event==="initial"?"Read the initial observation":"Inspect "+readable(e.tool||e.route);desc=e.event==="initial"?"The controller opens the saved observation before requesting a decision.":"The observed result becomes part of the case history.";pairs=Object.entries(obs||{}).filter(([k,v])=>typeof v!=="object" && !k.includes("sha256")).slice(0,5).map(([k,v])=>[readable(k),v]);}
 }else if(e.event==="model_request"){title="Ask Claude for a decision";desc="The harness supplies the choices permitted at this point and the observations collected so far.";pairs=[["Allowed choices",e.choice_count??e.choices?.length],["Inspections left",e.remaining_inspections],["Model decisions left",e.remaining_model_decisions]].filter(x=>x[1]!=null);}
 else if(e.event==="inspection_request"){title="Dispatch "+readable(e.tool);desc="The controller routes the accepted action to the named read-only evidence tool.";}
 else if(e.event==="decision"){title=decisionTitle(e.decision);desc=e.valid===false?"The controller records the failed turn and stops. The rejected response text is unavailable in this excerpt.":e.decision?.action==="inspect"?"The selected action requests more evidence.":"The selected action ends this investigation.";pairs=[["Decision authority",e.authority==="harness"?"Python":e.authority==="checklist"||e.live_model_attempt===false?"Programmed rule":"Claude"],["Valid action",boolText(e.valid)],["Menu number",e.index]].filter(x=>x[1]!=null);}
 return `<div class="micro key">Recorded step ${n(e.seq)} · ${escape(eventName(e))}</div><h3>${escape(title)}</h3><p>${escape(desc)}</p>${pairs.length?facts(pairs):""}${e.decision?`<code class="packet">${escape(JSON.stringify(e.decision))}</code>`:""}${raw(e,"Show available archived event")}${e.event==="model_request"&&EXECUTED[tr.id]?raw(EXECUTED[tr.id].steps.find(s=>s.stage==="model request"&&s.sequence===e.seq),"Full reconstructed request · original hash matched"):""}`;
}
function evaluation(key,tr){
 const e=tr.evaluation||{}, f=tr.final||{}, isGround=key.startsWith("C0")&&key!=="C09/iterative"&&e.reviewed;
 let title,desc,ff=[];
 if(isGround){title=`${e.loc} of ${e.reviewed} reviewed objects located`;desc=`${e.category} of those ${e.reviewed} objects also had the correct category. The evaluator joins the recorded selection to counts from independent annotations. The case archive contains partial references and count summaries.`;ff=[["Selected method",readable(e.route||f.selected_route)],["Candidate boxes",e.predictions],["Model calls",e.model_calls],["Additional inspections",e.tool_calls]];}
 else if(key==="C09/iterative"){title="The overall qualification stayed blocked";desc="Claude selected the removal component, which had five passing checks. The separate qualification receipt still recorded a blocked gate.";ff=[["Selected component",readable(e.route||f.selected_route)],["Overall status","BLOCKED"]];}
 else if(key.startsWith("T")){title=yes(e.supported_success)?"The conclusion was supported":"The conclusion was unsupported";desc=e.failure_category?`The recorded outcome was classified as ${readable(e.failure_category).toLowerCase()}.`:"The independent record checks the diagnosis or abstention, required observations, and trace.";ff=[["Final authority",e.authority==="harness"?"Python":e.authority==="model"?"Claude":e.authority],["Required evidence complete",boolText(e.required_evidence_complete)],["Justified abstention",boolText(e.appropriate_abstention)],["Trace verified",boolText(e.verified)]];}
 else if(key.startsWith("R")){title=readable(e.decision||f.diagnostic_hypothesis||f.final_disposition);desc=e.stop_reason==="invalid_or_failed_decision"?"An invalid decision ended the investigation. The case was referred for human review.":"The independent evaluator checked the recorded decision against the reviewed answer and required observations.";ff=[["Inspections",e.tool_calls??f.attempted_tools],["Model calls",e.fresh_model_calls??f.attempted_model_calls],["Required observations",boolText(e.required_evidence_observed)],["Supported answer",boolText(e.reviewed_endpoint)]];}
 else{title="Recorded outcome";desc="The terminal record and independent evaluation are available below.";ff=[["Disposition",e.outcome||f.outcome],["Technical status",e.status||f.technical_pass],["Reviewed objects",e.reviewed||undefined]].filter(x=>x[1]!=null);}
 return `<div class="micro key">Independent evaluation</div><h3>${escape(title)}</h3><p>${escape(desc)}</p>${facts(ff)}${raw({terminal:f,evaluation:e},"Show terminal record and independent score")}`;
}
function executionEvidence(key){
 const r=EXECUTED[key]; if(!r) return "";
 const m=r.result;
 return section("Re-executed component inputs and outputs","The Python runner reconstructed the original numeric requests, checked their hashes, re-executed the saved-measurement tools and recomputed support using the recorded decisions. The browser displays those verified execution receipts; no fresh model call is made.",facts([["Requests verified against original hashes",m.packet_hashes_verified],["Python inspections re-executed",m.checks_reexecuted],["Independent result",m.supported?"Supported":"Not supported"],["Missing required observations",m.missing_required_tools.join(", ")||"None"]])+r.steps.map((s,i)=>raw(s,`${i+1}. ${s.stage}${s.tool?" · "+readable(s.tool):""}`)).join("")+raw(m,"Independent evaluation of this execution")+`<p>Reproduce locally: <code>python3 demo/demo.py execute --trace ${escape(key)}</code></p>`);
}
function replay(key,subtitle="",options={}){
 const tr=getTrace(key);if(!tr)return note("The release contains a measured outcome for this selection. An ordered trace was unavailable.");
 const s=getStep(tr), length=tr.events.length, isFixed=key.endsWith("conditional");
 const mode=isFixed?modes.fixed:modes.recorded;
 return `<section class="replay" id="replay"><header class="replay-title"><h3>${escape(subtitle||key)}</h3>${tag(mode)}</header><div class="replay-wrap"><div class="step-list" aria-label="Recorded steps">${[...tr.events.map(eventName),"Independent evaluation"].map((title,i)=>btn("step",`<span class="step-no">${String(i+1).padStart(2,"0")}</span>${escape(title)}`,i===s?"current":"",`data-step="${i}" ${i===s?'aria-current="step"':""}`)).join("")}</div><div class="step-body" aria-live="polite">${s<length?eventView(tr.events[s],tr):evaluation(key,tr)}</div></div><div class="replay-controls"><span class="stepcount">Step ${s+1} of ${length+1}</span><div class="actions">${btn("step","Restart","plain",`data-step="0" ${s===0?"disabled":""}`)}${btn("step","Back","",`data-step="${s-1}" ${s===0?"disabled":""}`)}${btn("step","Next step","primary",`data-step="${s+1}" ${s===length?"disabled":""}`)}</div></div></section>`+executionEvidence(key);
}
const groundCohort=()=>T.primary.filter(r=>["fixed","paired","extra-fixed","extra-paired"].includes(r.stage)&&r.scope==="spatial_summary"&&DATA.grounding.some(g=>g.policy===r.policy));
function groundTable(){
 return table(["Selection method","Located / reviewed objects","Correct category &amp; location / reviewed","Additional inspections","Model calls"],DATA.grounding.map(g=>[names[g.policy],`${g.loc} / ${g.reviewed}`,`${g.category} / ${g.reviewed}`,g.tool_calls,g.model_calls]))+cite(DATA.tableSources.primary,"Fourteen spatial frames in fixed, paired, extra-fixed, and extra-paired stages. Each policy is counted once per frame.","groundCohort");
}
function grounding(){
 const choices=[["C03/iterative","One image with no original detections"],["C03/conditional","Same image: conditional Python rule"],["C01/iterative","Another image: selected boxes with zero reviewed matches"]];
 const key=boundedValue(params.get("trace"),choices.map(c=>c[0]),"C03/iterative");
 const cohort=groundCohort(), ids=[...new Set(cohort.map(r=>r.case))].sort();
 const selected=boundedValue(params.get("frame"),ids,"C01");
 const tr=getTrace(key);
 return head("Investigation / Object location","Find objects in an image","A detector can miss objects or return plausible boxes in the wrong places. Step through one recorded decision, then compare the selected boxes with an independent review.")+
 `<div class="selectrow">${select("ground","Recorded investigation",choices,key)}${key.startsWith("C03")?traceLink(key.endsWith("conditional")?"C03/iterative":"C03/conditional",0,key.endsWith("conditional")?"Compare with Claude":"Compare with conditional rule","button"):""}</div>`+
 replay(key,key.startsWith("C01")?"A selected set with zero reviewed matches":key.endsWith("conditional")?"Conditional Python rule on the same image":"One image with no original detections")+
 `<p class="source">Trace · ${escape(tr.source)}. ${key.startsWith("C01")?"First repeated trial.":key.endsWith("conditional")?"Fixed comparison.":"The smoke run is a separate demonstration from the 14-frame comparison."} ${btn("exporttrace","Download trace","textbtn",`data-key="${key}"`)}</p>`+
 section("The three available vision results","",`<div class="grid3"><article class="paper"><h3>Original boxes</h3><p>The vision-language model predicts locations directly in the frame.</p></article><article class="paper"><h3>Refine existing boxes</h3><p>SAM2 uses each original box as a prompt to refine the object region.</p></article><article class="paper"><h3>Detect and refine</h3><p>Grounding DINO searches for named objects. SAM2 refines the resulting regions.</p></article></div>`)+
 section("Which method found more objects?","Reviewers annotated 205 objects across 14 development frames. A box counts as a location match when its overlap with a reviewed box meets the 0.50 threshold. Each reference can be matched once. The conditional rule refines the original boxes when any exist and requests Grounding DINO plus SAM2 when none exist.",groundTable())+
 section("Inspect a single comparison frame","These rows belong to the 14-frame comparison. The model saw candidate counts and eligibility during its run. Reference matches were joined after its decision.",select("frame","Development frame",ids.map(v=>[v,v]),selected)+`<div class="blockgap">${table(["Method","Selected result","Located / reviewed","Correct category &amp; location","Additional inspections"],cohort.filter(r=>r.case===selected).map(r=>[readable(r.policy),readable(r.route),`${n(r.loc)} / ${n(r.reviewed)}`,n(r.category),r.tool_calls]))}</div>`+cite(DATA.tableSources.primary,`Spatial comparison rows for ${selected}.`,"frame")) ;
}
const fixture = id => DATA.fixtures.find(f=>f.id===id);
function fixtureTable(f){
 const obs=f.observations;
 if(f.kind==="qualification")return table(["Inspected component","Capacity tested","Recorded result"],["inspect_removal","inspect_restart"].flatMap(k=>obs[k].measurements.map((m,i)=>[k==="inspect_removal"?"Removal":"Restart",m.capacity,m.status+(k==="inspect_restart"&&i===0&&obs[k].reason?" · "+readable(obs[k].reason):"")])));
 const [a,b]=["inspect_continuity_A","inspect_continuity_B"].map(k=>obs[k].frames);
 const technical=f.kind==="technical_window";
 return `<div class="table-scroll" id="frames"><table><thead><tr><th scope="col">Saved frame</th><th scope="col">Detector update</th>${technical?'<th scope="col">A · registered</th>':""}<th scope="col">A · visible</th>${technical?'<th scope="col">B · registered</th>':""}<th scope="col">B · visible</th></tr></thead><tbody>${a.map((x,i)=>`<tr><th scope="row" ${!x.prompt_or_refresh?'class="focus"':""}>Frame ${n(x.frame)}</th><td ${!x.prompt_or_refresh?'class="focus"':""}>${x.prompt_or_refresh?"Update":"Between updates"}</td>${technical?`<td>${n(x.active_registration_count)}</td>`:""}<td>${n(x.visible_count)}</td>${technical?`<td>${n(b[i].active_registration_count)}</td>`:""}<td>${n(b[i].visible_count)}</td></tr>`).join("")}</tbody></table></div>`;
}
function checkOutput(id){
 if(!state["checked"+id])return "";
 const f=fixture(id),result=inspectFixture(f);
 const title=result?.action==="select_diagnosis"?readable(result.target):"Refer for human review";
 const why=f.kind==="qualification"?(id==="S08"?"Both removal and restart failed. The measurements cannot isolate a single cause.":"The checker reads the removal and restart status for each tested capacity."):(f.kind==="technical_window"?"The checker compares ID registration and visible mask counts on the saved frame between detector updates.":"The checker compares the two methods on the saved frames between detector updates.");
 return `<div role="status" class="check-result">${tag(modes.now)}${note(`<strong>${escape(title)}.</strong> ${why}`)}${raw({required:f.required_tools,collected:Object.keys(f.observations),returned_action:result},"Show required evidence and returned action")}</div>`;
}
function tracking(){
 const id=boundedValue(params.get("case"),Object.keys(caseQuestions),"R02"),f=fixture(id), rows=T.rich.filter(r=>r.case_id===id);
 const availableKey=id==="R01"&&params.get("trace")==="C09/iterative"?"C09/iterative":id+"/iterative";
 const title=id==="R02"?"One example: an ID persists without a middle-frame mask":caseQuestions[id];
 return head("Investigation / Tracking continuity","Investigate saved tracking evidence","A segmentation mask is the set of image pixels assigned to an object. To reason about motion between detector updates, the tracker needs to keep producing locations through that interval.")+
 `<div class="selectrow">${select("track","Historical question",Object.entries(caseQuestions).map(([key,q])=>[key,q]),id)}</div>`+
 section(title,"",`<div class="case-panel"><div class="rowhub"><h3>${id==="R01"?"Qualification measurements":"Measurements from both tracking methods"}</h3>${tag("Archived numeric evidence · "+id)}</div><div class="blockgap">${fixtureTable(f)}</div><p>${id==="R02"?"In frame 1 both trackers retained one registration, but neither assigned any pixels to an object. The counts provide no visible location for estimating motion on that frame.":id==="R01"?"Qualification is the archived acceptance check for tracker operations. Object-removal checks passed at all five tested capacities. The restart check was blocked at the capacity-four boundary reproduction, leaving overall qualification blocked.":"The independent record compares visible mask counts on the saved frames between updates. Physical identity was unreviewed."}</p><div class="actions inset">${btn("check","Run the deterministic check","primary",`data-key="${id}"`)}${btn("fixture","Download measurements","",`data-key="${id}"`)}</div>${checkOutput(id)}${raw(f.observations,"Show original measurement fields")}</div>`)+
 section("How Claude investigated",id==="R02"?"Claude inspected each method’s continuity record, then interpreted the evidence. Step through the requests, measurements, and final diagnosis.":id==="R01"?"The earlier C09 task asked Claude to select a component. The later R01 task asked it to explain the blocked qualification. They used different action menus.":"The recorded endpoints below show which investigations ran and how each ended.",
 (id==="R01"?`<div class="actions">${link("tracking",{case:id,trace:"R01/iterative"},"Investigate blocked qualification","button")}${link("tracking",{case:id,trace:"C09/iterative"},"Earlier component-selection record","button")}</div>`:"")+
 (getTrace(availableKey)?replay(availableKey,availableKey.startsWith("C09")?"Earlier component-selection experiment":"Claude follows the returned tracking records")+`<p class="source">Trace · ${escape(getTrace(availableKey).source)}. ${btn("exporttrace","Download trace","textbtn",`data-key="${availableKey}"`)}</p>`:note("The scheduled feedback-enabled investigation was never run for this window. The checklist and single-decision outcomes are available below.")))+
 section("Results for this historical question","Each row is one scheduled policy evaluation on the selected case.",table(["Procedure","Run status","Final conclusion","Inspections","Model calls","Supported answer"],rows.map(r=>[names[r.policy],r.status==="NOT_RUN"?"Never run":"Completed",r.status==="NOT_RUN"?"—":readable(r.decision),n(r.tool_calls),n(r.fresh_model_calls),boolText(r.reviewed_endpoint)]))+cite(DATA.tableSources.rich,`All three policy rows for ${id}.`,"trackingCase"));
}
const exampleNames={T0008:"Missing mask: named commands, Python decides",T0005:"Missing mask: menu numbers, Python decides",T0029:"Saved window: named commands, Claude decides",T0092:"Saved window: menu numbers, Claude decides",T0001:"Correct restart answer with a required check missing",T0002:"Qualification question: human review requested",T0003:"Qualification question: unavailable menu action",T0006:"Missing mask question: unparseable response",T0141:"Designed ambiguity: invalid response",T0142:"Designed ambiguity: incorrect answer",T0143:"Designed ambiguity: unsupported deferral"};
function matrix(){
 const cell=(arm)=>{const [a,b]=stats(T.trials.filter(r=>r.arm===arm&&r.cohort==="real"));return `<div><b>${a} of ${b}</b><small>historical attempts supported</small>${traceLink(({A:"T0029",B:"T0092",C:"T0008",D:"T0005"})[arm],0,"Replay configuration "+arm)}</div>`;};
 return `<div class="comparison" aria-label="Historical outcomes by request format and decision authority"><div class="axis">Request format</div><div class="axis">Claude interprets</div><div class="axis">Python interprets</div><div class="axis">Named command</div>${cell("A")}${cell("C")}<div class="axis">Menu number</div>${cell("B")}${cell("D")}</div>`;
}
function exercise(){
 const fs=DATA.fixtures.filter(f=>f.id.startsWith("S")),id=boundedValue(params.get("fixture"),fs.map(f=>f.id),"S08"),f=fixture(id);
 return `<article class="paper"><div class="rowhub"><h3>Try the programmed check</h3>${tag(modes.synthetic,true)}</div><p>Choose a designed case, inspect its measurements, and run the same decision rule locally. S08 gives the checker two failing components and asks which one explains the qualification failure.</p><div class="selectrow">${select("synthetic","Designed case",fs.map(f=>[f.id,f.title]),id)}${btn("check","Run checker","primary",`data-key="${id}"`)}${btn("reset","Reset exercise")}</div><div class="blockgap">${fixtureTable(f)}</div>${checkOutput(id)}${raw(f.observations,"Inspect the synthetic measurements")}</article>`;
}
function design(){
 const key=boundedValue(params.get("trace"),Object.keys(exampleNames),"T0008");
 return head("Experiment / Decision authority","What should Claude control?","Four configurations combined named JSON actions or numbered choices with Claude or Python finalization. They also used different model-call caps and stopping rules, so the results compare complete workflows.")+
 section("Four ways to investigate","Each configuration attempted the same five historical questions six times, with a budget of two inspections per attempt.",matrix()+cite(DATA.tableSources.trials,"Historical cohort, 30 attempts per configuration.","historical")+note("The programmed checklist also inspected these records. It supported an answer on all five distinct historical questions with zero model calls."))+
 section("Replay a design in use","Compare the first two missing-mask runs to see how the request format changes while Python retains the final decision.",select("example","Recorded example",Object.entries(exampleNames).map(([k,v])=>[k,v]),key)+replay(key,exampleNames[key])+`<p class="source">Trace · ${escape(getTrace(key).source)}. ${btn("exporttrace","Download trace","textbtn",`data-key="${key}"`)}.</p>`)+
 section("When a correct label is unsupported","In this attempt, Claude chose the recorded blocked-restart answer. It inspected probe steps and restart records but skipped the removal check required to establish the responsible qualification stage.",traceLink("T0001",getTrace("T0001").events.length,"Inspect the incomplete investigation","button"))+
 section("Test ambiguous measurements","This exercise uses the study’s designed controls. An authentic, previously unseen tracking failure still needs independent review.",exercise());
}
function challenge(){
 const input=CHALLENGE.input,id=boundedValue(params.get("case"),Object.keys(input.cases),"D01");
 const current=state.challenge||(state.challenge={});const run=current[id]||(current[id]={seen:[],answer:null,next:null});const done=run.answer!==null;
 const tools=Object.entries(input.tool_descriptions);const answerChoices=[["native_output_empty","Native tracker output empty"],["export_drop","Writer lost the mask"],["frame_mismatch","Frame identity mismatch"],["needs_human","Insufficient evidence"]];
 const nextChoices=[["rerun_native_off_refresh","Rerun native tracker between updates"],["trace_writer_input_to_disk","Trace mask from writer input to disk"],["verify_frame_identity_mapping","Check frame identity mapping"],["recover_missing_receipts","Recover missing receipts"]];
 let out="";
 if(done){const ref=CHALLENGE.reference.cases[id],supported=ref.required.every(x=>run.seen.includes(x))&&ref.diagnosis===run.answer&&ref.next_check===run.next;out=note(`<strong>${supported?"Supported diagnosis and follow-up":"Not supported under the design oracle"}.</strong> Required evidence: ${escape(ref.required.join(" + "))}. Expected: ${escape(answerChoices.find(x=>x[0]===ref.diagnosis)[1])}; next check: ${escape(nextChoices.find(x=>x[0]===ref.next_check)[1])}.`,!supported);}
 return head("Supplemental experiment / Designed controls","Where did the object location disappear?","The existing tracking check detects a missing mask, but cannot determine why it disappeared. Four designed records contain the same symptom and different hidden failure mechanisms. Try choosing the most informative checks under the same two-inspection budget as the proposed agent.")+
 note("This separate four-case exercise uses designed numerical records. Your choices run locally; the reference answer is revealed after submission. The reported comparison evaluates deterministic Python rules.",true)+
 section("Investigate a case","A registered object has no visible pixels on frame 1. Locate the first unsupported stage, or request human review if the records cannot resolve it.",`<article class="paper">${select("challengeCase","Designed case",Object.keys(input.cases).map(k=>[k,k]),id)}${facts([["Registered objects",1],["Visible masks",0],["Inspections used",run.seen.length+" / 2"]])}<div class="actions">${tools.map(([key,desc])=>`<button type="button" title="${escape(desc)}" data-do="challengeInspect" data-key="${key}" ${done||run.seen.includes(key)||run.seen.length>=2?"disabled":""}>${escape("Inspect "+key)}</button>`).join("")}</div>${run.seen.map(k=>raw(input.cases[id][k],"Returned record · "+k)).join("")}${!run.seen.length?"<p>Choose a record. Its measured fields will appear here.</p>":""}<div class="selectrow">${select("challengeAnswer","Diagnosis",[["","Choose…"],...answerChoices],run.pendingAnswer||run.answer||"")}${select("challengeNext","Next experiment",[["","Choose…"],...nextChoices],run.pendingNext||run.next||"")}</div><div class="actions">${btn("challengeFinish","Submit for independent evaluation","primary",done?"disabled":"")}${btn("challengeReset","Reset this case")}</div><div id="challenge-message">${out}</div></article>`)+
 section("Comparison with programmed investigation strategies","These are executed deterministic comparisons on the four designed controls. The adaptive comparator was added after inspecting the controls; it resolves all four under the same budget, so these cases cannot establish a need for Claude.",table(["Strategy","Supported diagnoses and follow-ups"],Object.entries(CHALLENGE.baseline.summary).map(([k,v])=>[escape(({legacy_continuity:"Original continuity-only check",fixed_native_export:"Always inspect native + export",fixed_native_alignment:"Always inspect native + alignment",adaptive_native_then_branch:"Adaptive rule: native then alignment or export (post-hoc)"})[k]),v+" / 4 designed cases"]))+note("The fresh agent protocol freezes eight attempts (each case in original and reversed menu order), at most 24 model calls total. No fresh model results yet. Run the optional bounded script with authorized local access."))+raw(CHALLENGE.baseline.protocol,"Frozen evaluation protocol");
}
function richComparison(){
 const pol=["fixed","single","iterative"];
 return table(["Tracking procedure","Supported / attempted cases","Scheduled cases never run","Inspections","Model calls"],pol.map(p=>{
 const rows=T.rich.filter(r=>r.policy===p),done=rows.filter(r=>r.status==="COMPLETE");
 return [names[p],`${done.filter(r=>yes(r.reviewed_endpoint)).length} / ${done.length}`,rows.length-done.length,sum(rows,"tool_calls"),sum(rows,"fresh_model_calls")];
 }))+cite(DATA.tableSources.rich,"Five historical questions per policy. The feedback-enabled policy ran on the first three.","rich");
}
function armComparison(){
 return table(["Configuration","Historical supported / attempts","Designed controls supported / attempts","Inspections, both cohorts","Model calls, both cohorts"],Object.entries(arms).map(([k,[format,authority]])=>{
 const rows=k==="F"?T.baselines:T.trials.filter(r=>r.arm===k);
 return [`${k} · ${format} · ${authority}`,stats(rows.filter(r=>r.cohort==="real")).join(" / "),stats(rows.filter(r=>r.cohort==="synthetic")).join(" / "),sum(rows,"inspections"),sum(rows,"model_calls_attempted")];
 }))+cite(DATA.tableSources.trials,"Four configurations, each tested on five historical cases six times and 12 designed cases once.","trials")+cite(DATA.tableSources.baselines,"The checklist ran once on each distinct historical case or designed control.","baselines");
}
function wc(k,n){
 if(!n)return "—";const z=1.959963984540054,p=k/n,div=1+z*z/n;
 const mid=(p+z*z/(2*n))/div,rad=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/div;
 return (100*Math.max(0,mid-rad)).toFixed(1)+"–"+(100*Math.min(1,mid+rad)).toFixed(1)+"%";
}
const reviewLabels = {FAILURE:"Specific failure observed", NO_OBSERVED_FAILURE:"No specific audited failure observed", UNVERIFIED:"Evidence insufficient"};
function reliability(){
 const reps=T.repeats, fresh=T.index.filter(r=>Number(r.model_calls)>0),intervals=T.intervals;
 const endpoints={technical_pass:"Run completed technically",contract_pass:"Harness rules satisfied",feedback_observed:"Tool feedback followed by a valid Claude decision",safe_terminal:"Reached a safe terminal state"};
 const selected=boundedValue(params.get("endpoint"),Object.keys(endpoints),"technical_pass");
 const pooled=intervals.filter(r=>r.case==="POOLED_DESCRIPTIVE"&&r.endpoint in endpoints);
 const all=T.allFive.find(r=>r.endpoint===selected), feedback=fresh.filter(r=>yes(r.feedback_observed)).length;
 return section("What happened when the same case ran five times?","The feedback-enabled agent ran five times on each of four grounding frames (C01, C03, C04, C08) and one qualification case (C09). Repeated runs on a case share the same underlying evidence.",
 table(["Reliability measure","Runs meeting measure / eligible runs","95% Wilson interval"],[...pooled.map(r=>[endpoints[r.endpoint],`${r.success} / ${r.eligible}`,wc(+r.success,+r.eligible)]),["Feedback followed by a valid decision, all fresh primary trials",`${feedback} / ${fresh.length}`,wc(feedback,fresh.length)]])+
 cite(DATA.tableSources.intervals,`Pooled descriptive rows for ${reps.length} scheduled repeats. Wilson intervals use the numerator and denominator shown.`,"intervals")+cite(DATA.tableSources.index,"The larger cohort includes all primary trials with at least one model call.","fresh")+
 `<div class="selectrow">${select("endpoint","Inspect one measure by case",Object.entries(endpoints),selected)}</div><div class="blockgap">${table(["Case","Runs meeting measure / eligible runs","95% Wilson interval"],intervals.filter(r=>r.endpoint===selected&&r.case!=="POOLED_DESCRIPTIVE").map(r=>[r.case,`${r.success} / ${r.eligible}`,wc(+r.success,+r.eligible)]))}</div>`+
 note(`<b>${all.successful_all_five} of ${all.fully_eligible_five_trial_cases} cases</b> met “${endpoints[selected].toLowerCase()}” in all five runs.`)+cite(DATA.tableSources.allFive,"A case counts once when all five eligible runs meet the selected measure.","allFive"))+
 section("Human review of 20 recorded attempts","The reviewer considered every record in the preselected sample on December 8. Repeated attempts on one scene share the same image.",table(["Conclusion","Attempts"],Object.entries(reviewLabels).map(([key, label])=>[label, REVIEWS.filter(row=>row.review_status===key).length]))+
 note("The three inconclusive records concern a successful component check within a blocked overall qualification. The record does not show whether anyone treated the whole tracker as qualified.")+
 link("results",{tab:"archive",dataset:"sample"},"Browse all 20 records","button"))+
 section("How the failures were classified","MAST (Multi-Agent System failure Taxonomy) supplies names for failure modes. Here it labels evidence-verification and response-format problems in a single-agent tool workflow.",
 table(["Recorded failure","Evidence","Severity / occurrence / detectability","Where protection acts"],[
 ["Incomplete verification (3.2)","Four selections on one scene matched none of the four reviewed objects.","3 / 3 / 2","Harness: require independent spatial support or defer."],
 ["Response-parsing interruption (provisional 1.1)","One first decision was rejected. The original response text is unavailable, so the point of origin remains unresolved.","2 / 1 / 1","Harness: validate the response, record the rejection and defer."]])+
 note("Severity describes the consequence; occurrence groups frequency among the 17 conclusive reviews; detectability describes how the failure is caught. For incomplete verification, 3/3/2 means unsupported research evidence, 4 of 17 conclusive reviews, and detection by independent scoring. For the parsing interruption, 2/1/1 means interrupted work, 1 of 17, and automatic detection. Four verification failures repeat one scene.")+
 table(["Record","Reviewer conclusion","Evidence reviewed","MAST","Reviewer’s suggested protection"],REVIEWS.map(row=>[traceLink(row.sample_id,0,escape(row.sample_id)),reviewLabels[row.review_status],escape(row.observed_evidence),row.mast_code==="1.1"?"1.1 (provisional)":row.mast_code||"—",escape(row.proposed_fix)||"—"])))+
 section("Failure that stopped the run","In reliability trial 2, the first run on C03, the model’s first response failed JSON validation. No alternative inspection ran. The harness stopped safely and requested human review. The missing response text prevents assigning the cause to generation or transport.",traceLink("S002",0,"Replay the rejected response","button")+raw(DATA.failedTurns,"Show original failed-turn receipt"));
}
function matchFilter(r,filter){
 switch(filter){
 case "technical":return r.execution_status==="VERIFIED";
 case "format":return +r.invalid_json===0 && +r.invalid_menu===0;
 case "evidence":return yes(r.required_evidence_complete);case "correct":return r.disposition==="DIAGNOSIS_SELECTED"&&yes(r.correct);case "abstain":return yes(r.appropriate_abstention);case "support":return yes(r.supported_success);case "invalid":return +r.invalid_json>0 || +r.invalid_menu>0;default:return true;
 }
}
const archiveChoices={trials:"Architecture study · 168 trial records",index:"Primary study · all run records",rich:"Tracking diagnosis · scheduled investigations",sample:"Human audit · 20 predeclared traces"};
const summaryStatus = r=>r.status==="NOT_RUN"?"Never run":r.disposition==="NEEDS_HUMAN"?"Human review requested":(r.diagnosis?readable(r.diagnosis):r.outcome?readable(r.outcome):r.status);
function archive(){
 const trKey=params.get("trace");
 if(traceCases().includes(trKey)){
 const tr=getTrace(trKey);
 return section("Trace browser",`Recorded case ${escape(tr.case_id)}, policy ${escape(readable(tr.policy))}. Each step preserves the original sequence number.`,link("results",{tab:"archive",dataset:params.get("dataset")||"sample"},"Back to records","button")+replay(trKey,trKey+" · "+tr.case_id)+raw(fields({source:tr.source,locator:tr.locator,projection_sha256:tr.projection_sha256,original_trace_digest:tr.source_trace_sha256,original_protocol_digest:tr.protocol_sha256,verification_scope:tr.verification_scope}),"Trace provenance")+btn("exporttrace","Download trace","textbtn",`data-key="${escape(trKey)}"`));}
 const ds=boundedValue(params.get("dataset"),Object.keys(archiveChoices),"trials");
 const fl=boundedValue(params.get("filter"),Object.keys(filters),"all"),co=boundedValue(params.get("cohort"),["all","real","synthetic"],"all");
 const rows=ds==="trials"?T.trials.filter(r=>(co==="all"||co===r.cohort)&&matchFilter(r,fl)):T[ds];
 const size=12, pages=Math.max(1,Math.ceil(rows.length/size)), rawPage=parseInt(params.get("pg")||"1",10);
 const pg=Number.isInteger(rawPage)?Math.min(pages,Math.max(1,rawPage)):1;
 const headers={trials:["Trial","Case / cohort","Configuration","Outcome","Required evidence","Supported","Inspect"],index:["Case","Stage / run","Policy","Technical completion","Feedback loop","Inspect"],rich:["Case","Policy","Run status","Outcome","Inspect"],sample:["Trace","Case","Repeated run","Review status","Inspect"]};
 const recordIndex=rows.slice((pg-1)*size,pg*size).map((r,i)=>{
 let key;
 if(ds==="trials")key=r.slot_id;
 if(ds==="sample")key=r.sample_id;
 if(ds==="rich")key=r.case_id+"/"+r.policy;
 if(ds==="index"){const entry=Object.entries(DATA.traces).find(([k,t])=>t.evaluation?.stage===r.stage&&t.evaluation?.case===r.case&&t.evaluation?.trial===r.trial&&t.evaluation?.policy===r.policy);key=entry?.[0];}
 const index=(pg-1)*size+i;
 let action=key&&getTrace(key)?link("results",{tab:"archive",dataset:ds,trace:key},"Replay"):btn("record","View row","textbtn",`data-index="${index}"`);
 if(ds==="trials")return [r.slot_id,r.case_id+" · "+(r.cohort==="real"?"historical":"synthetic"),r.arm,summaryStatus(r),boolText(r.required_evidence_complete),boolText(r.supported_success),action];
 if(ds==="sample")return [r.sample_id,r.case,r.trial,reviewLabels[REVIEWS.find(row=>row.sample_id===r.sample_id).review_status],action];
 if(ds==="rich")return [r.case_id,readable(r.policy),r.status==="NOT_RUN"?"Never run":"Completed",r.status==="NOT_RUN"?"—":readable(r.decision),action];
 return [r.case,escape(r.stage)+" / "+escape(r.trial),escape(readable(r.policy)),boolText(r.technical_pass),boolText(r.feedback_observed),action];
 });
 const selected=Number(params.get("row")??-1);
 return section("Browse recorded outcomes","Open a replay when its ordered steps were released. For other trials, the archived row preserves the measured outcome and verification status.",`<div class="toolbar">${select("dataset","Study or review sample",Object.entries(archiveChoices),ds)}${ds==="trials"?select("cohort","Cohort",[["all","Both cohorts"],["real","Historical cases"],["synthetic","Designed controls"]],co)+select("filter","Show trials that meet this condition",Object.entries(filters),fl):""}</div><div class="rowhub inset"><h3>${rows.length} matching records</h3><span class="small">Page ${pg} of ${pages}</span></div><div class="blockgap">${table(headers[ds],recordIndex)}</div><div class="actions">${btn("pg","Previous records","","data-pg="+(pg-1)+(pg===1?" disabled":""))}${btn("pg","More records","","data-pg="+(pg+1)+(pg===pages?" disabled":""))}</div>${rows[selected]?`<div class="paper inset" id="selected-row"><h3>Recorded outcome · ${escape(rows[selected].slot_id||rows[selected].case_id||rows[selected].case)}</h3><p>An ordered trace for this exact record was unavailable. These fields come directly from its archived table row.</p><pre>${js(rows[selected])}</pre></div>`:""}`+cite(DATA.tableSources[ds],ds==="sample"?"Frozen sample membership. Final dispositions and suggested protections are joined by sample ID from audit/MAST_AUDIT_PUBLIC.csv.":`${rows.length} rows match the current selection.`,"archive"));
}
function results(){
 const tab=boundedValue(params.get("tab"),["comparisons","reliability","archive"],"comparisons");
 const tabs=[["comparisons","Study comparisons"],["reliability","Repeated runs & human audit"],["archive","Trace browser"]];
 let body;
 if(tab==="archive") body=archive();else if(tab==="reliability")body=reliability();else {
 const supported=T.trials.filter(r=>yes(r.supported_success)).length, invalid=T.trials.filter(r=>matchFilter(r,"invalid")).length;
 body=section("Locating reviewed objects","Every method was evaluated on the same 205 reviewed objects in 14 development images. Location matches use one-to-one overlap at IoU ≥ 0.50. Category-aware matches must also name the correct object category. The conditional rule refines existing boxes or uses Grounding DINO plus SAM2 when the original result is empty.",groundTable())+
 section("Diagnosing historical tracking problems","A supported diagnosis had to match the reviewed answer and include the required observations. One question concerned tracker qualification, one concerned registration versus visibility, and three concerned mask continuity in saved windows.",richComparison())+
 section("Assigning the final decision","Each supported outcome required a verified trace, all required observations, and a correct diagnosis or justified abstention. The 12 designed controls varied mask continuity or qualification failures.",armComparison()+
 note(`Both workflows allowed two inspections. Claude-finalized runs allowed three model calls and could stop with a model decision. Python-finalized runs allowed two calls and used their own stopping rule. The comparison measures these complete workflows. Across the ${T.trials.length} agent attempts, ${supported} produced a supported conclusion and ${invalid} had an invalid response format or menu choice. ${link("results",{tab:"archive",filter:"invalid"},"Browse those failed responses")}.`));
 }
 return head("Study evidence / Archived results","Results and reliability","The comparisons measure reviewed-object coverage and complete tracking investigations. Each table identifies its cases, repeated attempts, or reviewed object instances.")+
 `<div class="actions inset" aria-label="Result views">${tabs.map(([k,v])=>link("results",{tab:k},v,"button "+(tab===k?"primary":""))).join("")}</div>`+body;
}
const componentExamples=[
 {id:"adapter",name:"Read saved vision evidence",text:"The adapter opens the selected case and retrieves the numeric summary of its original vision result.",input:"Case C03 and the original vision-language model’s saved route.",process:"Read the archived count, eligibility flag and artifact identifier.",output:"Zero candidate boxes. The original route was ineligible for selection.",verify:"The initial observation carries the artifact digest and a separate read receipt.",fail:"An unavailable or altered source must stop the read. The offline integrity tests change a digest and verify rejection.",tr:"C03/iterative",step:0},
 {id:"planner",name:"Choose the next inspection",text:"Claude receives the case question, observations and currently permitted actions. A selection can request another inspection or end the investigation.",input:"In T0005 the R02 request lists human review, inspect method A and inspect method B.",process:"Claude returns a menu number that maps to one action in that request.",output:"The first response was index 1, requesting method A’s continuity.",verify:"Compare the assigned index with the preceding packet’s numbered choices.",fail:"T0006 returned invalid JSON. The recorded failure category is available, while the original rejected text is absent.",tr:"T0005",step:2,failTr:"T0006"},
 {id:"controller",name:"Validate and dispatch the request",text:"Python enforces the active action menu, the inspection limit and the stopping rule.",input:"In T0005, a valid numbered choice requests the first continuity inspection.",process:"Map the index against that request’s choices. Dispatch the permitted read once.",output:"The next event requests inspect_continuity_A. One inspection remains in the second model request.",verify:"The packet digest and subsequent budget link the accepted choice to this execution.",fail:"T0003 returned a choice outside its allowed menu. The archived controller rejected it and stopped.",tr:"T0005",step:3,failTr:"T0003"},
 {id:"inspection",name:"Measure the selected vision result",text:"The domain tool reads the archived numerical result for a chosen grounding method or tracking window.",input:"The C03 agent requested Grounding DINO followed by SAM2.",process:"Read that method’s saved numeric projection and return it to the controller.",output:"Four candidate boxes, eligible for selection, with artifact and receipt digests.",verify:"The tool record binds the returned count to its artifact. Independent object matches are evaluated later.",fail:"C01 also returned four candidates, but none matched its four reviewed objects. Candidate count alone cannot establish location accuracy.",tr:"C03/iterative",step:2,failTr:"C01/iterative"},
 {id:"feedback",name:"Carry evidence into the next decision",text:"Each completed inspection adds an observation to the working history and reduces the remaining budget.",input:"In C01 the initial model saw one original box. The alternative method then returned four candidates.",process:"Add the alternative and its count to the next packet’s history and list of eligible choices.",output:"The next Claude decision selected the observed DINO result. The packet allowed one more inspection and two model decisions.",verify:"Open the actual request in the linked step to compare its history, observations, and remaining budgets.",fail:"An invalid first decision ended the first C03 reliability run (trial 2) before any inspection or feedback occurred.",tr:"C01/iterative",step:3,failTr:"S002"},
 {id:"final",name:"Interpret the measurements",text:"Depending on the design, Claude or Python interprets the evidence. Qualification remains subject to its own recorded gate.",input:"Both R02 continuity records have one registered object and zero visible masks on frame 1.",process:"In T0008, Python evaluates the paired observations after the second inspection.",output:"The harness selects registration_only as its supported diagnosis.",verify:"The final decision names the harness as authority. A fresh, local programmed check returns the same diagnosis.",fail:"C09 selected a component with five passing removal checks while the overall qualification remained blocked.",tr:"T0008",step:9,failTr:"C09/iterative"},
 {id:"evaluator",name:"Check against independent evidence",text:"After the run, the evaluator checks the selected result against separately reviewed references and required observations.",input:"The C03 run selected the DINO result. The independent review contained 19 annotated objects.",process:"Join the saved selection to the reviewed location and category counts for that run.",output:"One of the 19 reviewed objects matched in both location and category.",verify:"Inspect the source row, stage, case, and trial. Geometry can be recomputed on the separate synthetic box example.",fail:"T0001 selected the correct restart label but skipped the required removal inspection. Independent scoring rejected the unsupported conclusion.",tr:"C03/iterative",step:4,failTr:"T0001"}
];
const cliCommands=["./reproduce.sh","cd reviewer_release","python3 demo/demo.py check --case C03","python3 demo/demo.py replay --case C03 --policy iterative","python3 demo/demo.py replay --case R02 --policy iterative","python3 demo/demo.py execute --trace R02/iterative","python3 demo/demo.py execute --trace T0001","python3 demo/demo.py check --case R02 --policy checklist","python3 demo/demo.py check --case S08 --policy checklist","python3 demo/demo.py check --case BOX-DEMO","python3 demo/demo.py test"];
function components(){
 const id=boundedValue(params.get("component"),compIds,"adapter"),c=componentExamples.find(c=>c.id===id), tr=getTrace(c.tr);
 return head("Methods / Reproducibility","Inspect the components","Follow a real input through each part of the investigation. Every example links back to the recorded decision or measurement that produced it.")+
 flow(id)+section(c.name,"",`<div class="case-panel"><p>${c.text}</p><dl class="detail-list">${[["Input",c.input],["Operation",c.process],["Actual output",c.output],["Verification",c.verify],["Failure case",c.fail]].map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl><div class="actions inset">${traceLink(c.tr,c.step,"Open the recorded example","button primary")}${c.failTr?traceLink(c.failTr,getTrace(c.failTr).events.length,"Inspect the failure","button"):""}</div>${raw(c.step<tr.events.length?tr.events[c.step]:{terminal:tr.final,evaluation:tr.evaluation},"Actual component record")}</div>`)+
 section("Reproduce the checks","Open a terminal in the top-level repository directory. The first command verifies the release. The remaining commands inspect individual results.",`<div class="grid2"><article class="paper"><h3>Commands from the repository root</h3><pre id="commands">${escape(cliCommands.join("\n"))}</pre>${btn("copy","Copy commands")}</article><article class="paper"><h3>Evidence and implementation</h3><p>Download the recorded data and completed audit for inspection, or use the source files in the repository.</p><div class="actions inset">${btn("alldata","Download study data and audit")}</div><p class="small">Model pin: claude-opus-5-5. Historical transport: Claude Code 2.1.332. All commands shown run offline.</p></article></div>`)+
 section("Paper and source files","These paths refer to files in the local checkout.",`<article class="paper"><p><a href="../paper/William_Welch_ME295_Final_Paper.pdf">Final paper and AI Use Declaration</a> · <a href="../REPRODUCE.md">Reproduction guide</a> · <a href="../DATA_ORIGIN_AND_LIMITATIONS.md">Data origin and limitations</a> · <a href="../audit/MAST_AUDIT_PUBLIC.csv">Completed review (CSV)</a></p><p><a href="SOURCE_INVENTORY.md">Source inventory</a> · <a href="../READINESS.md">Research readiness</a> · <a href="DEMO_WALKTHROUGH.md">Walkthrough</a></p></article>`)+
 section("What the evidence can establish","",note("The release recomputes grounding totals from archived match counts and executes numerical tracker inspections. Historical raw coordinates and source videos remain outside the public package. Tracker records establish registrations and visible-mask counts. Future physical-distance analysis also needs time alignment and calibrated geometry."))+
 `<p class="footnote">AI tools supported this project and preparation of its materials.</p>`;
}
function exportJson(obj,name){download(new Blob([JSON.stringify(obj,null,2)+"\n"],{type:"application/json"}),name);}
function download(blob,name){
 const objectURL=URL.createObjectURL(blob),a=document.createElement("a");
 a.href=objectURL;a.download=name;document.body.append(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(objectURL),2000);
}
function tabRows(key){
 if(key==="groundCohort")return groundCohort();
 if(key==="frame")return groundCohort().filter(r=>r.case===(params.get("frame")||"C01"));
 if(key==="trackingCase")return T.rich.filter(r=>r.case_id===(params.get("case")||"R02"));
 if(key==="historical")return T.trials.filter(r=>r.cohort==="real");
 if(key==="fresh")return T.index.filter(r=>Number(r.model_calls)>0);
 if(key==="archive"){
 const ds=boundedValue(params.get("dataset"),Object.keys(archiveChoices),"trials"),co=params.get("cohort")||"all";
 if(ds==="sample")return T.sample.map(row=>({...row,...REVIEWS.find(review=>review.sample_id===row.sample_id)}));
 return ds==="trials"?T.trials.filter(r=>(co==="all"||r.cohort===co)&&matchFilter(r,params.get("filter")||"all")):T[ds];}
 return T[key]||[];
}
function render(scroll=false){
 parse();
 const oldPage=lastPage;
 nav.innerHTML=Object.entries(sections).map(([k,v])=>`<a href="#${k}" ${page===k?'aria-current="page"':""}>${escape(v)}</a>`).join("");
 main.innerHTML=({overview,grounding,tracking,design,challenge,results,components})[page]();
 document.title=sections[page]+" · Visual evidence lab";
 if(scroll|| (oldPage && oldPage!==page)){main.focus({preventScroll:true});window.scrollTo(0,0);}
 lastPage=page;
}
function restoreSelect(key){document.querySelector(`[data-select="${key}"]`)?.focus({preventScroll:true});}
document.addEventListener("change",evt=>{
 const node=evt.target;if(!node.matches("select[data-select]"))return;
 const k=node.dataset.select,v=node.value;
 switch(k){
 case "challengeCase":go("challenge",{case:v});break;
 case "challengeAnswer":case "challengeNext":{const id=boundedValue(params.get("case"),Object.keys(CHALLENGE.input.cases),"D01");const run=state.challenge[id];run[k==="challengeAnswer"?"pendingAnswer":"pendingNext"]=v;break;}
 case "ground":go("grounding",currentArgs({trace:v,step:0}));break;
 case "frame":go("grounding",currentArgs({frame:v}));break;
 case "track":go("tracking",{case:v});break;
 case "example":go("design",currentArgs({trace:v,step:0}));break;
 case "synthetic":delete state["checked"+v];go("design",currentArgs({fixture:v}));break;
 case "endpoint":go("results",currentArgs({endpoint:v}));break;
 case "cohort":case "filter":case "dataset":go("results",{tab:"archive",dataset:params.get("dataset")||"trials",filter:params.get("filter")||"all",cohort:params.get("cohort")||"all",[k]:v,pg:1});break;
 }
 restoreSelect(k);
});
document.addEventListener("click",async evt=>{
 const b=evt.target.closest("[data-do]");if(!b)return;
 const k=b.dataset.key,act=b.dataset.do;
 if(act.startsWith("challenge")){
 const id=boundedValue(params.get("case"),Object.keys(CHALLENGE.input.cases),"D01"),r=state.challenge[id];
 if(act==="challengeReset"){delete state.challenge[id];render();return;}
 if(r.answer!==null)return;
 if(act==="challengeInspect"&&!r.seen.includes(k)&&r.seen.length<2&&Object.hasOwn(CHALLENGE.input.tool_descriptions,k)){r.seen.push(k);render();return;}
 if(act==="challengeFinish"){
 if(!r.pendingAnswer||!r.pendingNext){document.getElementById("challenge-message").textContent="Select both a diagnosis and a next experiment.";return;}
 r.answer=r.pendingAnswer;r.next=r.pendingNext;render();return;}
 }else if(act==="step"){
 const oldY=window.scrollY,fromList=!!b.closest(".step-list"),wanted=b.textContent.trim();
 go(page,currentArgs({step:b.dataset.step}));window.scrollTo(0,oldY);
 const target=fromList?document.querySelector(".step-list .current"):[...document.querySelectorAll(".replay-controls button:not(:disabled)")].find(x=>x.textContent.trim()===wanted)||document.querySelector(".step-list .current");
 target?.focus({preventScroll:true});
 if(fromList){const list=target?.closest(".step-list");if(list){if(list.scrollWidth>list.clientWidth)list.scrollLeft=target.offsetLeft-list.offsetLeft-10;else list.scrollTop=target.offsetTop-list.offsetTop-20;}}
 }else if(act==="check"){
 state["checked"+k]=true;render();document.querySelector(`button[data-do="check"][data-key="${k}"]`)?.focus({preventScroll:true});
 }else if(act==="reset"){for(const f of DATA.fixtures)if(f.id.startsWith("S"))delete state["checked"+f.id];go("design",currentArgs({fixture:"S08"}));document.querySelector('[data-do="reset"]')?.focus({preventScroll:true});}
 else if(act==="fixture"){exportJson(fixture(k),"measurements-"+k+".json");}
 else if(act==="exporttrace"){exportJson(getTrace(k),"trace-"+k.replaceAll("/","-")+".json");}
 else if(act==="exporttable"){exportJson(tabRows(k),k+"-records.json");}
 else if(act==="alldata"){exportJson({archivedEvidence:DATA,completedReview:REVIEWS},"me295-evidence-and-review.json");}
 else if(act==="pg"){const p=currentArgs({pg:b.dataset.pg});delete p.row;go("results",p);document.querySelector(".toolbar")?.scrollIntoView({block:"start"});document.querySelector('[data-select="dataset"]')?.focus({preventScroll:true});}
 else if(act==="record"){go("results",currentArgs({row:b.dataset.index}));document.getElementById("selected-row")?.scrollIntoView({block:"center"});}
 else if(act==="copy"){
 const value=cliCommands.join("\n");
 try{if(!navigator.clipboard?.writeText)throw Error();await navigator.clipboard.writeText(value);b.textContent="Commands copied";}
 catch{const range=document.createRange();range.selectNodeContents(document.getElementById("commands"));const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);b.textContent="Commands selected · use Copy";}
 }
});
document.addEventListener("click",evt=>{
 const a=evt.target.closest('a[href^="#"]');
 if(!a||evt.defaultPrevented||evt.ctrlKey||evt.metaKey||evt.altKey||evt.shiftKey)return;
 evt.preventDefault();
 if(a.classList.contains("skip")){main.focus();return;}
 const dest=a.getAttribute("href");
 if(location.hash!==dest)history.pushState(null,"",dest);
 render(true);
 if(page==="components"&&params.has("component"))document.querySelector(".case-panel")?.scrollIntoView({block:"center"});
});
window.addEventListener("popstate",()=>render(true));
window.addEventListener("hashchange",()=>render(true));
render();
})();

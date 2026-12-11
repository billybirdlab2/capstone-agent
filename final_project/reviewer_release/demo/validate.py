"""Independent checks possible with the distributed records and the recorded runner."""
import math
from collections import Counter
from schemas import CASE_FIELDS, TRACE_FIELDS, fields_ok, valid_event
from pathlib import Path
from export_evidence import HERE, GROUNDING, STAGES, build_controls, check, diagnostic, json_bytes, loads, policy, sha, unique, runtime_cases

SCOPE = "Recomputed source cohorts, exported trace transitions, and original fixed-policy inspections. Full private provider chains are covered only by the retained original verification receipt."


def check_fixture(fixture):
    final = policy.evidence_decision(fixture["kind"], fixture["observations"])
    return final


def release_files(root):
    root = root.resolve()
    manifest = root / "SHA256SUMS.txt"
    check(manifest.is_file() and not manifest.is_symlink(), "Missing release SHA256SUMS.txt")
    files = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        path = Path(name)
        check(policy.hashstr(digest) and not path.is_absolute() and '..' not in path.parts and
              name != "SHA256SUMS.txt" and path.as_posix() == name and path not in files, "Unsafe or duplicate release entry")
        target = root / path
        check(target.resolve() == target and target.is_file() and sha(target.read_bytes()) == digest,
              "Missing file, symlink or release digest mismatch: " + name)
        files.append(path)
    check(files, "Empty release manifest")
    expected = {p.relative_to(root) for p in root.rglob("*") if p.is_file() and p != manifest and
                p.name != ".DS_Store" and not p.name.startswith("._") and
                not set(p.relative_to(root).parts) & {".git", "__pycache__"} and p.suffix != ".pyc"}
    check(set(files) == expected, "Manifest differs from files present: " + str(sorted(str(p) for p in set(files)^expected)[:6]))
    return files


def is_projection(observed, full):
    if isinstance(observed, dict):
        return isinstance(full, dict) and all(k in full and is_projection(v,full[k]) for k,v in observed.items())
    if isinstance(observed, list):
        return isinstance(full,list) and len(observed)==len(full) and all(is_projection(a,b) for a,b in zip(observed,full))
    return type(observed) is type(full) and observed == full


def verify_diagnostic(trace, case, data, execution=None):
    events = trace["events"]
    kind, arm = data["kind"], trace["policy"]
    overnight = arm in {"A","B","C","D"}
    cap = policy.MAX_CALLS[arm] if overnight else 3
    check(is_projection(events[0]["observation"],diagnostic.initial(data)), "Initial observation differs from fixture")
    cursor, turns, observed = 1, 0, {}
    if execution is not None:
        execution.append({"stage":"source adapter", "sequence":events[0]["seq"], "output":diagnostic.initial(data)})
    while cursor < len(events):
        packet = None
        if events[cursor]["event"] == "model_request":
            check(turns < cap, "Model decision cap exceeded")
            r = events[cursor]
            packet = (policy.encode_packet(arm,case,data,observed,turns,diagnostic) if overnight
                      else diagnostic.packet(case,data,observed,2-len(observed),cap-turns))
            check(r["packet_sha256"] == policy.digest(packet), "Reconstructed request hash differs")
            if "choices" in r:
                check(packet["choices"] == r["choices"] and r["remaining_inspections"] == 2-len(observed) and
                      r["remaining_model_decisions"] == cap-turns and is_projection(r["observations"], observed),
                      "Stored menu, observation history or remaining budget differs")
            else:
                check(len(packet["choices"]) == r["choice_count"], "Stored menu count differs")
            if execution is not None:
                execution.append({"stage":"model request", "sequence":r["seq"], "packet":packet, "sha256":policy.digest(packet), "matches_original_request_hash":True})
            turns += 1
            cursor += 1
        e = events[cursor]
        check(e["event"] == "decision" and (e["authority"] == "model") == (packet is not None), "Unexpected decision authority")
        cursor += 1
        action = e["decision"]
        if execution is not None:
            execution.append({"stage":"recorded decision", "sequence":e["seq"], "record":e, "validation":"accepted" if e["valid"] else "rejected; stop"})
        if not e["valid"]:
            check(action is None and cursor == len(events), "Invalid turn did not stop")
            break
        if packet is None:
            check(arm in {"C","D"}, "Unexpected Python finalizer")
            _, expected = policy._automatic(arm, trace["final"]["cohort"], kind, observed, turns, diagnostic)
            check(action == expected, "Python finalizer differs")
        elif overnight:
            proposal = e["index"] if arm in {"B","D"} else action
            decoded, _ = policy.decode(arm,packet,proposal,policy.digest(packet))
            check(decoded == action, "Decision outside current menu")
        else:
            check(action in packet["choices"], "Decision outside current menu")
        if action["action"] != "inspect":
            check(cursor == len(events), "Decision after stop")
            break
        tool = action["target"]
        check(tool not in observed and len(observed) < 2, "Duplicate or overbudget inspection")
        request, feedback = events[cursor:cursor+2]
        cursor += 2
        check(request["event"]=="inspection_request" and feedback["event"]=="feedback" and
              request["tool"] == feedback["tool"] == tool, "Unexpected tool dispatch")
        actual = diagnostic.dispatch(data, tool)
        check(policy.digest(actual)==feedback["observation_sha256"] and is_projection(feedback["observation"],actual),
              "Recomputed tool output disagrees with archived feedback")
        observed[tool] = actual
        if execution is not None:
            execution.append({"stage":"Python tool execution", "sequence":feedback["seq"], "tool":tool, "output":actual, "sha256":policy.digest(actual), "matches_original_observation_hash":True})
    row = trace["evaluation"]
    if overnight:
        complete = all(t in observed for t in policy.required_tools(kind))
        check(complete == (row["required_evidence_complete"]=="True"), "Recorded evidence completeness differs")
        check(row["evidence_digest"]==policy.digest({t:policy.digest(o) for t,o in observed.items()}),
              "Endpoint evidence digest differs")
        check(int(row["model_calls_attempted"])==turns and int(row["inspections"])==len(observed), "Resource counts differ")
    else:
        check(int(row["fresh_model_calls"])==turns and int(row["tool_calls"])==len(observed),"Rich resource counts differ")
    if execution is not None:
        execution.append({"stage":"independent numerical check", "required_tools":list(policy.required_tools(kind)), "observed_tools":list(observed), "output":policy._audited_terminal(kind,observed), "overall_gate_status":policy.gate_status(data)})
    return len(observed)


def verify_primary(trace):
    events, row = trace["events"], trace["evaluation"]
    kind = "qualification" if trace["case_id"]=="C09" else "spatial_summary"
    allowed = {"gate","remove","restart"} if kind=="qualification" else {"native","dino","sam"}
    seen, pending, ended, tools = {}, None, False, 0
    decisions = 0
    for i,e in enumerate(events):
        check(not ended, "Action after terminal decision")
        if e["event"] in {"initial","tool"}:
            route = e["route"]
            ob = e.get("numeric_observation",e.get("observation"))
            check(route in allowed and route not in seen and policy.hashstr(e["artifact_sha256"]) and
                  policy.hashstr(e["receipt_sha256"]), "Unbound route observation")
            if i == 0:
                check(e["event"]=="initial" and route==("gate" if kind=="qualification" else "native"), "Unexpected start")
            else:
                check(e["event"]=="tool" and route==pending, "Result without matching request")
                tools += 1
            check(ob["status"]=="available" and isinstance(ob["eligible"],bool) and
                  all(policy.natural(v) for k,v in ob.items() if k in {"count","checks_passed","checks_failed","checks_blocked"}),
                  "Malformed route observation")
            seen[route], pending = ob, None
            continue
        check(e["event"]=="decision" and pending is None and policy.hashstr(e["receipt_sha256"]), "Unexpected turn")
        decisions += 1
        action = e["decision"]
        if not e["valid"]:
            check(action is None, "Rejected response carries an executable action")
            ended = True
            continue
        check(set(action) == {"action","target","reason"} and action["reason"] in
              {"available_evidence","check_alternative","weak_evidence","unresolved","check_continuity"}, "Invalid structured action")
        if "packet" in e:
            check([action["action"],action["target"]] in e["packet"]["choices"] and e["packet"]["observed"]==seen,
                  "Decision outside recorded menu or observation history")
        if action["action"]=="inspect":
            pending = action["target"]
            check(pending in allowed-seen.keys() and tools < (3 if trace["case_id"]=="C09" else 2), "Unavailable inspection")
        elif action["action"]=="select":
            check(seen.get(action["target"],{}).get("eligible") and action["target"]==row["route"], "Ineligible or unobserved selection")
            ended = True
        else:
            check(action["action"]=="needs_human" and action["target"] is None,"Unknown action")
            ended = True
    check(ended and not pending and tools == int(row["tool_calls"]), "Missing terminal or incorrect tool count")
    check(decisions==(int(row["model_calls"]) if trace["policy"]!="conditional" else tools+1),"Decision count differs")
    return tools


def verify_trace(trace, cases):
    check(fields_ok(trace, TRACE_FIELDS) and trace["display_mode"]=="recorded", "Invalid trace schema")
    ev = trace["events"]
    check(all(valid_event(e) for e in ev), "Unknown or missing event fields")
    check(ev and ev[0]["event"]=="initial" and [e["seq"] for e in ev]==list(range(ev[0]["seq"],ev[0]["seq"]+len(ev))),
          "Event sequence mismatch")
    check(trace["projection_sha256"]==sha(json_bytes([ev,trace["final"],trace["evaluation"]])), "Projection digest mismatch")
    if trace["case_id"].startswith("C"):
        return verify_primary(trace)
    return verify_diagnostic(trace,*cases[trace["case_id"]])


def wilson(k,n):
    z=1.96
    p=k/n
    d=1+z*z/n
    centre=(p+z*z/(2*n))/d
    half=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/d
    return max(0,centre-half),min(1,centre+half)


def verify_totals(data):
    t=data["tables"]
    expected=[(32,20,0),(32,20,0),(33,21,3),(33,21,28),(36,22,14)]
    for r,(loc,cat,calls) in zip(data["grounding"],expected):
        check((r["loc"],r["category"],r["tool_calls"],r["reviewed"])==(loc,cat,calls,205),"Grounding results changed")
        groups=[s for s in t["primarySummary"] if s["scope"]=="spatial_summary" and s["stage"] in STAGES and s["policy"]==r["policy"]]
        for col in ("loc","category","tool_calls","model_calls"):
            check(sum(int(s[col]) for s in groups)==r[col], "Published policy summary differs")
    for p,n,s in (("fixed",5,5),("single",5,0),("iterative",3,1)):
        rows=[r for r in t["rich"] if r["policy"]==p]
        check(len(rows)==5 and sum(r["status"]=="COMPLETE" for r in rows)==n and
              sum(r["reviewed_endpoint"]=="True" for r in rows)==s, "Rich diagnosis counts differ")
    rows=t["trials"]
    check(len(rows)==len({r["slot_id"] for r in rows})==168 and all(r["verified"]=="True" for r in rows),"Trial coverage differs")
    check(sum(r["invalid_json"]=="1" or r["invalid_menu"]=="1" for r in rows)==96,"Invalid response count differs")
    for r in rows:
        check((r["supported_success"]=="True")==all(r[k]=="True" for k in ("verified","correct","required_evidence_complete")),
              "Unsupported result counted")
    for arm,real,synthetic in zip("ABCD",[3,1,11,15],[2,0,4,8]):
        for c,n,s in (("real",30,real),("synthetic",12,synthetic)):
            subset=[r for r in rows if r["arm"]==arm and r["cohort"]==c]
            group=unique(t["arms"],arm=arm,cohort=c)
            check(len(subset)==n and sum(r["supported_success"]=="True" for r in subset)==s==int(group["successes"]),
                  "Architecture results differ")
    idx=t["index"]
    fresh=[r for r in idx if int(r["model_calls"])>0]
    repeated=[r for r in fresh if r["stage"]=="reliability"]
    check(len(fresh)==55 and sum(r["feedback_observed"]=="PASS" for r in fresh)==19,"Fresh feedback count differs")
    check(Counter(r["case"] for r in repeated)=={c:5 for c in ["C01","C03","C04","C08","C09"]},"Repeat cohort differs")
    for k,n in [("technical_pass",24),("contract_pass",25),("feedback_observed",14)]:
        check(sum(r[k]=="PASS" for r in repeated)==n,"Repeat endpoint changed")
        all5=sum(all(r[k]=="PASS" for r in repeated if r["case"]==cid) for cid in {r["case"] for r in repeated})
        check(int(unique(t["allFive"],endpoint=k)["successful_all_five"])==all5,"All-five endpoint differs")
    for r in t["intervals"]:
        n=int(r["eligible"])
        if n:
            lo,hi=wilson(int(r["success"]),n)
            check(abs(lo-float(r["lower_95"]))<1e-8 and abs(hi-float(r["upper_95"]))<1e-8,"Wilson interval differs")
    check(len(t["baselines"])==len({r["case_id"] for r in t["baselines"]})==17 and
          all(r["verified"]==r["supported_success"]=="True" for r in t["baselines"]),"Fixed baseline differs")
    return {"grounding_development_frames":14,"reviewed_objects":205,"tracking_questions":5,"repeat_trials":25,
            "fresh_primary_trials":55,"architecture_trials":168,"supported_architecture_outcomes":44,
            "invalid_format_or_menu":96,"distinct_fixed_cases":17}


def verify_data(data):
    check(data["schema_version"]==1 and all(fields_ok(c,CASE_FIELDS) and c["case_id"]==k for k,c in data["cases"].items()),"Invalid case schema")
    cases=runtime_cases()
    counts=verify_totals(data)
    for trace in data["traces"].values():
        verify_trace(trace,cases)
    for f in data["fixtures"]:
        a=check_fixture(f)
        check(a and (a["target"] or "needs_human")==f["expected"],"Checker differs from independent reference "+f["id"])
    return dict(verification_scope=SCOPE, checked_trace_keys=len(data["traces"]), distinct_excerpt_sources=len(
        {(t["source"],t["locator"]) for t in data["traces"].values()}), **counts)

/* Browser port of vendor/policy.py evidence_decision for released, typed fixtures. */
function inspectFixture(fixture) {
  const {kind, observations} = fixture;
  const abstain = {action: "needs_human", target: null, reason: "insufficient_evidence"};
  const natural = n => Number.isSafeInteger(n) && n >= 0;
  const finite = n => typeof n === "number" && Number.isFinite(n) && n >= 0;
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const require = ok => { if (!ok) throw new Error("Invalid measurements"); };
  const required = kind === "qualification" ? ["inspect_restart", "inspect_removal"] : ["inspect_continuity_A", "inspect_continuity_B"];
  if (!observations || required.some(k => !Object.prototype.hasOwnProperty.call(observations, k))) return null;
  const [left, right] = required.map(key => observations[key]);
  function inspectLane(record) {
    require(record.status === "available" && record.scope === kind && Array.isArray(record.source) && record.source.length > 0);
    const frames = record.frames;
    require(Array.isArray(frames) && frames.length === 3 && record.saved_frames === 3);
    let active = 0, visible = 0, off = 0;
    const signature = frames.map((f, i) => {
      const refresh = i === 0 || (kind === "technical_window" && i === 2);
      require(f.prompt_or_refresh === refresh && natural(f.frame) && f.frame === frames[0].frame + i &&
              finite(f.pts_s) && (i === 0 || f.pts_s > frames[i-1].pts_s) &&
              typeof f.frame_sha256 === "string" && /^[0-9a-f]{64}$/.test(f.frame_sha256) && natural(f.visible_count));
      if (kind === "technical_window") require(natural(f.active_registration_count));
      if (!refresh) {
        off++;
        visible += Number(f.visible_count > 0);
        active += Number(kind === "technical_window" && f.active_registration_count > 0);
      }
      return [f.frame, f.pts_s, f.frame_sha256, refresh];
    });
    require(off === record.saved_off_prompt && visible === record.off_prompt_with_visible);
    if (kind === "technical_window") require(active === record.off_prompt_with_active);
    return {signature, visible: visible > 0, active: active > 0};
  }
  function statuses(item, scope) {
    const rows = item.measurements;
    require(item.status === "available" && item.scope === scope && Array.isArray(rows) && rows.length > 0 &&
            Array.isArray(item.source) && item.source.length === rows.length + 1);
    require(rows.every(r => natural(r.capacity) && ["PASS", "FAIL", "BLOCKED"].includes(r.status)) &&
            new Set(rows.map(r => r.capacity)).size === rows.length);
    return new Set(rows.map(r => r.status));
  }
  let target;
  try {
    if (kind === "qualification") {
      const restart = statuses(left, "historical_restart"), remove = statuses(right, "historical_remove");
      require(left.source[0] === right.source[0]);
      if (!restart.has("PASS") && remove.size === 1 && remove.has("PASS")) {
        if (left.reason === "boundary_reproduction") target = "restart_boundary";
        if (left.reason === "other") target = "other_restart_failure";
      } else if (restart.size === 1 && restart.has("PASS") && !(remove.size === 1 && remove.has("PASS"))) {
        target = "removal_failure";
      }
    } else {
      const a = inspectLane(left), b = inspectLane(right);
      require(same(a.signature, b.signature) && same(left.source, right.source));
      if (kind === "technical_window") {
        if (a.active !== b.active || a.visible !== b.visible) target = "mixed_routes";
        else if (a.active) target = a.visible ? "registration_and_visibility" : "registration_only";
        else target = a.visible ? "visibility_only" : "neither_property";
      }
      if (kind === "saved_window") {
        if (a.visible) target = b.visible ? "both_routes" : "route_A_only";
        else target = b.visible ? "route_B_only" : "neither_route";
      }
    }
  } catch (_) {
    return abstain;
  }
  return target ? {action:"select_diagnosis", target, reason:"observed_support"} : abstain;
}
if (typeof module !== "undefined" && module.exports) module.exports = inspectFixture;

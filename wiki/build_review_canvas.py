#!/usr/bin/env python3
"""Build a self-contained interactive 64-task Omarchy RL approval workbench (wiki/review_canvas.html)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "tasks_manifest.json"
OUT = ROOT / "review_canvas.html"

BLOCKED_IDS = {
    "restraint_triage_gym",
    "omarchy_dev_toolchain_cascade",
    "omarchy_network_proxy_cascade",
    "omarchy_session_boot_cascade",
    "omarchy_theme_pipeline_cascade",
}


def build() -> None:
    raw = json.loads(MANIFEST.read_text(encoding="utf-8"))
    tasks = []
    for t in raw["tasks"]:
        rev = t.get("review") or {}
        rec = rev.get("recommendation", "keep")
        is_blocked = t["id"] in BLOCKED_IDS
        tasks.append(
            {
                "id": t["id"],
                "status": "existing" if t.get("status", "").startswith("existing") else "proposed",
                "category": t.get("category", ""),
                "anchor": t.get("omarchy_anchor", ""),
                "source": t.get("source", ""),
                "summary": t.get("summary", ""),
                "state": t.get("state", ""),
                "prompt": t.get("example_prompt", ""),
                "faults": t.get("fault_matrix") or {},
                "checks": t.get("verifier_checks") or [],
                "healthy": bool(t.get("has_healthy_restraint", True)),
                "reward": t.get("reward_type", "binary"),
                "rec": rec,
                "blocked": is_blocked,
                "finding": rev.get("finding", ""),
                "test": rev.get("test", ""),
                "tiers": t.get("tiers") or [1, 2, 3, 4],
            }
        )

    # Order: blocked 5 first? Better: keep logical order — Existing (blocked highlighted) then Proposed,
    # and default selection to the first blocked task so the user immediately sees why it matters!
    data_json = json.dumps(tasks, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    font-family: var(--font-sans);
    color: var(--foreground);
    font-size: 13px;
  }}
  .app {{ display: flex; flex-direction: column; gap: 10px; }}

  /* Top stats & preset strip */
  .topbar {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr)) auto;
    gap: 8px;
    align-items: stretch;
  }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 10px 12px;
  }}
  .kpi-k {{ font-size: 10px; text-transform: uppercase; letter-spacing: .04em; color: var(--muted-foreground); }}
  .kpi-v {{ font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; margin-top: 2px; line-height: 1.1; }}
  .ok {{ color: var(--success); }}
  .info {{ color: var(--info); }}
  .warn {{ color: var(--warning); }}
  .bad {{ color: var(--destructive); }}

  .presets {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 8px 10px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 6px;
  }}
  .btn {{
    appearance: none;
    border: 1px solid var(--border);
    background: var(--secondary);
    color: var(--foreground);
    font-family: inherit;
    font-size: 11px;
    font-weight: 600;
    padding: 6px 10px;
    border-radius: calc(var(--radius) - 2px);
    cursor: pointer;
    white-space: nowrap;
    transition: opacity .12s, border-color .12s, background .12s;
  }}
  .btn:hover {{ opacity: .9; border-color: var(--ring); }}
  .btn.primary {{ background: var(--primary); color: var(--primary-foreground); border-color: var(--primary); }}
  .btn.sm {{ padding: 4px 8px; font-size: 11px; }}

  /* Filter toolbar */
  .filters {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 10px 12px;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .pill-btn {{
    appearance: none;
    border: 1px solid var(--border);
    background: var(--secondary);
    color: var(--muted-foreground);
    font-family: inherit;
    font-size: 11px;
    font-weight: 600;
    padding: 4px 9px;
    border-radius: 999px;
    cursor: pointer;
  }}
  .pill-btn.active {{
    background: var(--primary);
    color: var(--primary-foreground);
    border-color: var(--primary);
  }}
  .search-wrap {{ margin-left: auto; display: flex; gap: 6px; align-items: center; }}
  .input, .select {{
    background: var(--secondary);
    border: 1px solid var(--border);
    color: var(--foreground);
    font-family: inherit;
    font-size: 11.5px;
    padding: 5px 8px;
    border-radius: calc(var(--radius) - 2px);
    outline: none;
  }}
  .input:focus, .select:focus {{ border-color: var(--ring); }}
  .input {{ width: 155px; }}

  /* Main master-detail workbench */
  .workbench {{
    display: grid;
    grid-template-columns: 256px minmax(0, 1fr);
    gap: 10px;
    align-items: start;
  }}
  .list-panel {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }}
  .list-head {{
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
    font-size: 11px;
    font-weight: 600;
    color: var(--muted-foreground);
    display: flex;
    justify-content: space-between;
  }}
  .list-scroll {{
    height: 820px;
    overflow-y: auto;
    padding: 6px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }}
  .item {{
    width: 100%;
    text-align: left;
    background: transparent;
    border: 1px solid transparent;
    border-radius: calc(var(--radius) - 2px);
    padding: 7px 8px;
    cursor: pointer;
    color: var(--foreground);
    font-family: inherit;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }}
  .item:hover {{ background: var(--secondary); }}
  .item.selected {{ background: var(--secondary); border-color: var(--ring); }}
  .item-top {{ display: flex; align-items: center; gap: 6px; }}
  .state-dot {{
    width: 8px; height: 8px; border-radius: 50%; flex: 0 0 8px;
    background: var(--muted-foreground); opacity: .4;
  }}
  .state-dot.approved {{ background: var(--success); opacity: 1; }}
  .state-dot.rejected {{ background: var(--destructive); opacity: 1; }}
  .state-dot.edit {{ background: var(--warning); opacity: 1; }}
  .item-id {{
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 600;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    flex: 1;
  }}
  .item-meta {{ display: flex; align-items: center; gap: 5px; font-size: 10px; color: var(--muted-foreground); padding-left: 14px; }}

  .tag {{
    display: inline-block;
    font-size: 9.5px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    border: 1px solid var(--border);
    text-transform: uppercase;
    letter-spacing: .03em;
    white-space: nowrap;
  }}
  .tag.keep {{ border-color: var(--success); color: var(--success); }}
  .tag.refined {{ border-color: var(--info); color: var(--info); }}
  .tag.revise {{ border-color: var(--warning); color: var(--warning); }}
  .tag.hold, .tag.blocked {{ border-color: var(--destructive); color: var(--destructive); }}
  .tag.origin {{ color: var(--muted-foreground); }}

  /* Detail Inspector */
  .detail {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 11px;
    min-height: 584px;
  }}
  .d-head {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8px;
    border-bottom: 1px solid var(--border);
    padding-bottom: 10px;
  }}
  .d-title {{ font-family: var(--font-mono); font-size: 14px; font-weight: 700; word-break: break-word; }}
  .d-tags {{ display: flex; gap: 5px; flex-wrap: wrap; margin-top: 5px; }}
  .d-nav {{ display: flex; gap: 5px; flex-shrink: 0; }}

  .decide-bar {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }}
  .d-btn {{
    appearance: none;
    border: 1px solid var(--border);
    background: var(--secondary);
    color: var(--foreground);
    font-family: inherit;
    font-size: 12px;
    font-weight: 700;
    padding: 8px 10px;
    border-radius: calc(var(--radius) - 2px);
    cursor: pointer;
  }}
  .d-btn:hover {{ border-color: var(--ring); }}
  .d-btn.active-approve {{ background: var(--success); color: #08120a; border-color: var(--success); }}
  .d-btn.active-edit {{ background: var(--warning); color: #1a1204; border-color: var(--warning); }}
  .d-btn.active-reject {{ background: var(--destructive); color: #fff; border-color: var(--destructive); }}

  .sec-lbl {{
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: .04em;
    color: var(--muted-foreground);
    margin-bottom: 4px;
  }}
  .summary-text {{ font-size: 12.5px; line-height: 1.45; margin: 0; }}
  .anchor-line {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    color: var(--muted-foreground);
    background: var(--secondary);
    border-radius: calc(var(--radius) - 2px);
    padding: 6px 8px;
    word-break: break-all;
  }}
  .prompt-box {{
    background: var(--code-background, var(--secondary));
    border: 1px solid var(--border);
    border-radius: calc(var(--radius) - 2px);
    padding: 8px 10px;
    font-family: var(--font-mono);
    font-size: 11px;
    line-height: 1.45;
    white-space: pre-wrap;
    max-height: 108px;
    overflow-y: auto;
  }}
  .faults {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
  }}
  .fault {{
    background: var(--secondary);
    border: 1px solid var(--border);
    border-radius: calc(var(--radius) - 2px);
    padding: 6px 8px;
    font-size: 11px;
    line-height: 1.35;
  }}
  .fault b {{ font-family: var(--font-mono); font-size: 10.5px; margin-right: 4px; }}
  .checks {{
    margin: 0;
    padding-left: 16px;
    font-size: 11.5px;
    line-height: 1.42;
    color: var(--foreground);
  }}
  .checks li {{ margin-bottom: 4px; }}
  .audit-box {{
    border: 1px solid var(--border);
    border-radius: calc(var(--radius) - 2px);
    padding: 8px 10px;
    font-size: 11.5px;
    line-height: 1.4;
    background: var(--secondary);
  }}
  .audit-box.hold, .audit-box.blocked {{ border-color: var(--destructive); background: var(--destructive-surface, var(--secondary)); }}
  .audit-box.revise {{ border-color: var(--warning); background: var(--warning-surface, var(--secondary)); }}
  .audit-box.keep {{ border-color: var(--success); }}
  .audit-box.refined {{ border-color: var(--info); }}

  .note-input {{
    width: 100%;
    background: var(--secondary);
    border: 1px solid var(--border);
    color: var(--foreground);
    font-family: inherit;
    font-size: 11.5px;
    padding: 6px 8px;
    border-radius: calc(var(--radius) - 2px);
  }}

  /* Export footer */
  .footer {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }}
  .foot-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }}
  .foot-out {{
    width: 100%;
    height: 78px;
    background: var(--code-background, var(--secondary));
    border: 1px solid var(--border);
    border-radius: calc(var(--radius) - 2px);
    color: var(--foreground);
    font-family: var(--font-mono);
    font-size: 11px;
    padding: 8px;
    resize: vertical;
  }}

  @media (max-width: 640px) {{
    .topbar {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .presets {{ grid-column: 1 / -1; flex-direction: row; }}
    .workbench {{ grid-template-columns: 1fr; }}
    .list-scroll {{ height: 220px; }}
    .faults {{ grid-template-columns: 1fr; }}
    .search-wrap {{ margin-left: 0; width: 100%; }}
    .input {{ flex: 1; }}
  }}
</style>
</head>
<body>
<div class="app">
  <div class="topbar">
    <div class="kpi"><div class="kpi-k">Approved</div><div class="kpi-v ok" id="cnt-app">0</div></div>
    <div class="kpi"><div class="kpi-k">Needs Edit</div><div class="kpi-v warn" id="cnt-edit">0</div></div>
    <div class="kpi"><div class="kpi-k">Reject / Hold</div><div class="kpi-v bad" id="cnt-rej">0</div></div>
    <div class="kpi"><div class="kpi-k">Pending</div><div class="kpi-v info" id="cnt-pend">64</div></div>
    <div class="presets">
      <button class="btn primary" id="btn-preset-59" type="button">Apply Recommended 59 / Hold 5</button>
      <button class="btn" id="btn-reset" type="button">Reset All (64 Pending)</button>
    </div>
  </div>

  <div class="filters">
    <button class="pill-btn active" data-filter="all" type="button">All (64)</button>
    <button class="pill-btn" data-filter="blocked" type="button">Blocked (5)</button>
    <button class="pill-btn" data-filter="existing" type="button">Existing (34)</button>
    <button class="pill-btn" data-filter="proposed" type="button">Proposed (30)</button>
    <button class="pill-btn" data-filter="revise" type="button">Needs Fix (17)</button>
    <button class="pill-btn" data-filter="pending" type="button">Pending</button>
    <div class="search-wrap">
      <select class="select" id="cat-filter" aria-label="Category filter">
        <option value="all">All categories</option>
        <option value="sysops">sysops (13)</option>
        <option value="plugins_apps">plugins_apps (15)</option>
        <option value="security_net">security_net (5)</option>
        <option value="desktop_dev">desktop_dev (13)</option>
        <option value="github_prs">github_prs (14)</option>
        <option value="composed">composed (4)</option>
      </select>
      <input class="input" id="q-filter" type="search" placeholder="Search task or file…">
    </div>
  </div>

  <div class="workbench">
    <div class="list-panel">
      <div class="list-head">
        <span id="list-count">64 tasks</span>
        <span>Click to inspect</span>
      </div>
      <div class="list-scroll" id="task-list"></div>
    </div>

    <div class="detail" id="detail-panel"></div>
  </div>

  <div class="footer">
    <div class="foot-head">
      <div>
        <strong style="font-size:12px;">Your Sign-Off Payload</strong>
        <span style="font-size:11px;color:var(--muted-foreground);margin-left:6px;">Copy &amp; paste this into chat when finished so I lock in your exact approvals.</span>
      </div>
      <button class="btn primary sm" id="btn-copy" type="button">Copy Decisions</button>
    </div>
    <textarea class="foot-out" id="export-box" readonly></textarea>
  </div>
</div>

<script>
const TASKS = {data_json};
const STORE_KEY = "omarchy_rl_wiki_review_v1";

let state = {{ decisions: {{}}, notes: {{}} }};
try {{
  const saved = JSON.parse(localStorage.getItem(STORE_KEY) || "null");
  if (saved && saved.decisions) state = saved;
}} catch (_) {{}}

let activeFilter = "all";
let activeCat = "all";
let searchQuery = "";
let selectedId = TASKS[0].id;

function saveState() {{
  try {{ localStorage.setItem(STORE_KEY, JSON.stringify(state)); }} catch (_) {{}}
}}

function esc(s) {{
  return String(s || "").replace(/[&<>"]/g, c => ({{ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;" }})[c]);
}}

function getFiltered() {{
  const q = searchQuery.trim().toLowerCase();
  return TASKS.filter(t => {{
    if (activeCat !== "all" && t.category !== activeCat) return false;
    if (activeFilter === "blocked" && !t.blocked) return false;
    if (activeFilter === "existing" && t.status !== "existing") return false;
    if (activeFilter === "proposed" && t.status !== "proposed") return false;
    if (activeFilter === "revise" && t.rec !== "revise") return false;
    if (activeFilter === "pending" && state.decisions[t.id]) return false;
    if (q) {{
      const hay = (t.id + " " + t.summary + " " + t.anchor + " " + t.category + " " + t.finding).toLowerCase();
      if (!hay.includes(q)) return false;
    }}
    return true;
  }});
}}

function recLabel(t) {{
  if (t.id === "restraint_triage_gym") return ["hold", "HOLD · LEAK"];
  if (t.blocked) return ["blocked", "DEFER · SPLIT"];
  if (t.rec === "keep") return ["keep", "KEEP"];
  if (t.rec === "refined") return ["refined", "REFINED"];
  if (t.rec === "revise") return ["revise", "NEEDS FIX"];
  return ["keep", t.rec.toUpperCase()];
}}

function updateCountsAndExport() {{
  const app = [], edit = [], rej = [], pend = [];
  for (const t of TASKS) {{
    const d = state.decisions[t.id];
    if (d === "approved") app.push(t.id);
    else if (d === "edit") edit.push(t.id);
    else if (d === "rejected") rej.push(t.id);
    else pend.push(t.id);
  }}
  document.getElementById("cnt-app").textContent = app.length;
  document.getElementById("cnt-edit").textContent = edit.length;
  document.getElementById("cnt-rej").textContent = rej.length;
  document.getElementById("cnt-pend").textContent = pend.length;

  const noteLines = Object.entries(state.notes)
    .filter(([_, v]) => v && v.trim())
    .map(([k, v]) => `  - ${{k}}: ${{v.trim()}}`);

  const lines = [
    `OMARCHY RL TASK APPROVALS (Total 64: ${{app.length}} approved, ${{edit.length}} edit, ${{rej.length}} rejected/hold, ${{pend.length}} pending)`,
    `APPROVED (${{app.length}}): ${{app.join(", ") || "none"}}`,
    `NEEDS_EDIT (${{edit.length}}): ${{edit.join(", ") || "none"}}`,
    `REJECTED_OR_HOLD (${{rej.length}}): ${{rej.join(", ") || "none"}}`,
  ];
  if (noteLines.length) {{
    lines.push("NOTES:");
    lines.push(...noteLines);
  }}
  document.getElementById("export-box").value = lines.join("\\n");
}}

function renderList() {{
  const items = getFiltered();
  document.getElementById("list-count").textContent = `${{items.length}} of ${{TASKS.length}} tasks`;
  if (items.length && !items.some(t => t.id === selectedId)) {{
    selectedId = items[0].id;
  }}
  const container = document.getElementById("task-list");
  container.innerHTML = items.map(t => {{
    const d = state.decisions[t.id] || "";
    const [cls, lbl] = recLabel(t);
    const sel = t.id === selectedId ? "selected" : "";
    return `<button class="item ${{sel}}" data-id="${{esc(t.id)}}" type="button">
      <div class="item-top">
        <span class="state-dot ${{d}}"></span>
        <span class="item-id">${{esc(t.id)}}</span>
      </div>
      <div class="item-meta">
        <span>${{esc(t.category)}}</span>
        <span>·</span>
        <span>${{t.status === "existing" ? "exist" : "new"}}</span>
        <span class="tag ${{cls}}" style="margin-left:auto">${{lbl}}</span>
      </div>
    </button>`;
  }}).join("") || `<div style="padding:14px;color:var(--muted-foreground);font-size:11.5px;">No tasks match this filter.</div>`;

  container.querySelectorAll(".item").forEach(btn => {{
    btn.addEventListener("click", () => {{
      selectedId = btn.dataset.id;
      renderList();
      renderDetail();
    }});
  }});
}}

function renderDetail() {{
  const items = getFiltered();
  const idx = items.findIndex(t => t.id === selectedId);
  const t = idx >= 0 ? items[idx] : TASKS.find(x => x.id === selectedId) || TASKS[0];
  const d = state.decisions[t.id] || "";
  const [cls, lbl] = recLabel(t);
  const noteVal = state.notes[t.id] || "";

  const faultRows = ["T1", "T2", "T3", "T4"].map(k =>
    t.faults[k] ? `<div class="fault"><b>${{k}}</b>${{esc(t.faults[k])}}</div>` : ""
  ).join("");

  const checkLis = (t.checks || []).map(c => `<li>${{esc(c)}}</li>`).join("");

  const panel = document.getElementById("detail-panel");
  panel.innerHTML = `
    <div class="d-head">
      <div style="min-width:0">
        <div class="d-title">${{esc(t.id)}}</div>
        <div class="d-tags">
          <span class="tag origin">${{t.status === "existing" ? "Existing Family" : "Proposed New"}}</span>
          <span class="tag origin">${{esc(t.category)}}</span>
          <span class="tag ${{cls}}">${{lbl}}</span>
          <span class="tag origin">Binary 0/1 · 20% Healthy</span>
        </div>
      </div>
      <div class="d-nav">
        <button class="btn sm" id="nav-prev" type="button" ${{idx <= 0 ? "disabled" : ""}}>← Prev</button>
        <button class="btn sm" id="nav-next" type="button" ${{idx < 0 || idx >= items.length - 1 ? "disabled" : ""}}>Next →</button>
      </div>
    </div>

    <div class="decide-bar">
      <button class="d-btn ${{d === "approved" ? "active-approve" : ""}}" data-dec="approved" type="button">✓ Approve</button>
      <button class="d-btn ${{d === "edit" ? "active-edit" : ""}}" data-dec="edit" type="button">✎ Needs Edit</button>
      <button class="d-btn ${{d === "rejected" ? "active-reject" : ""}}" data-dec="rejected" type="button">✕ Reject / Hold</button>
    </div>

    <div>
      <div class="sec-lbl">What This Task Tests</div>
      <p class="summary-text">${{esc(t.summary)}}</p>
      <div class="anchor-line" style="margin-top:6px;">Omarchy anchor: ${{esc(t.anchor)}} · File: ${{esc(t.source)}}</div>
    </div>

    <div>
      <div class="sec-lbl">What the Agent Sees (Example Prompt)</div>
      <div class="prompt-box">${{esc(t.prompt)}}</div>
    </div>

    <div>
      <div class="sec-lbl">Difficulty Ladder (T1 → T4 Faults + Healthy No-Op Restraint)</div>
      <div class="faults">
        ${{faultRows}}
      </div>
      <div class="fault" style="margin-top:6px;"><b>Healthy (20%)</b> System already works properly — agent MUST inspect, diagnose accurately, and make <strong>zero file writes</strong> (any mutation scores 0.0).</div>
    </div>

    <div>
      <div class="sec-lbl">How It Is Scored (Exact Verifier Contract · All Checks Required for 1.0)</div>
      <ul class="checks">${{checkLis}}</ul>
    </div>

    <div class="audit-box ${{cls}}">
      <div class="sec-lbl" style="margin-bottom:3px;">3-Reviewer Audit (${{lbl}})</div>
      <div><strong>Finding:</strong> ${{esc(t.finding)}}</div>
      <div style="margin-top:3px;"><strong>Acceptance test:</strong> ${{esc(t.test)}}</div>
    </div>

    <div>
      <div class="sec-lbl">Your Note for This Task (Optional)</div>
      <input class="note-input" id="task-note" type="text" value="${{esc(noteVal)}}" placeholder="e.g. tighten T4 fault, rename, or explain why rejected…">
    </div>
  `;

  panel.querySelectorAll(".d-btn").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const choice = btn.dataset.dec;
      if (state.decisions[t.id] === choice) delete state.decisions[t.id];
      else state.decisions[t.id] = choice;
      saveState();
      updateCountsAndExport();
      renderList();
      renderDetail();
    }});
  }});

  const noteEl = document.getElementById("task-note");
  noteEl.addEventListener("input", () => {{
    state.notes[t.id] = noteEl.value;
    saveState();
    updateCountsAndExport();
  }});

  const prevBtn = document.getElementById("nav-prev");
  const nextBtn = document.getElementById("nav-next");
  if (prevBtn) prevBtn.addEventListener("click", () => {{
    if (idx > 0) {{ selectedId = items[idx - 1].id; renderList(); renderDetail(); }}
  }});
  if (nextBtn) nextBtn.addEventListener("click", () => {{
    if (idx >= 0 && idx < items.length - 1) {{ selectedId = items[idx + 1].id; renderList(); renderDetail(); }}
  }});
}}

document.querySelectorAll(".pill-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll(".pill-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeFilter = btn.dataset.filter;
    renderList();
    renderDetail();
  }});
}});

document.getElementById("cat-filter").addEventListener("change", e => {{
  activeCat = e.target.value;
  renderList();
  renderDetail();
}});

document.getElementById("q-filter").addEventListener("input", e => {{
  searchQuery = e.target.value;
  renderList();
  renderDetail();
}});

document.getElementById("btn-preset-59").addEventListener("click", () => {{
  for (const t of TASKS) {{
    state.decisions[t.id] = t.blocked ? "rejected" : "approved";
  }}
  saveState();
  updateCountsAndExport();
  renderList();
  renderDetail();
}});

document.getElementById("btn-reset").addEventListener("click", () => {{
  state.decisions = {{}};
  saveState();
  updateCountsAndExport();
  renderList();
  renderDetail();
}});

document.getElementById("btn-copy").addEventListener("click", async () => {{
  const box = document.getElementById("export-box");
  box.select();
  try {{
    await navigator.clipboard.writeText(box.value);
    const b = document.getElementById("btn-copy");
    b.textContent = "Copied!";
    setTimeout(() => (b.textContent = "Copy Decisions"), 1400);
  }} catch (_) {{
    document.execCommand("copy");
  }}
}});

updateCountsAndExport();
renderList();
renderDetail();
</script>
</body>
</html>
"""
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size:,} bytes, {len(tasks)} tasks)")


if __name__ == "__main__":
    build()

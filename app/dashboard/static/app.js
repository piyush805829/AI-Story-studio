let activeStoryId = null;
let activeSnapshot = null;

const $ = (id) => document.getElementById(id);

function showToast(msg, isError = false) {
  const t = $("toast");
  t.textContent = msg;
  t.style.borderColor = isError ? "#ef4444" : "#3b82f6";
  t.style.background = isError ? "#450a0a" : "#172554";
  t.classList.remove("hidden");
  setTimeout(() => t.classList.add("hidden"), 6000);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
  return data;
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  if (tabName === "analytics") refreshAnalyticsOnOpen();
  if (tabName === "autopost") refreshAutoPostOnOpen();
}

async function loadMeta() {
  const meta = await api("/api/meta");
  const fillSelect = (el, items, isMap = false) => {
    el.innerHTML = "";
    if (isMap) {
      Object.entries(items).forEach(([k, v]) => {
        const opt = document.createElement("option");
        opt.value = k; opt.textContent = v;
        el.appendChild(opt);
      });
    } else {
      items.forEach((v) => {
        const opt = document.createElement("option");
        opt.value = v; opt.textContent = v;
        el.appendChild(opt);
      });
    }
  };
  fillSelect($("sel-genre"), meta.genres);
  $("sel-genre").value = "Thriller";
  fillSelect($("sel-format"), meta.formats);
  fillSelect($("sel-model"), meta.flow_models);
  fillSelect($("sel-caption"), meta.caption_styles);
  $("sel-caption").value = "Storytelling captions";
  fillSelect($("timeline-caption-style"), meta.caption_styles);
  fillSelect($("render-caption-style"), meta.caption_styles);
  fillSelect($("export-preset"), meta.export_presets, true);
}

async function loadStories() {
  const stories = await api("/api/stories");
  const list = $("story-list");
  list.innerHTML = stories.length ? "" : '<div class="muted">No stories yet.</div>';
  stories.forEach((s) => {
    const item = document.createElement("div");
    item.className = "story-item" + (s.story_id === activeStoryId ? " active" : "");
    item.innerHTML = `
      <div class="story-item-info">
        <div class="st-title"></div>
        <div class="st-sub">${s.genre} • ${s.language} • ${s.stage}</div>
      </div>
      <button class="btn-delete-item" title="Delete project" type="button">🗑️</button>
    `;
    item.querySelector(".st-title").textContent = s.title;
    item.onclick = () => selectStory(s.story_id);
    const delBtn = item.querySelector(".btn-delete-item");
    if (delBtn) {
      delBtn.onclick = (e) => {
        e.stopPropagation();
        confirmDeleteStory(s.story_id, s.title);
      };
    }
    list.appendChild(item);
  });
}

async function confirmDeleteStory(storyId, title) {
  const name = title || storyId;
  const ok = confirm(`⚠️ Are you sure you want to permanently delete "${name}"?\n\nThis will remove all generated video clips, voice tracks, project files, and database records.`);
  if (!ok) return;

  try {
    showToast(`Deleting project "${name}"...`);
    await api(`/api/stories/${storyId}?delete_files=true`, { method: "DELETE" });
    showToast(`🗑️ Project "${name}" deleted.`);

    if (activeStoryId === storyId) {
      activeStoryId = null;
      activeSnapshot = null;
      clearProjectView();
      switchTab("create");
    }
    await loadStories();
  } catch (err) {
    showToast(`Delete failed: ${err.message}`, true);
  }
}

function clearProjectView() {
  $("active-title").textContent = "Select or Create a Story";
  $("active-meta").textContent = "Ready to direct, generate, edit, and render.";
  $("stage-badge").textContent = "IDLE";
  $("progress-text").textContent = "0 / 0 Clips";
  $("progress-fill").style.width = "0%";
  const btnDel = $("btn-delete-active-story");
  if (btnDel) btnDel.classList.add("hidden");

  $("concept-summary").innerHTML = "";
  $("storyboard-img").classList.add("hidden");
  $("shots-grid").innerHTML = "";
  $("characters-grid").innerHTML = "";
  $("locations-grid").innerHTML = "";
  $("gen-table-wrap").innerHTML = "";
  $("clips-review-grid").innerHTML = "";
  $("audio-list").innerHTML = "";
  $("audio-warnings").innerHTML = "";
  $("timeline-visual").innerHTML = "";
  $("timeline-json").value = "";
  $("final-video-player").classList.add("hidden");
  $("final-thumb-img").classList.add("hidden");
  $("render-summary").textContent = "No render yet.";
  $("qc-results").innerHTML = "Run render to view full QC verification.";
  $("dist-stats").innerHTML = "";
  $("ep-timeline-visual").innerHTML = "";
  $("ep-cards-grid").innerHTML = "";
  $("continuity-results").innerHTML = "";
  ["instagram_reels", "youtube_shorts", "youtube_full_film"].forEach(plat => {
    const wrap = $(`table-${plat}`);
    if (wrap) wrap.innerHTML = "";
  });
}

async function selectStory(storyId) {
  activeStoryId = storyId;
  activeSnapshot = await api(`/api/stories/${storyId}`);
  renderSnapshot();
  await loadStories();
}

function renderSnapshot() {
  if (!activeSnapshot) {
    clearProjectView();
    return;
  }
  const s = activeSnapshot.story;
  $("active-title").textContent = s.title;
  $("active-meta").textContent = `${s.genre} • ${s.language} • ${s.video_format} (${s.target_duration_seconds}s) • Folder: ${s.project_dir}`;
  $("stage-badge").textContent = s.stage.toUpperCase();
  const btnDel = $("btn-delete-active-story");
  if (btnDel) {
    btnDel.classList.remove("hidden");
    btnDel.onclick = () => confirmDeleteStory(s.story_id, s.title);
  }
  const gp = activeSnapshot.generation_progress;
  $("progress-text").textContent = `${gp.clips_completed} / ${gp.clips_total} Clips (${gp.percent}%)`;
  $("progress-fill").style.width = `${gp.percent}%`;

  // Concept & Screenplay
  const c = activeSnapshot.concept;
  const sp = activeSnapshot.screenplay;
  $("concept-summary").innerHTML = c ? `
    <div class="mini-card">
      <h4>${c.story_title}</h4>
      <p><strong>Logline:</strong> ${c.logline}</p>
      <p><strong>Theme:</strong> ${c.main_theme}</p>
      <p><strong>Hook:</strong> ${c.structure.opening_hook}</p>
      <p><strong>Climax:</strong> ${c.structure.climax}</p>
    </div>
    <div class="mini-card">
      <h4>Screenplay (${sp ? sp.scenes.length : 0} Scenes)</h4>
      ${(sp?.scenes || []).map(sc => `<p><strong>Scene ${sc.scene_number} (${sc.estimated_duration}s):</strong> ${sc.narration}</p>`).join("")}
    </div>` : "";

  const sbImg = $("storyboard-img");
  sbImg.src = `/api/stories/${s.story_id}/media/05_STORYBOARD/storyboard.png?t=${Date.now()}`;
  sbImg.classList.remove("hidden");

  $("shots-grid").innerHTML = (activeSnapshot.shots || []).map(sh => `
    <div class="mini-card">
      <h4>${sh.shot_id} • ${sh.estimated_duration}s (${sh.transition})</h4>
      <p><strong>Camera:</strong> ${sh.camera_angle} | ${sh.camera_movement}</p>
      <p><strong>Narration:</strong> ${sh.narration || "(none)"}</p>
      <p><strong>Flow Prompt:</strong> ${sh.flow_prompt.slice(0, 180)}...</p>
    </div>`).join("");

  // Bibles
  $("characters-grid").innerHTML = (activeSnapshot.characters || []).map(ch => `
    <div class="mini-card">
      <h4>${ch.name} (${ch.character_id})</h4>
      <p><strong>Age/Build:</strong> ${ch.age_range}, ${ch.body_type}</p>
      <p><strong>Face/Hair:</strong> ${ch.face_shape}, ${ch.hairstyle}</p>
      <p><strong>Clothing:</strong> ${ch.clothing}</p>
      <p><strong>Voice:</strong> ${ch.tts_voice_id} (${ch.voice_characteristics})</p>
      <p><strong>Approved Ref:</strong> ${ch.reference_views?.front_view ? "Ready" : "Pending Flow Image"}</p>
    </div>`).join("");

  $("locations-grid").innerHTML = (activeSnapshot.locations || []).map(loc => `
    <div class="mini-card">
      <h4>${loc.name} (${loc.location_id})</h4>
      <p><strong>Architecture:</strong> ${loc.architecture}</p>
      <p><strong>Lighting/Time:</strong> ${loc.time_of_day} — ${loc.lighting}</p>
      <p><strong>Palette:</strong> ${loc.color_palette}</p>
    </div>`).join("");

  // Generation Queue & Clips
  $("budget-line").textContent = `Credits Spent: ${s.credits_spent} / Budget: ${s.credit_budget} | Model: ${s.flow_model}`;
  const gens = activeSnapshot.generations || [];
  $("gen-table-wrap").innerHTML = `<table><thead><tr><th>Type</th><th>Shot/Asset</th><th>Status</th><th>Attempts</th><th>Output</th></tr></thead><tbody>
    ${gens.map(g => `<tr><td>${g.job_type}</td><td>${g.shot_id}</td><td>${g.status}</td><td>${g.attempt}/${g.max_attempts}</td><td>${g.output_path ? g.output_path.split("\\").pop() : (g.error_message || "-")}</td></tr>`).join("")}
  </tbody></table>`;

  const vAssets = activeSnapshot.video_assets || {};
  $("clips-review-grid").innerHTML = (activeSnapshot.shots || []).map(sh => {
    const asset = vAssets[sh.shot_id];
    const rel = asset ? `07_GENERATED_CLIPS/${asset.file_path.split("\\").pop().split("/").pop()}` : null;
    return `
      <div class="mini-card">
        <h4>${sh.shot_id} (${sh.estimated_duration}s)</h4>
        ${rel ? `<video src="/api/stories/${s.story_id}/media/${rel}?t=${Date.now()}" controls style="width:100%;max-height:180px;border-radius:6px;"></video>` : '<p class="muted">Clip not generated yet</p>'}
        <div style="margin-top:8px;">
          <input type="file" accept="video/mp4,video/*" onchange="uploadShotClip('${sh.shot_id}', this)" />
        </div>
      </div>`;
  }).join("");

  // Audio
  const ap = activeSnapshot.audio_plan;
  $("audio-warnings").innerHTML = (ap?.warnings || []).map(w => `<div class="toast">${w}</div>`).join("");
  $("audio-list").innerHTML = (activeSnapshot.audio_assets || []).map(a => {
    const fname = a.file_path ? a.file_path.replace(/\\/g, "/").split("/08_AUDIO/")[1] : null;
    return `<div class="mini-card" style="margin-bottom:8px;">
      <strong>[${a.track.toUpperCase()}]</strong> ${a.start_time}s - ${a.end_time}s (${a.voice_id || "fx"})
      ${fname ? `<audio controls src="/api/stories/${s.story_id}/media/08_AUDIO/${fname}?t=${Date.now()}" style="width:100%;margin-top:6px;"></audio>` : ""}
    </div>`;
  }).join("");

  // Timeline
  const tl = activeSnapshot.timeline;
  if (tl) {
    $("timeline-json").value = JSON.stringify(tl, null, 2);
    const tracks = ["video", "narration", "dialogue", "music", "sfx"];
    const dur = Math.max(1, tl.total_duration);
    $("timeline-visual").innerHTML = tracks.map(tr => {
      const els = tl.elements.filter(e => e.track === tr);
      return `<div class="track-row"><div class="track-name">${tr}</div><div class="track-lane">
        ${els.map(e => {
          const left = (e.start_time / dur) * 100;
          const width = Math.max(2, (e.duration / dur) * 100);
          return `<div class="track-block ${tr}" style="left:${left}%;width:${width}%;" title="${e.element_id} (${e.start_time}-${e.end_time}s)">${e.shot_id || e.element_id}</div>`;
        }).join("")}
      </div></div>`;
    }).join("");
  } else {
    $("timeline-visual").innerHTML = '<div class="muted">Build timeline after generating clips and audio.</div>';
    $("timeline-json").value = "";
  }

  // Render & QC
  const latestRender = (activeSnapshot.render_jobs || []).find(r => r.status === "completed");
  if (latestRender && latestRender.output_path) {
    const mp4Name = latestRender.output_path.replace(/\\/g, "/").split("/12_FINAL_EXPORT/")[1];
    $("final-video-player").src = `/api/stories/${s.story_id}/media/12_FINAL_EXPORT/${mp4Name}?t=${Date.now()}`;
    $("final-video-player").classList.remove("hidden");
    $("final-thumb-img").src = `/api/stories/${s.story_id}/media/12_FINAL_EXPORT/thumbnail.jpg?t=${Date.now()}`;
    $("final-thumb-img").classList.remove("hidden");
    $("render-summary").textContent = `Exported: ${latestRender.output_path}`;
  } else {
    $("final-video-player").classList.add("hidden");
    $("final-thumb-img").classList.add("hidden");
  }

  const qc = activeSnapshot.latest_qc?.report;
  if (qc) {
    $("qc-results").innerHTML = (qc.checks || []).map(ch => `
      <div class="qc-item ${ch.passed ? "qc-pass" : "qc-fail"}">
        <strong>${ch.passed ? "PASS" : "FAIL"} — ${ch.name}</strong><br/>${ch.details}
      </div>`).join("");
  }

  renderDistributionTab();
  renderVoiceStudioTab();
}

// ─── DISTRIBUTION TAB ────────────────────────────────────────────────────────
function renderDistributionTab() {
  if (!activeSnapshot) return;
  const ds = activeSnapshot.distribution_summary || {};
  const eps = activeSnapshot.episodes || [];
  const exportsList = activeSnapshot.platform_exports || [];
  const s = activeSnapshot.story;

  $("dist-stats").innerHTML = `
    <div class="stat-box"><div class="stat-val">${ds.total_episodes ?? 0}</div><div class="stat-lbl">Total Episodes</div></div>
    <div class="stat-box"><div class="stat-val">${ds.completed_episodes_reels ?? 0}/${ds.total_episodes ?? 0}</div><div class="stat-lbl">Reels Completed</div></div>
    <div class="stat-box"><div class="stat-val">${ds.completed_episodes_shorts ?? 0}/${ds.total_episodes ?? 0}</div><div class="stat-lbl">Shorts Completed</div></div>
    <div class="stat-box"><div class="stat-val">${ds.pending_renders ?? 0}</div><div class="stat-lbl">Pending / Stale Renders</div></div>
    <div class="stat-box"><div class="stat-val">${(ds.full_film_status || "not_planned").toUpperCase()}</div><div class="stat-lbl">Full Film Status</div></div>
    <div class="stat-box"><div class="stat-val">${ds.shared_assets ?? 0}</div><div class="stat-lbl">Shared Master Clips</div></div>
    <div class="stat-box"><div class="stat-val">${ds.export_progress_percent ?? 0}%</div><div class="stat-lbl">Export Progress</div></div>
  `;

  if (eps.length) {
    const totalEpDur = Math.max(1, eps.reduce((acc, e) => acc + Number(e.estimated_duration || 0), 0));
    let cur = 0;
    $("ep-timeline-visual").innerHTML = `<div class="track-row"><div class="track-name">Master Arc</div><div class="track-lane">
      ${eps.map((ep, i) => {
        const left = (cur / totalEpDur) * 100;
        const w = (Number(ep.estimated_duration || 1) / totalEpDur) * 100;
        cur += Number(ep.estimated_duration || 0);
        const cls = i % 2 === 0 ? "narration" : "dialogue";
        return `<div class="track-block ${cls}" style="left:${left}%;width:${w}%;" title="${ep.episode_title} (${ep.estimated_duration}s)">EP ${ep.episode_number}: Scenes ${ep.start_scene}-${ep.end_scene} (${ep.estimated_duration}s)</div>`;
      }).join("")}
    </div></div>`;

    $("ep-cards-grid").innerHTML = eps.map(ep => `
      <div class="mini-card">
        <h4>EP ${ep.episode_number}: ${ep.episode_title}</h4>
        <p><strong>Scenes:</strong> ${ep.start_scene}..${ep.end_scene} | <strong>Est:</strong> ${ep.estimated_duration}s</p>
        <p><strong>Hook:</strong> ${ep.opening_hook}</p>
        <p><strong>Payoff:</strong> ${ep.emotional_payoff}</p>
        <p><strong>Cliffhanger:</strong> ${ep.cliffhanger || "Final Resolution"}</p>
        <p><strong>Shared Shots:</strong> ${(ep.required_shots || []).join(", ")}</p>
      </div>`).join("");
  } else {
    $("ep-timeline-visual").innerHTML = '<div class="muted">Click "Plan / Refresh Episodes &amp; Continuity" to divide Master Story into episodes.</div>';
    $("ep-cards-grid").innerHTML = "";
  }

  const cont = activeSnapshot.latest_continuity?.report;
  if (cont) {
    $("continuity-results").innerHTML = (cont.checks || []).map(ch => `
      <div class="qc-item ${ch.passed ? "qc-pass" : "qc-fail"}">
        <strong>${ch.passed ? "PASS" : "FAIL"} — ${ch.dimension}</strong><br/>${ch.details}
      </div>`).join("");
  }

  ["instagram_reels", "youtube_shorts", "youtube_full_film"].forEach((plat) => {
    const rows = exportsList.filter(e => e.platform === plat);
    const wrap = $(`table-${plat}`);
    if (!rows.length) {
      wrap.innerHTML = '<div class="muted">No export slots planned yet.</div>';
      return;
    }
    wrap.innerHTML = `<table><thead><tr>
      <th>Episode</th><th>Status</th><th>Runtime</th><th>Aspect / Res</th><th>File &amp; Assets</th><th>Publishing Metadata</th><th>Action</th>
    </tr></thead><tbody>
      ${rows.map(r => {
        const epLbl = r.episode_number ? `EP ${r.episode_number}` : "Full Film";
        const staleBadge = r.needs_rebuild ? ' <span class="badge">STALE</span>' : "";
        const relMp4 = r.file_path ? r.file_path.replace(/\\/g, "/").split("/12_FINAL_EXPORT/")[1] : null;
        const relThumb = r.thumbnail_path ? r.thumbnail_path.replace(/\\/g, "/").split("/12_FINAL_EXPORT/")[1] : null;
        const pub = r.publishing_metadata;
        const errTxt = (r.errors && r.errors.length) ? `<div style="color:#ef4444;">${r.errors.join("; ")}</div>` : "";
        const btn = plat === "youtube_full_film"
          ? `<button class="btn" onclick="exportFullFilm()">Render</button>`
          : `<button class="btn" onclick="exportSingleEpisode('${plat}', '${r.episode_id}')">Export</button>`;
        return `<tr>
          <td>${epLbl}</td>
          <td>${r.status.toUpperCase()}${staleBadge}${errTxt}</td>
          <td>${Number(r.runtime || 0).toFixed(1)}s</td>
          <td>${r.aspect_ratio} • ${r.resolution} (${r.fps}fps)</td>
          <td>
            ${relMp4 ? `<a href="/api/stories/${s.story_id}/media/12_FINAL_EXPORT/${relMp4}" target="_blank">MP4</a>` : "-"}
            ${r.subtitle_path ? ` | <span>SRT Ready</span>` : ""}
            ${relThumb ? `<br/><img src="/api/stories/${s.story_id}/media/12_FINAL_EXPORT/${relThumb}" style="width:72px;border-radius:4px;margin-top:4px;" />` : ""}
          </td>
          <td>${pub ? `<strong>${pub.title}</strong><br/><span class="muted">${(pub.hashtags || []).join(" ")}</span>` : "-"}</td>
          <td>${btn}</td>
        </tr>`;
      }).join("")}
    </tbody></table>`;
  });
}

window.exportSingleEpisode = async (platform, episodeId) => {
  if (!activeStoryId) return;
  const endpoint = platform === "instagram_reels" ? "reels" : "shorts";
  try {
    showToast(`Exporting ${episodeId} for ${platform}...`);
    await api(`/api/stories/${activeStoryId}/distribution/export/${endpoint}/${episodeId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ use_whisper: true }),
    });
    showToast(`Exported ${episodeId} (${platform})!`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

window.exportFullFilm = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Rendering complete 16:9 YouTube Full-Length Film...");
    await api(`/api/stories/${activeStoryId}/distribution/export/full-film`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_film_fps: Number($("full-film-fps").value || 24), use_whisper: true }),
    });
    showToast("YouTube Full Film export complete!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

window.uploadShotClip = async (shotId, input) => {
  if (!activeStoryId || !input.files.length) return;
  const fd = new FormData();
  fd.append("file", input.files[0]);
  try {
    const res = await api(`/api/stories/${activeStoryId}/shots/${shotId}/upload`, { method: "POST", body: fd });
    showToast(res.valid ? `Replaced ${shotId} (${res.duration}s)` : `Invalid clip: ${res.errors.join(", ")}`, !res.valid);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

// ─── TAB & BUTTON WIRING ─────────────────────────────────────────────────────
document.querySelectorAll(".tab").forEach((b) => b.onclick = () => switchTab(b.dataset.tab));
$("btn-new-story").onclick = () => switchTab("create");

// Audio/Voice merged sub-tabs
document.querySelectorAll("[data-audiotab]").forEach(btn => {
  btn.onclick = () => {
    const target = btn.dataset.audiotab;
    document.querySelectorAll("[data-audiotab]").forEach(b => b.classList.toggle("active", b.dataset.audiotab === target));
    document.querySelectorAll(".audiotab-panel").forEach(p => {
      const id = p.id.replace("audiotab-", "");
      p.classList.toggle("hidden", id !== target);
    });
  };
});

$("create-story-form").onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const payload = Object.fromEntries(fd.entries());
  payload.duration_seconds = Number(payload.duration_seconds);
  payload.credit_budget = Number(payload.credit_budget);
  payload.multi_platform = $("chk-multi-platform").checked;
  payload.requested_episodes = payload.requested_episodes ? Number(payload.requested_episodes) : null;
  try {
    showToast("Developing story, screenplay, bibles, and storyboard...");
    const snap = await api("/api/stories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    await selectStory(snap.story.story_id);
    switchTab("storyboard");
    showToast("Story project created and queued for Google Flow!");
  } catch (err) { showToast(err.message, true); }
};

$("btn-recover").onclick = async () => {
  if (!activeStoryId) return;
  const r = await api(`/api/stories/${activeStoryId}/recover`, { method: "POST" });
  showToast(`Recovered ${r.recovered} job(s); preserved ${r.completed_preserved} completed.`);
  await selectStory(activeStoryId);
};

$("btn-mock-gen").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Generating local mock clips & references (0 Flow credits)...");
    const r = await api(`/api/stories/${activeStoryId}/mock-generate`, { method: "POST" });
    showToast(`Mock generation done: ${r.completed} completed, ${r.skipped_existing} skipped.`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-gen-audio").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Synthesizing narration, dialogues, music, and SFX...");
    await api(`/api/stories/${activeStoryId}/audio`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        narration_voice: $("audio-voice-override").value || null,
        speed: Number($("audio-speed").value || 1.0),
      }),
    });
    showToast("Audio production complete!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-build-timeline").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Building automated timeline and Whisper-aligned captions...");
    await api(`/api/stories/${activeStoryId}/timeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ caption_style: $("timeline-caption-style").value, use_whisper: true }),
    });
    showToast("Timeline & subtitles built!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-save-timeline").onclick = async () => {
  if (!activeStoryId) return;
  try {
    const tl = JSON.parse($("timeline-json").value);
    await api(`/api/stories/${activeStoryId}/timeline`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ timeline: tl }),
    });
    showToast("Edited timeline JSON saved!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-render").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Rendering final MP4 with FFmpeg (color grade + ducked mix + captions)...");
    const report = await api(`/api/stories/${activeStoryId}/render`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        preset_id: $("export-preset").value,
        caption_style: $("render-caption-style").value,
        burn_captions: $("chk-burn-subs").checked,
        apply_color_grade: $("chk-grade").checked,
        include_titles: $("chk-titles").checked,
      }),
    });
    showToast(`Render complete (${report.duration_seconds}s) — QC ${report.qc_report?.passed ? "PASSED" : "WARNINGS"}`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-open-export").onclick = async () => {
  if (!activeStoryId) return;
  const r = await api(`/api/stories/${activeStoryId}/open-export`, { method: "POST" });
  showToast(`Opened ${r.export_folder}`);
};

document.querySelectorAll(".subtab").forEach((b) => {
  b.onclick = () => {
    const plat = b.dataset.platform;
    if (!plat) return;
    document.querySelectorAll("#export-platform-tabs .subtab").forEach(x => x.classList.toggle("active", x.dataset.platform === plat));
    document.querySelectorAll(".platform-panel").forEach(p => p.classList.toggle("active", p.id === `platform-panel-${plat}`));
  };
});

// Analytics platform sub-tabs
document.querySelectorAll("[data-anplatform]").forEach(btn => {
  btn.onclick = () => {
    const target = btn.dataset.anplatform;
    document.querySelectorAll("[data-anplatform]").forEach(b => b.classList.toggle("active", b.dataset.anplatform === target));
    document.querySelectorAll(".an-panel").forEach(p => p.classList.toggle("hidden", p.id !== `an-panel-${target}`));
  };
});

$("btn-plan-dist").onclick = async () => {
  if (!activeStoryId) return;
  try {
    const reqEps = $("dist-ep-count").value ? Number($("dist-ep-count").value) : null;
    showToast("Planning episodes and running 10-point Continuity Manager...");
    await api(`/api/stories/${activeStoryId}/distribution/plan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ requested_episodes: reqEps }),
    });
    showToast("Episodes planned & continuity verified!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-batch-reels").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Batch exporting all Instagram Reels episodes...");
    await api(`/api/stories/${activeStoryId}/distribution/export/reels`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ use_whisper: true }),
    });
    showToast("Instagram Reels batch export complete!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-batch-shorts").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Batch exporting all YouTube Shorts adaptations...");
    await api(`/api/stories/${activeStoryId}/distribution/export/shorts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ use_whisper: true }),
    });
    showToast("YouTube Shorts batch export complete!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-export-full-film").onclick = () => window.exportFullFilm();

$("btn-export-all-platforms").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Exporting Instagram Reels, YouTube Shorts, and YouTube Full Film...");
    await api(`/api/stories/${activeStoryId}/distribution/export/all`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ full_film_fps: Number($("full-film-fps").value || 24), use_whisper: true }),
    });
    showToast("All multi-platform exports complete!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-rebuild-stale").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Rebuilding only exports affected by updated source shots...");
    const r = await api(`/api/stories/${activeStoryId}/distribution/rebuild-stale`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ use_whisper: true }),
    });
    showToast(`Rebuilt ${r.rebuilt_count} affected export(s).`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

// ─── VOICE STUDIO ────────────────────────────────────────────────────────────
let cachedCartesiaVoices = [];

function renderVoiceStudioTab() {
  if (!activeSnapshot) return;
  const s = activeSnapshot.story;
  const vb = activeSnapshot.voice_bible || [];
  const auds = activeSnapshot.voice_auditions || [];
  const pdict = activeSnapshot.pronunciation_dictionary || [];
  const lines = activeSnapshot.speech_lines || [];
  const usage = activeSnapshot.tts_usage || {};

  $("voice-cost-stats").innerHTML = `
    <div class="stat-box"><div class="stat-val">${usage.total_chars ?? 0}</div><div class="stat-lbl">Chars Synthesized</div></div>
    <div class="stat-box"><div class="stat-val">${usage.total_estimated_credits ?? 0}</div><div class="stat-lbl">Est. Cartesia Credits</div></div>
    <div class="stat-box"><div class="stat-val">${usage.credit_limit ?? 25000}</div><div class="stat-lbl">Project Limit</div></div>
    <div class="stat-box"><div class="stat-val">${usage.remaining_project_budget ?? 25000}</div><div class="stat-lbl">Remaining Budget</div></div>
    <div class="stat-box"><div class="stat-val">${vb.filter(v => v.approved).length}/${vb.length}</div><div class="stat-lbl">Approved Voices</div></div>
    <div class="stat-box"><div class="stat-val">${lines.filter(l => l.status === "approved").length}/${lines.length}</div><div class="stat-lbl">Approved Lines</div></div>
  `;
  if (usage.credit_limit) $("voice-credit-limit-input").value = usage.credit_limit;

  $("aud-char-select").innerHTML = vb.map(v => `<option value="${v.character_id}" data-role="${v.role_type}">${v.character_name} (${v.role_type})</option>`).join("");

  $("voice-bible-wrap").innerHTML = vb.length ? `<table><thead><tr><th>Character</th><th>Role</th><th>Voice / Model</th><th>Style</th><th>Status</th></tr></thead><tbody>
    ${vb.map(v => `<tr>
      <td>${v.character_name}</td>
      <td>${v.role_type}</td>
      <td><strong>${v.voice_name || "-"}</strong><br/><span class="muted">${v.model_id} (${v.language})</span></td>
      <td>${v.default_emotion} • ${v.default_speed}x</td>
      <td>${v.approved ? '<span class="badge">APPROVED</span>' : 'PENDING'}</td>
    </tr>`).join("")}
  </tbody></table>` : '<div class="muted">Click "Init / Sync Voice Bible &amp; Lines" to begin.</div>';

  $("auditions-list").innerHTML = auds.map(a => {
    const rel = a.audio_path ? a.audio_path.replace(/\\/g, "/").split("/08_AUDIO/")[1] : null;
    return `<div class="mini-card" style="margin-bottom:8px;">
      <strong>${a.character_id} → ${a.voice_name}</strong> (${a.model_id}, ${a.emotion}, ${a.char_count} chars)
      ${rel ? `<audio controls src="/api/stories/${s.story_id}/media/08_AUDIO/${rel}?t=${Date.now()}" style="width:100%;margin:6px 0;"></audio>` : ""}
      <button class="btn ${a.approved ? "btn-accent" : ""}" onclick="approveAudition('${a.audition_id}')">${a.approved ? "Approved ✓" : "Approve Voice"}</button>
    </div>`;
  }).join("");

  $("pdict-list").innerHTML = pdict.length ? `<table><thead><tr><th>Original</th><th>Spoken / IPA</th><th>Scope</th><th>Cartesia Sync</th></tr></thead><tbody>
    ${pdict.map(d => `<tr><td>${d.original_word}</td><td>${d.spoken_pronunciation}</td><td>${d.scope}</td><td>${d.cartesia_dict_id ? "Synced" : "Local"}</td></tr>`).join("")}
  </tbody></table>` : '<div class="muted">No pronunciation dictionary entries yet.</div>';

  $("speech-lines-list").innerHTML = lines.map(l => {
    const rel = l.audio_path ? l.audio_path.replace(/\\/g, "/").split("/08_AUDIO/")[1] : null;
    const prevRel = l.prev_audio_path ? l.prev_audio_path.replace(/\\/g, "/").split("/08_AUDIO/")[1] : null;
    const emotions = ["Neutral", "Conversational", "Suspense", "Fear", "Shock", "Anger", "Sadness", "Whispering", "Urgency", "Emotional pause"];
    return `<div class="mini-card" style="margin-bottom:10px;">
      <div class="row-actions">
        <strong>${l.line_id} (Scene ${l.scene_number} • ${l.character_id} • ${l.status.toUpperCase()})</strong>
        <span class="muted">${l.char_count} chars • ${l.duration || 0}s ${l.asr_flagged ? "• ⚠️ ASR MISMATCH" : ""}</span>
      </div>
      <p class="muted" style="margin:4px 0;"><strong>Original Screenplay:</strong> ${l.original_text}</p>
      <div class="field"><label>Spoken Text (Devanagari Hindi + English)</label>
        <textarea id="spoken-${l.line_id}" rows="2">${l.spoken_text}</textarea>
      </div>
      <div class="btn-group" style="margin-top:8px;">
        <select id="em-${l.line_id}" class="compact-input">${emotions.map(em => `<option ${em === l.emotion_direction ? "selected" : ""}>${em}</option>`).join("")}</select>
        <input type="number" id="spd-${l.line_id}" value="${l.speed}" step="0.05" min="0.6" max="1.5" class="compact-input small" />
        <button class="btn" onclick="saveLineEdits('${l.line_id}')">Save Text</button>
        <button class="btn btn-primary" onclick="generateLineAudio('${l.line_id}', ${l.status === "approved"})">Generate Line</button>
        <button class="btn btn-accent" onclick="setLineStatus('${l.line_id}', 'approved')">Approve ✓</button>
        <button class="btn" onclick="setLineStatus('${l.line_id}', 'rejected')">Reject ✕</button>
      </div>
      ${rel ? `<div style="margin-top:6px;"><span class="muted">Current:</span><audio controls src="/api/stories/${s.story_id}/media/08_AUDIO/${rel}?t=${Date.now()}" style="width:100%;"></audio></div>` : ""}
      ${prevRel ? `<div><span class="muted">Previous (Compare):</span><audio controls src="/api/stories/${s.story_id}/media/08_AUDIO/${prevRel}?t=${Date.now()}" style="width:100%;"></audio></div>` : ""}
      ${l.whisper_transcript ? `<div class="muted">Whisper Heard (${l.asr_similarity ?? "-"}): ${l.whisper_transcript}</div>` : ""}
    </div>`;
  }).join("");
}

window.approveAudition = async (audId) => {
  if (!activeStoryId) return;
  try {
    await api(`/api/stories/${activeStoryId}/voice-auditions/${audId}/approve`, { method: "POST" });
    showToast("Voice approved and saved to permanent Voice Bible!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

window.saveLineEdits = async (lineId) => {
  if (!activeStoryId) return;
  try {
    await api(`/api/stories/${activeStoryId}/speech-lines/${lineId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        spoken_text: $(`spoken-${lineId}`).value,
        emotion_direction: $(`em-${lineId}`).value,
        speed: Number($(`spd-${lineId}`).value || 1.0),
      }),
    });
    showToast(`Saved spoken text for ${lineId}.`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

window.generateLineAudio = async (lineId, wasApproved) => {
  if (!activeStoryId) return;
  if (wasApproved && !confirm(`Line ${lineId} is already approved. Overwrite approved audio?`)) return;
  try {
    await window.saveLineEdits(lineId);
    showToast(`Generating Cartesia audio for ${lineId}...`);
    await api(`/api/stories/${activeStoryId}/speech-lines/${lineId}/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ force_overwrite_approved: wasApproved, run_asr_check: true }),
    });
    showToast(`Generated ${lineId} — ready for review.`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

window.setLineStatus = async (lineId, status) => {
  if (!activeStoryId) return;
  try {
    await api(`/api/stories/${activeStoryId}/speech-lines/${lineId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    showToast(`${lineId} marked ${status.toUpperCase()}.`);
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-init-vb").onclick = async () => {
  if (!activeStoryId) return;
  await api(`/api/stories/${activeStoryId}/voice-bible/init`, { method: "POST" });
  showToast("Initialized Voice Bible & synced screenplay lines.");
  await selectStory(activeStoryId);
};

$("btn-load-cartesia-voices").onclick = async () => {
  try {
    const st = await api("/api/voice/cartesia/status");
    const vres = await api("/api/voice/cartesia/voices?language=hi");
    cachedCartesiaVoices = vres.voices || [];
    $("aud-voice-select").innerHTML = cachedCartesiaVoices.map(v => `<option value="${v.voice_id}" data-name="${v.name}">${v.name} (${v.language}, ${v.gender || "?"}) — ${v.voice_id.slice(0, 8)}</option>`).join("");
    $("cartesia-status-line").textContent = st.configured
      ? `Cartesia Connected (API ${st.status.api_version}) • Models: ${st.models.join(", ")} • Hindi/Indian Voices: ${cachedCartesiaVoices.length}`
      : "Cartesia API key not configured.";
    showToast(`Loaded ${cachedCartesiaVoices.length} Cartesia Hindi/Indian voices.`);
  } catch (err) { showToast(err.message, true); }
};

$("btn-gen-audition").onclick = async () => {
  if (!activeStoryId) return;
  const charSel = $("aud-char-select");
  const voiceSel = $("aud-voice-select");
  if (!voiceSel.value) return showToast("Fetch Cartesia Voices first.", true);
  try {
    showToast("Generating Cartesia audition sample...");
    await api(`/api/stories/${activeStoryId}/voice-auditions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        character_id: charSel.value,
        role_type: charSel.selectedOptions[0]?.dataset.role || "supporting",
        voice_id: voiceSel.value,
        voice_name: voiceSel.selectedOptions[0]?.dataset.name || voiceSel.value,
        model_id: $("aud-model-select").value,
        language: "hi",
        speed: Number($("aud-speed").value || 1.0),
        emotion: $("aud-emotion-select").value,
        test_script: $("aud-test-script").value,
      }),
    });
    showToast("Audition sample generated!");
    await selectStory(activeStoryId);
  } catch (err) { showToast(err.message, true); }
};

$("btn-run-script-qa").onclick = async () => {
  if (!activeStoryId) return;
  const qa = await api(`/api/stories/${activeStoryId}/script-qa`);
  $("script-qa-results").innerHTML = `<p><strong>Lines Checked:</strong> ${qa.total_lines} | <strong>Flagged Lines:</strong> ${qa.flagged_line_count} | <strong>Total Flags:</strong> ${qa.total_flags}</p>` +
    (qa.flagged_lines || []).map(fl => `<div class="mini-card" style="margin-bottom:6px;">
      <strong>${fl.line_id}:</strong> ${fl.current_spoken_text}<br/>
      <span class="muted">Suggested Devanagari+English:</span> ${fl.suggested_spoken_text}<br/>
      <span class="muted">Flags:</span> ${fl.flags.map(x => `${x.token} (${x.category} → ${x.suggestion})`).join(", ")}
    </div>`).join("");
};

$("btn-add-pdict").onclick = async () => {
  if (!activeStoryId) return;
  await api(`/api/stories/${activeStoryId}/pronunciation-dictionary`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      original_word: $("pdict-orig").value,
      spoken_pronunciation: $("pdict-spoken").value,
      scope: $("pdict-scope").value || "global",
      pronunciation_notes: $("pdict-notes").value,
    }),
  });
  showToast("Pronunciation entry saved!");
  await selectStory(activeStoryId);
};

$("btn-sync-pdict").onclick = async () => {
  if (!activeStoryId) return;
  const r = await api(`/api/stories/${activeStoryId}/pronunciation-dictionary/sync`, { method: "POST" });
  showToast(r.synced ? `Synced ${r.item_count} entries to Cartesia Dict ${r.cartesia_dict_id}` : r.reason, !r.synced);
  await selectStory(activeStoryId);
};

$("btn-apply-approved-audio").onclick = async () => {
  if (!activeStoryId) return;
  const r = await api(`/api/stories/${activeStoryId}/speech-lines/apply-approved`, { method: "POST" });
  showToast(`Applied ${r.count} approved voice segment(s) to audio_plan.json.`);
  await selectStory(activeStoryId);
};

$("btn-save-credit-limit").onclick = async () => {
  if (!activeStoryId) return;
  await api(`/api/stories/${activeStoryId}/voice-credit-limit`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ credit_limit: Number($("voice-credit-limit-input").value || 25000) }),
  });
  showToast("Updated voice credit limit.");
  await selectStory(activeStoryId);
};

// ─── AUTO-POST TAB ───────────────────────────────────────────────────────────
async function loadAutoPostConfig() {
  try {
    const cfg = await api("/api/autopost/config");
    if (cfg.insta_handle && $("ap-insta-handle")) $("ap-insta-handle").value = cfg.insta_handle;
    if (cfg.yt_handle && $("ap-yt-handle")) $("ap-yt-handle").value = cfg.yt_handle;
    if (cfg.yt_token && $("ap-yt-token")) $("ap-yt-token").value = cfg.yt_token;
    if (cfg.insta_token && $("ap-insta-token")) $("ap-insta-token").value = cfg.insta_token;
    if (cfg.google_client_id && $("ap-google-client-id")) $("ap-google-client-id").value = cfg.google_client_id;
    if (cfg.instagram_app_id && $("ap-ig-app-id")) $("ap-ig-app-id").value = cfg.instagram_app_id;
    if (cfg.part_delay_hours && $("ap-part-delay-hrs")) $("ap-part-delay-hrs").value = cfg.part_delay_hours;
    if (cfg.caption_tone && $("ap-caption-tone")) $("ap-caption-tone").value = cfg.caption_tone;
    if (cfg.auto_schedule !== undefined && $("ap-auto-schedule")) $("ap-auto-schedule").checked = cfg.auto_schedule;
    if (cfg.pin_comment !== undefined && $("ap-pin-comment")) $("ap-pin-comment").checked = cfg.pin_comment;
  } catch (_) {}
}

const btnImportPk = $("btn-import-peakcut");
if (btnImportPk) {
  btnImportPk.onclick = async () => {
    try {
      showToast("Importing credentials from PeakCut project...");
      const res = await api("/api/autopost/import-peakcut", { method: "POST" });
      await loadAutoPostConfig();
      showToast(`✅ ${res.message}`);
    } catch (err) {
      showToast(`Import failed: ${err.message}`, true);
    }
  };
}

$("btn-save-ap-config").onclick = async () => {
  const cfg = {
    insta_handle: $("ap-insta-handle").value,
    yt_handle: $("ap-yt-handle").value,
    yt_token: $("ap-yt-token").value,
    insta_token: $("ap-insta-token").value,
    google_client_id: $("ap-google-client-id") ? $("ap-google-client-id").value : "",
    instagram_app_id: $("ap-ig-app-id") ? $("ap-ig-app-id").value : "",
    part_delay_hours: Number($("ap-part-delay-hrs").value || 24),
    caption_tone: $("ap-caption-tone").value,
    auto_schedule: $("ap-auto-schedule").checked,
    pin_comment: $("ap-pin-comment").checked,
  };
  try {
    await api("/api/autopost/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    showToast("Publishing config saved!");
  } catch (err) { showToast(err.message, true); }
};

$("btn-build-post-queue").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Building post schedule queue...");
    const r = await api(`/api/autopost/queue/${activeStoryId}`, { method: "POST" });
    renderPostQueue(r);
    showToast(`Queue built: ${r.total} items scheduled.`);
  } catch (err) { showToast(err.message, true); }
};

$("btn-post-next").onclick = async () => {
  if (!activeStoryId) return;
  try {
    showToast("Posting next due item...");
    const r = await api(`/api/autopost/post-next/${activeStoryId}`, { method: "POST" });
    showToast(r.posted ? `✅ Posted: ${r.title}` : `Nothing due yet. Next at: ${r.next_scheduled_at || "N/A"}`, !r.posted);
    await refreshAutoPostOnOpen();
  } catch (err) { showToast(err.message, true); }
};

$("btn-regen-caption").onclick = async () => {
  const epId = $("ap-caption-episode-select").value;
  if (!epId || !activeStoryId) return showToast("Select an episode first.", true);
  try {
    const r = await api(`/api/autopost/caption/${activeStoryId}/${epId}?tone=${$("ap-caption-tone").value}`);
    $("ap-caption-preview").value = r.caption;
    $("ap-pinned-comment-preview").textContent = r.pinned_comment || "🎬 Full story on YouTube → (link after upload)";
  } catch (err) { showToast(err.message, true); }
};

function renderPostQueue(data) {
  const items = data.items || [];
  $("ap-stats").innerHTML = `
    <div class="stat-box"><div class="stat-val">${data.total ?? 0}</div><div class="stat-lbl">Total Scheduled</div></div>
    <div class="stat-box"><div class="stat-val green">${data.posted ?? 0}</div><div class="stat-lbl">Posted</div></div>
    <div class="stat-box"><div class="stat-val yellow">${data.pending ?? 0}</div><div class="stat-lbl">Pending</div></div>
    <div class="stat-box"><div class="stat-val red">${data.failed ?? 0}</div><div class="stat-lbl">Failed</div></div>
  `;
  // Populate episode select for caption preview
  const sel = $("ap-caption-episode-select");
  sel.innerHTML = items.map(it => `<option value="${it.episode_id}">${it.order_label} — ${it.platform} (${it.scheduled_at || "ASAP"})</option>`).join("");

  if (!items.length) {
    $("post-queue-wrap").innerHTML = '<div class="muted">No items in queue. Click "Build / Refresh Queue" after exporting episodes.</div>';
    return;
  }
  $("post-queue-wrap").innerHTML = `<table><thead><tr>
    <th>#</th><th>Content</th><th>Platform</th><th>Scheduled</th><th>Status</th><th>Action</th>
  </tr></thead><tbody>
    ${items.map(it => `<tr>
      <td>${it.order_label}</td>
      <td><strong>${it.title}</strong><br/><span class="muted">${it.episode_id}</span></td>
      <td>${it.platform}</td>
      <td>${it.scheduled_at || "ASAP"}</td>
      <td class="post-status-${it.status}">${it.status.toUpperCase()}${it.error ? `<br/><span style="color:#ef4444;font-size:11px;">${it.error}</span>` : ""}</td>
      <td>
        <button class="btn" onclick="postQueueItem('${it.item_id}')">Post Now</button>
      </td>
    </tr>`).join("")}
  </tbody></table>`;
}

window.postQueueItem = async (itemId) => {
  try {
    showToast(`Posting item ${itemId}...`);
    const r = await api(`/api/autopost/post-item/${itemId}`, { method: "POST" });
    showToast(r.success ? `✅ ${r.message}` : `❌ ${r.message}`, !r.success);
    await refreshAutoPostOnOpen();
  } catch (err) { showToast(err.message, true); }
};

async function refreshAutoPostOnOpen() {
  await loadAutoPostConfig();
  if (!activeStoryId) return;
  try {
    const r = await api(`/api/autopost/queue/${activeStoryId}`);
    renderPostQueue(r);
  } catch (_) {}
}

// ─── ANALYTICS TAB ───────────────────────────────────────────────────────────
$("btn-refresh-yt-analytics").onclick = async () => {
  try {
    showToast("Fetching YouTube analytics...");
    const days = Number($("an-yt-range").value || 28);
    const r = await api(`/api/analytics/youtube?days=${days}&story_id=${activeStoryId || ""}`);
    renderYTAnalytics(r);
  } catch (err) { showToast(err.message, true); }
};

$("btn-refresh-ig-analytics").onclick = async () => {
  try {
    showToast("Fetching Instagram analytics...");
    const days = Number($("an-ig-range").value || 28);
    const r = await api(`/api/analytics/instagram?days=${days}&story_id=${activeStoryId || ""}`);
    renderIGAnalytics(r);
  } catch (err) { showToast(err.message, true); }
};

$("btn-save-demand-thresholds").onclick = async () => {
  const cfg = {
    comments_threshold: Number($("demand-comments-thresh").value || 50),
    saves_threshold: Number($("demand-saves-thresh").value || 500),
    shares_threshold: Number($("demand-shares-thresh").value || 200),
    accelerated_post_hours: Number($("demand-accel-hrs").value || 6),
  };
  try {
    await api("/api/analytics/demand/thresholds", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    showToast("Demand thresholds saved!");
    await refreshDemandEngine();
  } catch (err) { showToast(err.message, true); }
};

function renderYTAnalytics(r) {
  const s = r.summary || {};
  $("yt-stats-grid").innerHTML = `
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_views)}</div><div class="stat-lbl">Total Views</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.watch_hours)}h</div><div class="stat-lbl">Watch Hours</div></div>
    <div class="stat-box"><div class="stat-val">${s.avg_ctr ?? 0}%</div><div class="stat-lbl">Avg CTR</div></div>
    <div class="stat-box"><div class="stat-val green">+${fmtNum(s.new_subscribers)}</div><div class="stat-lbl">New Subscribers</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_likes)}</div><div class="stat-lbl">Likes</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_comments)}</div><div class="stat-lbl">Comments</div></div>
  `;
  const videos = r.videos || [];
  if (!videos.length) { $("yt-video-table").innerHTML = '<div class="muted">No videos found or API not connected.</div>'; return; }
  $("yt-video-table").innerHTML = `<table><thead><tr>
    <th>Title</th><th>Views</th><th>Watch Time</th><th>Likes</th><th>CTR</th><th>Comments</th><th>Demand</th>
  </tr></thead><tbody>
    ${videos.map(v => `<tr>
      <td><a href="${v.url || "#"}" target="_blank" style="color:#93c5fd;">${v.title}</a><br/><span class="muted">${v.published_at || ""}</span></td>
      <td>${fmtNum(v.views)}</td>
      <td>${v.watch_minutes ?? 0}m</td>
      <td>${fmtNum(v.likes)}</td>
      <td>${v.ctr ?? 0}%</td>
      <td>${fmtNum(v.comments)}</td>
      <td>${demandBar(v.demand_score ?? 0)}</td>
    </tr>`).join("")}
  </tbody></table>`;
}

function renderIGAnalytics(r) {
  const s = r.summary || {};
  $("ig-stats-grid").innerHTML = `
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_reach)}</div><div class="stat-lbl">Total Reach</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_plays)}</div><div class="stat-lbl">Total Plays</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_likes)}</div><div class="stat-lbl">Likes</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_shares)}</div><div class="stat-lbl">Shares</div></div>
    <div class="stat-box"><div class="stat-val">${fmtNum(s.total_saves)}</div><div class="stat-lbl">Saves</div></div>
    <div class="stat-box"><div class="stat-val">${s.avg_engagement_rate ?? 0}%</div><div class="stat-lbl">Avg Engagement Rate</div></div>
  `;
  const reels = r.reels || [];
  if (!reels.length) { $("ig-video-table").innerHTML = '<div class="muted">No reels found or API not connected.</div>'; return; }
  $("ig-video-table").innerHTML = `<table><thead><tr>
    <th>Caption</th><th>Plays</th><th>Reach</th><th>Likes</th><th>Shares</th><th>Saves</th><th>Demand</th>
  </tr></thead><tbody>
    ${reels.map(r2 => `<tr>
      <td><span style="color:#93c5fd;">${(r2.caption || "").slice(0, 60)}…</span><br/><span class="muted">${r2.timestamp || ""}</span></td>
      <td>${fmtNum(r2.plays)}</td>
      <td>${fmtNum(r2.reach)}</td>
      <td>${fmtNum(r2.likes)}</td>
      <td>${fmtNum(r2.shares)}</td>
      <td>${fmtNum(r2.saves)}</td>
      <td>${demandBar(r2.demand_score ?? 0)}</td>
    </tr>`).join("")}
  </tbody></table>`;
}

async function refreshDemandEngine() {
  try {
    const r = await api("/api/analytics/demand");
    const stories = r.stories || [];
    $("demand-stats").innerHTML = `
      <div class="stat-box"><div class="stat-val">${stories.length}</div><div class="stat-lbl">Stories Tracked</div></div>
      <div class="stat-box"><div class="stat-val yellow">${stories.filter(s => s.demand_triggered).length}</div><div class="stat-lbl">Demand Triggered</div></div>
      <div class="stat-box"><div class="stat-val green">${r.auto_queued ?? 0}</div><div class="stat-lbl">Auto-Queued Parts</div></div>
    `;
    $("demand-stories-list").innerHTML = stories.length ? `<table><thead><tr>
      <th>Story</th><th>Platform</th><th>Demand Score</th><th>Comments</th><th>Shares</th><th>Saves</th><th>Status</th>
    </tr></thead><tbody>
      ${stories.map(s => `<tr>
        <td><strong>${s.title}</strong></td>
        <td>${s.platform}</td>
        <td>${demandBar(s.demand_score)}</td>
        <td>${fmtNum(s.comments)}</td>
        <td>${fmtNum(s.shares)}</td>
        <td>${fmtNum(s.saves)}</td>
        <td>${s.demand_triggered ? '<span style="color:#4ade80;">🔥 TRIGGERED</span>' : '<span class="muted">Monitoring</span>'}</td>
      </tr>`).join("")}
    </tbody></table>` : '<div class="muted">No stories tracked yet. Post content and refresh analytics first.</div>';

    $("demand-production-queue").innerHTML = (r.production_backlog || []).length
      ? `<table><thead><tr><th>Story</th><th>Next Part</th><th>Reason</th><th>Priority</th><th>Created At</th></tr></thead><tbody>
          ${(r.production_backlog || []).map(item => `<tr>
            <td>${item.story_title}</td>
            <td>Part ${item.next_part}</td>
            <td>${item.reason}</td>
            <td style="color:#fbbf24;">${item.priority}</td>
            <td>${item.created_at}</td>
          </tr>`).join("")}
        </tbody></table>`
      : '<div class="muted">No items in auto-production queue yet.</div>';
  } catch (_) {}
}

async function refreshAnalyticsOnOpen() {
  await refreshDemandEngine();
}

function fmtNum(n) {
  if (!n && n !== 0) return "—";
  if (n >= 1_000_000) return (n / 1_000_000).toFixed(1) + "M";
  if (n >= 1_000) return (n / 1_000).toFixed(1) + "K";
  return String(n);
}

function demandBar(score) {
  const pct = Math.min(100, Math.round(score));
  return `<div class="demand-bar-wrap"><div class="demand-bar" style="width:${pct}%;"></div></div><span class="muted" style="font-size:11px;">${pct}%</span>`;
}

(async () => {
  await loadMeta();
  await loadStories();
  await loadAutoPostConfig();
})();

(() => {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const state = { overview: null, readings: [], timer: null };
  const fmt = (value, digits) => Number(value || 0).toLocaleString(undefined, {
    minimumFractionDigits: digits || 0, maximumFractionDigits: digits || 0
  });
  const esc = (value) => String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, (c) => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  })[c]);
  function text(id, value) { const el = $(id); if (el) el.textContent = value; }
  function toast(message) {
    const el = $("#toast"); el.textContent = message; el.classList.add("visible");
    window.clearTimeout(state.timer);
    state.timer = window.setTimeout(() => el.classList.remove("visible"), 2600);
  }
  async function api(path) {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.error || "Request failed (" + response.status + ")");
    }
    return response.json();
  }
  function renderKpis(data) {
    const k = data.kpis;
    text("#kpi-facilities", fmt(k.facilities));
    text("#kpi-stacks", fmt(k.stacks));
    $("#kpi-compliance").innerHTML = k.stacks ? fmt(k.compliance_rate, 1) + "<small>%</small>" : "—<small>%</small>";
    text("#kpi-alerts", fmt(k.active_alerts));
    text("#nav-alert-count", fmt(k.active_alerts));
    text("#alert-caption", k.active_alerts ? "Threshold events detected" : "No current threshold events");
    text("#alert-total", fmt(k.active_alerts));
  }
  function renderPollutants(data) {
    const entries = [
      ["NOₓ", "nox_mg_nm3", "bar-nox"],
      ["SO₂", "so2_mg_nm3", "bar-so2"],
      ["PM2.5", "pm25_mg_nm3", "bar-pm"]
    ];
    const max = Math.max(1, ...entries.map((e) => Number(data.pollutants[e[1]] || 0)));
    $("#pollutant-list").innerHTML = entries.map((e) => {
      const value = Number(data.pollutants[e[1]] || 0);
      const width = Math.max(0, Math.min(100, Math.round(value / max * 10) * 10));
      return '<div class="pollutant-item"><div class="pollutant-head"><span>' + e[0] +
        '</span><strong>' + fmt(value, 1) + '</strong></div><div class="bar-track"><div class="bar-fill ' +
        e[2] + ' bar-width-' + width + '"></div></div></div>';
    }).join("");
  }
  function statusBadge(status) {
    const safe = ["normal", "warning", "critical"].includes(status) ? status : "normal";
    return '<span class="status-pill status-' + safe + '">' + (safe === "normal" ? "Normal" : safe) + "</span>";
  }
  function renderFacilities(data) {
    const rows = data.facilities || [];
    text("#facility-count", rows.length + " facilities");
    if (!rows.length) {
      $("#facility-rows").innerHTML = '<tr><td colspan="5" class="empty-cell">No facility records available.</td></tr>';
      return;
    }
    $("#facility-rows").innerHTML = rows.map((item) =>
      '<tr><td><span class="facility-name">' + esc(item.facility_name) + '</span><span class="facility-id">' +
      esc(item.facility_id) + '</span></td><td>' + fmt(item.stacks) + '</td><td>' + fmt(item.co2_ppm, 1) +
      ' <span class="muted-unit">ppm</span></td><td>' + fmt(item.nox_mg_nm3, 1) +
      ' <span class="muted-unit">mg</span></td><td>' + statusBadge(item.status) + "</td></tr>"
    ).join("");
  }
  function formatTime(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Unknown";
    return date.toLocaleString(undefined, {
      month:"short", day:"2-digit", hour:"2-digit", minute:"2-digit", hour12:false, timeZone:"UTC"
    }) + " UTC";
  }
  function renderAlerts(data) {
    const alerts = data.alerts || [];
    if (!alerts.length) {
      $("#alert-list").innerHTML = '<div class="empty-alert">No current threshold events.</div>';
      return;
    }
    $("#alert-list").innerHTML = alerts.slice(0, 8).map((item) => {
      const severity = item.severity === "critical" ? "critical" : "warning";
      return '<div class="alert-item"><span class="alert-rail ' + severity + '"></span><div class="alert-copy">' +
        '<div class="alert-title"><span>' + esc(item.label) + " · " + esc(item.facility_name) +
        '</span><span class="alert-severity ' + severity + '">' + severity.toUpperCase() +
        '</span></div><div class="alert-detail">' + fmt(item.value, 1) + " " + esc(item.unit) +
        " · threshold " + fmt(item.limit, 1) + '</div><div class="alert-time">' +
        esc(item.stack_id) + " / " + formatTime(item.observed_at) + "</div></div></div>";
    }).join("");
  }
  function renderRecommendations(items) {
    const list = $("#recommendation-list");
    if (!items || !items.length) {
      list.innerHTML = '<div class="empty-alert">No current threshold-driven improvement prompts.</div>';
      return;
    }
    list.innerHTML = items.map((item) =>
      '<article class="recommendation-card"><div class="recommendation-top"><span class="recommendation-mark">↗</span>' +
      '<span class="recommendation-priority ' + (item.priority === "critical" ? "critical" : "") + '">' +
      esc(item.priority) + '</span></div><h3>' + esc(item.title) + '</h3><p>' + esc(item.action) +
      '</p><div class="recommendation-meta">' + fmt(item.affected_stacks) + " affected stack" +
      (item.affected_stacks === 1 ? "" : "s") + " · " + esc(item.metric) + "</div></article>"
    ).join("");
  }
  function renderReadings(items, count) {
    state.readings = items || [];
    text("#record-count", fmt(state.readings.length) + " shown / " + fmt(count) + " total");
    if (!state.readings.length) {
      $("#reading-rows").innerHTML = '<tr><td colspan="7" class="empty-cell">No validated readings have been received.</td></tr>';
      return;
    }
    $("#reading-rows").innerHTML = state.readings.slice(0, 12).map((item) =>
      "<tr><td>" + formatTime(item.observed_at) + '</td><td><span class="facility-name">' +
      esc(item.facility_name) + '</span><span class="facility-id">' + esc(item.stack_id) +
      "</span></td><td>" + fmt(item.co2_ppm, 1) + "</td><td>" + fmt(item.nox_mg_nm3, 1) +
      "</td><td>" + fmt(item.so2_mg_nm3, 1) + "</td><td>" + fmt(item.pm25_mg_nm3, 1) +
      "</td><td>" + esc(item.source) + "</td></tr>"
    ).join("");
  }
  function drawTrend(points) {
    const canvas = $("#trend-chart");
    const context = canvas.getContext("2d");
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.max(1, window.devicePixelRatio || 1);
    const width = Math.max(280, rect.width);
    const height = Math.max(160, rect.height);
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, width, height);
    const valid = points.some((p) => p.nox_mg_nm3 !== null);
    $("#chart-empty").hidden = valid;
    if (!valid) return;
    const margin = { top:12, right:12, bottom:26, left:40 };
    const plotWidth = width - margin.left - margin.right;
    const plotHeight = height - margin.top - margin.bottom;
    const values = points.flatMap((p) => [p.nox_mg_nm3, p.so2_mg_nm3, p.pm25_mg_nm3])
      .filter((v) => v !== null).map(Number);
    const maxValue = Math.max(10, ...values) * 1.12;
    context.font = "9px ui-monospace, monospace";
    context.textAlign = "right"; context.textBaseline = "middle";
    for (let i=0; i<=4; i+=1) {
      const y = margin.top + plotHeight * i / 4;
      context.strokeStyle = "rgba(148,166,184,.14)";
      context.beginPath(); context.moveTo(margin.left,y); context.lineTo(width-margin.right,y); context.stroke();
      context.fillStyle = "#8495a4";
      context.fillText(fmt(maxValue * (4-i) / 4), margin.left-7, y);
    }
    points.forEach((p,i) => {
      if (i%4 !== 0 && i !== points.length-1) return;
      const x = margin.left + (points.length <= 1 ? 0 : plotWidth*i/(points.length-1));
      const date = new Date(p.hour);
      context.fillStyle = "#8495a4"; context.textAlign = "center";
      context.fillText(Number.isNaN(date.getTime()) ? "" : String(date.getUTCHours()).padStart(2,"0")+":00",x,height-10);
    });
    const keys = ["nox_mg_nm3","so2_mg_nm3","pm25_mg_nm3"];
    const colors = ["#72a9e4","#74c5aa","#b59ada"];
    keys.forEach((key,j) => {
      context.beginPath(); let started = false;
      points.forEach((p,i) => {
        if (p[key] === null || p[key] === undefined) return;
        const x = margin.left + (points.length <= 1 ? 0 : plotWidth*i/(points.length-1));
        const y = margin.top + plotHeight - Number(p[key])/maxValue*plotHeight;
        if (!started) { context.moveTo(x,y); started = true; } else context.lineTo(x,y);
      });
      context.strokeStyle = colors[j]; context.lineWidth = j === 0 ? 2 : 1.6; context.lineJoin = "round"; context.stroke();
    });
  }
  function renderAdvancedAnalytics(data) {
    state.analytics = data;
    const summary = data.summary || {};
    const loads = summary.mass_emission_kg_h || {};
    const entries = [
      ["NOₓ", "nox_mg_nm3", "mass-nox"],
      ["SO₂", "so2_mg_nm3", "mass-so2"],
      ["PM2.5", "pm25_mg_nm3", "mass-pm"]
    ];
    const maxLoad = Math.max(0.001, ...entries.map((item) => Number(loads[item[1]] || 0)));
    $("#mass-load-list").innerHTML = entries.map((item) => {
      const value = Number(loads[item[1]] || 0);
      const width = Math.min(100, Math.max(0, value / maxLoad * 100));
      return '<div class="mass-load-item"><div class="mass-load-head"><span>' + item[0] +
        '</span><strong>' + fmt(value, 3) + ' kg/h</strong></div><div class="mass-track"><div class="mass-fill ' +
        item[2] + '" style="width:' + width.toFixed(1) + '%"></div></div><div class="mass-load-sub">' +
        '<span>Fleet sum from latest stack readings</span><span>' + (width >= 99.9 ? "Highest" : "Relative") +
        '</span></div></div>';
    }).join("");
    $("#diagnostic-kpis").innerHTML = [
      [summary.fresh_assets, "Fresh stacks"],
      [summary.stale_or_future_assets, "Stale / future"],
      [summary.anomalous_assets, "Anomalous"],
      [summary.quality_flags, "Quality flags"]
    ].map((item) => '<div class="diagnostic-kpi"><strong>' + fmt(item[0]) +
      '</strong><span>' + item[1] + '</span></div>').join("");

    const assets = data.assets || [];
    const attention = assets.filter((asset) =>
      asset.telemetry_state !== "fresh" || asset.anomaly_detected || (asset.quality_flags || []).length
    ).slice(0, 6);
    if (!attention.length) {
      $("#diagnostic-list").innerHTML = '<div class="empty-alert">No current freshness, flatline or anomaly flags.</div>';
      return;
    }
    $("#diagnostic-list").innerHTML = attention.map((asset) => {
      const anomalyMetrics = Object.entries(asset.metrics || {})
        .filter((entry) => entry[1].anomaly)
        .map((entry) => entry[0].replace("_mg_nm3", "").replace("_ppm", "").toUpperCase());
      const flags = (asset.quality_flags || []).map((flag) => flag.code.replaceAll("_", " "));
      const stateLabel = asset.telemetry_state === "fresh" ? "FRESH" :
        asset.telemetry_state === "stale" ? "STALE · " + fmt(asset.age_minutes) + "m" : "FUTURE TIME";
      const detail = [
        anomalyMetrics.length ? "ANOMALY: " + anomalyMetrics.join(", ") : "",
        flags.length ? flags.join(", ") : "",
        "n=" + fmt(asset.sample_count)
      ].filter(Boolean).join(" · ");
      const indicator = asset.anomaly_detected ? "anomaly" :
        asset.telemetry_state === "fresh" ? "" : "stale";
      return '<div class="diagnostic-item"><span class="diagnostic-indicator ' + indicator +
        '"></span><div class="diagnostic-copy"><strong>' + esc(asset.facility_name) + " / " +
        esc(asset.stack_id) + '</strong><small>' + esc(detail) + '</small></div><span class="diagnostic-state">' +
        esc(stateLabel) + "</span></div>";
    }).join("");
  }

  async function refresh() {
    const button = $("#refresh-button");
    button.disabled = true; button.textContent = "…";
    try {
      const results = await Promise.all([api("/api/overview"), api("/api/readings?limit=100"), api("/api/analytics").catch((error) => { toast("Advanced analytics unavailable: " + error.message); return null; })]);
      const overview = results[0], readings = results[1], analytics = results[2];
      state.overview = overview;
      renderKpis(overview); renderPollutants(overview); renderFacilities(overview);
      renderAlerts(overview); renderRecommendations(overview.recommendations);
      renderReadings(readings.items, readings.count); drawTrend(overview.trend); if (analytics) renderAdvancedAnalytics(analytics);
      text("#connection-label", "Connected");
      text("#last-sync", "Synced " + new Date().toLocaleTimeString());
      text("#trend-updated", "Updated " + new Date(overview.generated_at).toLocaleTimeString());
      $("#demo-notice").hidden = readings.items.every((item) => item.source !== "demo-seed");
    } catch (error) {
      text("#connection-label", "Connection unavailable");
      text("#last-sync", "Start the local Python service");
      toast(error.message || "Unable to refresh dashboard.");
    } finally { button.disabled = false; button.textContent = "↻"; }
  }
  function download(filename, mime, content) {
    const blob = new Blob([content], { type:mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url; link.download = filename;
    document.body.appendChild(link); link.click(); link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function downloadCsv() {
    if (!state.readings.length) { toast("There are no readings to export."); return; }
    const columns = ["observed_at","facility_id","facility_name","stack_id","co2_ppm","nox_mg_nm3","so2_mg_nm3","pm25_mg_nm3","temperature_c","flow_nm3_h","source"];
    const quote = (v) => '"' + String(v === null || v === undefined ? "" : v).replace(/"/g,'""') + '"';
    const csv = [columns.join(","), ...state.readings.map((row) => columns.map((col) => quote(row[col])).join(","))].join("\r\n");
    download("emission-readings-" + new Date().toISOString().slice(0,10) + ".csv","text/csv;charset=utf-8",csv);
    toast("CSV export prepared.");
  }
  function downloadReport() {
    if (!state.overview) { toast("Refresh the dashboard before exporting."); return; }
    const report = {
      generated_at:state.overview.generated_at,
      note:"Operational monitoring summary. Configured thresholds are not regulatory limits.",
      kpis:state.overview.kpis, facilities:state.overview.facilities,
      alerts:state.overview.alerts, thresholds:state.overview.thresholds, analytics:state.analytics
    };
    download("emission-summary-" + new Date().toISOString().slice(0,10) + ".json",
      "application/json", JSON.stringify(report,null,2));
    toast("Operational report exported.");
  }
  function updateClock() { text("#clock", new Date().toISOString().slice(11,19) + " UTC"); }
  $("#refresh-button").addEventListener("click", refresh);
  $("#download-csv").addEventListener("click", downloadCsv);
  $("#export-button").addEventListener("click", downloadReport);
  $("#dismiss-notice").addEventListener("click", () => { $("#demo-notice").hidden = true; });
  window.addEventListener("resize", () => { if (state.overview) drawTrend(state.overview.trend); });
  updateClock(); window.setInterval(updateClock, 1000); refresh();
})();

/**
 * Dashboard SSE Client
 * Connects to /dashboard/events and updates the UI in real-time.
 */

(function () {
  'use strict';

  // ── DOM refs ───────────────────────────────────────────────────
  const stageTrack     = document.getElementById('stageTrack');
  const pipelineStatus = document.getElementById('pipelineStatus');
  const consoleBody    = document.getElementById('consoleBody');
  const filesList      = document.getElementById('filesList');
  const previewBody    = document.getElementById('previewBody');
  const btnOpenSite    = document.getElementById('btnOpenSite');
  const btnClear       = document.getElementById('btnClear');
  const clockEl        = document.getElementById('clock');

  // Stat value elements
  const statFiles  = document.querySelector('#statFiles .stat-value');
  const statLines  = document.querySelector('#statLines .stat-value');
  const statEvents = document.querySelector('#statEvents .stat-value');
  const statStatus = document.querySelector('#statStatus .stat-value');

  // ── State ──────────────────────────────────────────────────────
  let totalFiles  = 0;
  let totalLines  = 0;
  let eventCount  = 0;
  let firstLog    = true;

  // ── Clock ──────────────────────────────────────────────────────
  function updateClock() {
    const now = new Date();
    clockEl.textContent = now.toLocaleTimeString('en-US', { hour12: false });
  }
  setInterval(updateClock, 1000);
  updateClock();

  // ── Clear button ───────────────────────────────────────────────
  btnClear.addEventListener('click', function () {
    consoleBody.innerHTML = '';
    firstLog = true;
  });

  // ── Helpers ────────────────────────────────────────────────────
  function timeStr() {
    const now = new Date();
    const h = String(now.getHours()).padStart(2, '0');
    const m = String(now.getMinutes()).padStart(2, '0');
    const s = String(now.getSeconds()).padStart(2, '0');
    return h + ':' + m + ':' + s;
  }

  function appendLog(level, message) {
    if (firstLog) {
      consoleBody.innerHTML = '';
      firstLog = false;
    }

    const badgeMap = {
      info:    { cls: 'badge-info',    label: 'INFO' },
      success: { cls: 'badge-success', label: 'OK' },
      warn:    { cls: 'badge-warn',    label: 'WARN' },
      error:   { cls: 'badge-error',   label: 'ERR' },
    };
    const badge = badgeMap[level] || badgeMap.info;
    const lineClass = 'console-' + (level || 'info');

    const div = document.createElement('div');
    div.className = 'console-line ' + lineClass;
    div.innerHTML =
      '<span class="console-time">' + timeStr() + '</span>' +
      '<span class="console-badge ' + badge.cls + '">' + badge.label + '</span>' +
      '<span>' + escapeHtml(message) + '</span>';

    consoleBody.appendChild(div);
    consoleBody.scrollTop = consoleBody.scrollHeight;
  }

  function escapeHtml(text) {
    var d = document.createElement('div');
    d.textContent = text;
    return d.innerHTML;
  }

  function getFileExt(filename) {
    var parts = filename.split('.');
    return parts.length > 1 ? parts[parts.length - 1].toLowerCase() : '';
  }

  // ── Stage Progress ─────────────────────────────────────────────
  function setStageActive(stageName) {
    var items = stageTrack.querySelectorAll('.stage-item');
    var connectors = stageTrack.querySelectorAll('.stage-connector');
    var found = false;
    var connectorIdx = 0;

    items.forEach(function (item) {
      var name = item.getAttribute('data-stage');
      if (found) {
        // future stages — untouched
        item.className = 'stage-item';
      } else if (name === stageName) {
        item.className = 'stage-item active';
        found = true;
      } else {
        // past stages — done
        item.className = 'stage-item done';
      }
    });

    // Mark connectors between done stages as done
    connectors.forEach(function (c, idx) {
      if (idx < getStageIndex(stageName)) {
        c.className = 'stage-connector done';
      } else {
        c.className = 'stage-connector';
      }
    });

    pipelineStatus.textContent = stageName;
    pipelineStatus.className = 'card-tag';
  }

  function setStageComplete(stageName) {
    var items = stageTrack.querySelectorAll('.stage-item');
    items.forEach(function (item) {
      if (item.getAttribute('data-stage') === stageName) {
        item.className = 'stage-item done';
      }
    });

    // Also mark the connector before this stage as done
    var connectors = stageTrack.querySelectorAll('.stage-connector');
    var idx = getStageIndex(stageName);
    if (idx > 0 && connectors[idx - 1]) {
      connectors[idx - 1].className = 'stage-connector done';
    }
  }

  function getStageIndex(name) {
    var stages = ['CHECK', 'PROJECT', 'AI GENERATE', 'WRITE FILES', 'DEV SERVER'];
    return stages.indexOf(name);
  }

  // ── File cards ─────────────────────────────────────────────────
  function addFileCard(filename, lines, size) {
    // Remove empty state
    var empty = filesList.querySelector('.files-empty');
    if (empty) empty.remove();

    var ext = getFileExt(filename);
    var iconLabel = ext.toUpperCase() || 'FILE';

    var card = document.createElement('div');
    card.className = 'file-card';
    card.innerHTML =
      '<div class="file-icon ' + ext + '">' + iconLabel + '</div>' +
      '<div class="file-info">' +
        '<div class="file-name">' + escapeHtml(filename) + '</div>' +
        '<div class="file-meta">' + lines + ' lines &middot; ' + formatSize(size) + '</div>' +
      '</div>';

    filesList.appendChild(card);

    totalFiles++;
    totalLines += lines;
    statFiles.textContent = totalFiles;
    statLines.textContent = totalLines;
  }

  function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    return (bytes / 1024).toFixed(1) + ' KB';
  }

  // ── Site Preview ───────────────────────────────────────────────
  function showSitePreview(url) {
    previewBody.innerHTML =
      '<iframe class="preview-iframe" src="/" title="Generated website preview"></iframe>';
    btnOpenSite.style.display = 'inline-flex';
    btnOpenSite.href = url || '/';

    statStatus.textContent = 'Live';
    statStatus.className = 'stat-value status-dot-live';
  }

  // ── SSE Connection ─────────────────────────────────────────────
  function connectSSE() {
    var source = new EventSource('/dashboard/events');

    source.addEventListener('message', function (e) {
      try {
        var payload = JSON.parse(e.data);
        eventCount++;
        statEvents.textContent = eventCount;
        handleEvent(payload.type, payload.data);
      } catch (err) {
        console.error('SSE parse error:', err);
      }
    });

    source.addEventListener('error', function () {
      appendLog('warn', 'SSE connection lost — retrying...');
      setTimeout(function () {
        source.close();
        connectSSE();
      }, 3000);
    });
  }

  function handleEvent(type, data) {
    switch (type) {
      case 'stage_start':
        setStageActive(data.stage);
        appendLog('info', 'Stage started: ' + data.stage);
        break;

      case 'stage_complete':
        setStageComplete(data.stage);
        appendLog('success', 'Stage completed: ' + data.stage);
        break;

      case 'log':
        appendLog(data.level || 'info', data.message || '');
        break;

      case 'file_written':
        addFileCard(data.filename, data.lines || 0, data.size || 0);
        appendLog('success', 'File written: ' + data.filename);
        break;

      case 'server_ready':
        showSitePreview(data.url);
        pipelineStatus.textContent = 'Complete';
        pipelineStatus.className = 'card-tag tag-done';
        appendLog('success', 'Site is live at ' + (data.url || '/'));
        break;

      case 'error':
        appendLog('error', data.message || 'An error occurred');
        pipelineStatus.textContent = 'Error';
        pipelineStatus.className = 'card-tag tag-error';
        statStatus.textContent = 'Error';
        statStatus.className = 'stat-value status-dot-error';
        break;

      default:
        appendLog('info', type + ': ' + JSON.stringify(data));
    }
  }

  // ── Init ───────────────────────────────────────────────────────
  connectSSE();
})();

// FastCut Frontend Logic (app.js)
// Free & Open Source Silence Cutter by Vassity

let currentFilePath = null;
let currentDuration = 0;
let currentPreset = 'compact';
let analysisData = null;
let clientAnalysisCache = {};
let isAnalyzing = false;
let isExporting = false;
let pollTimer = null;
let lastExportResult = null;

let appConfig = {
  recordings_dir: "",
  export_dir: "",
  default_intensity: "compact",
  davinci_export_timeline: true,
  premiere_export_timeline: true
};

const PRESET_CONFIGS = {
  natural: { pct: '25%', db: -34, desc: 'Natural breathing room, relaxed pace (+140ms/+180ms padding)' },
  compact: { pct: '50%', db: -35, desc: 'Crisp tutorial pace, tight pauses (+80ms/+120ms padding)' },
  super:   { pct: '100%', db: -36, desc: 'Ultra-dense, zero dead air, high-energy flow (+30ms/+50ms padding)' }
};

// DOM Elements
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const btnBrowse = document.getElementById('btnBrowse');
const btnPastePath = document.getElementById('btnPastePath');

const emptyState = document.getElementById('emptyState');
const fileLoadedCard = document.getElementById('fileLoadedCard');
const btnClearFile = document.getElementById('btnClearFile');

const lblFileName = document.getElementById('lblFileName');
const lblStreamInfo = document.getElementById('lblStreamInfo');
const lblOriginalDur = document.getElementById('lblOriginalDur');
const lblSilenceCount = document.getElementById('lblSilenceCount');
const lblCleanDur = document.getElementById('lblCleanDur');
const lblTimeSaved = document.getElementById('lblTimeSaved');

const videoLane = document.getElementById('videoLane');
const audioLane = document.getElementById('audioLane');
const timelineLanes = document.getElementById('timelineLanes');

const intensityPct = document.getElementById('intensityPct');
const presetDesc = document.getElementById('presetDesc');
const segmentBtns = document.querySelectorAll('.segment-btn');

const chkAutoCuts = document.getElementById('chkAutoCuts');
const chkPremiereXml = document.getElementById('chkPremiereXml');

const lblExportDir = document.getElementById('lblExportDir');
const btnChangeExportDir = document.getElementById('btnChangeExportDir');
const btnOpenDestFolder = document.getElementById('btnOpenDestFolder');
const exportDestBox = document.getElementById('exportDestBox');

const btnMainExport = document.getElementById('btnMainExport');
const progressContainer = document.getElementById('progressContainer');
const progressBarFill = document.getElementById('progressBarFill');
const progressMsg = document.getElementById('progressMsg');
const progressPct = document.getElementById('progressPct');

const successCard = document.getElementById('successCard');
const successDetails = document.getElementById('successDetails');
const btnOpenFolder = document.getElementById('btnOpenFolder');
const btnLaunchDaVinci = document.getElementById('btnLaunchDaVinci');
const btnLaunchPremiere = document.getElementById('btnLaunchPremiere');
const btnStartNewCut = document.getElementById('btnStartNewCut');
const btnHeaderReset = document.getElementById('btnHeaderReset');
const statusText = document.getElementById('statusText');

// Buy Me a Coffee link
const btnBuyCoffee = document.getElementById('btnBuyCoffee');

// Settings Modal
const settingsModal = document.getElementById('settingsModal');
const btnOpenSettings = document.getElementById('btnOpenSettings');
const btnCloseSettings = document.getElementById('btnCloseSettings');
const btnCancelSettings = document.getElementById('btnCancelSettings');
const btnSaveSettings = document.getElementById('btnSaveSettings');
const txtExportDir = document.getElementById('txtExportDir');
const btnBrowseExportDir = document.getElementById('btnBrowseExportDir');
const btnClearExportDir = document.getElementById('btnClearExportDir');

// License Subsystem Elements
const btnLicenseBadge = document.getElementById('btnLicenseBadge');
const licenseModal = document.getElementById('licenseModal');
const btnCloseLicense = document.getElementById('btnCloseLicense');
const btnCloseLicenseBtn = document.getElementById('btnCloseLicenseBtn');
const lblLicenseStatusTitle = document.getElementById('lblLicenseStatusTitle');
const lblLicenseHwid = document.getElementById('lblLicenseHwid');
const lblLicenseDesc = document.getElementById('lblLicenseDesc');
const txtLicenseKey = document.getElementById('txtLicenseKey');
const btnActivateLicense = document.getElementById('btnActivateLicense');
const licenseFeedback = document.getElementById('licenseFeedback');
const btnDeactivateLicense = document.getElementById('btnDeactivateLicense');
const btnOpenLicenseFromSettings = document.getElementById('btnOpenLicenseFromSettings');
const lblSettingsLicStatus = document.getElementById('lblSettingsLicStatus');

let licenseState = {
  is_licensed: false,
  status: "trial",
  email: "",
  key_masked: "",
  machine_id: ""
};

// Window Controls
const btnWinMin = document.getElementById('btnWinMin');
const btnWinMax = document.getElementById('btnWinMax');
const btnWinClose = document.getElementById('btnWinClose');

document.addEventListener('DOMContentLoaded', async () => {
  setupEventListeners();
  await fetchConfig();
  await fetchLicenseStatus();
  checkUrlParams();
});

async function fetchConfig() {
  try {
    const res = await fetch('/api/config');
    if (res.ok) {
      appConfig = await res.json();
      updateExportDirDisplay();
      if (appConfig.default_intensity && PRESET_CONFIGS[appConfig.default_intensity]) {
        currentPreset = appConfig.default_intensity;
        segmentBtns.forEach(btn => {
          btn.classList.toggle('active', btn.dataset.preset === currentPreset);
        });
        updatePresetUI(currentPreset);
      }
      if (chkAutoCuts && appConfig.davinci_export_timeline !== undefined) {
        chkAutoCuts.checked = appConfig.davinci_export_timeline;
      }
      if (chkPremiereXml && appConfig.premiere_export_timeline !== undefined) {
        chkPremiereXml.checked = appConfig.premiere_export_timeline;
      }
    }
  } catch (err) {
    console.error("Config fetch error:", err);
  }
}

function updateExportDirDisplay() {
  if (lblExportDir) {
    if (appConfig.export_dir && appConfig.export_dir.trim()) {
      lblExportDir.textContent = appConfig.export_dir;
      lblExportDir.style.color = '#fff';
    } else {
      lblExportDir.textContent = "Same folder as source video (default)";
      lblExportDir.style.color = '#8b92a0';
    }
  }
}

async function fetchLicenseStatus() {
  try {
    const res = await fetch('/api/license/status');
    if (res.ok) {
      licenseState = await res.json();
      updateLicenseUI();
    }
  } catch (err) {
    console.error("License status error:", err);
  }
}

function updateLicenseUI() {
  if (btnLicenseBadge) {
    if (licenseState.is_licensed) {
      btnLicenseBadge.textContent = "PRO ✓";
      btnLicenseBadge.className = "btn-license-badge licensed";
      btnLicenseBadge.title = `Licensed to ${licenseState.email || 'this PC'} (Click to manage)`;
    } else {
      btnLicenseBadge.textContent = "🔒 TRIAL";
      btnLicenseBadge.className = "btn-license-badge trial";
      btnLicenseBadge.title = "Trial Mode (60s limit) — Click to Activate";
    }
  }

  if (lblSettingsLicStatus) {
    lblSettingsLicStatus.textContent = licenseState.is_licensed ? `Lifetime Pro (${licenseState.email || 'Active'})` : "Trial Mode (60s limit)";
    lblSettingsLicStatus.style.color = licenseState.is_licensed ? "var(--accent-green)" : "var(--accent-orange)";
  }

  if (lblLicenseStatusTitle) {
    lblLicenseStatusTitle.textContent = licenseState.is_licensed ? "✓ Lifetime Pro License Active" : "🔒 Trial Mode";
    lblLicenseStatusTitle.style.color = licenseState.is_licensed ? "var(--accent-green)" : "var(--accent-orange)";
  }

  if (lblLicenseHwid) {
    lblLicenseHwid.textContent = `ID: ${licenseState.machine_id || '****'}`;
  }

  if (lblLicenseDesc) {
    if (licenseState.is_licensed) {
      lblLicenseDesc.textContent = `Activated for ${licenseState.email || 'this machine'}. Unlimited lifetime exports unlocked with zero restrictions.`;
    } else {
      lblLicenseDesc.textContent = "Unlicensed copy. Exports are limited to 60 seconds of clean speech. Enter a license key to unlock unlimited lifetime cutting.";
    }
  }

  if (btnDeactivateLicense) {
    btnDeactivateLicense.style.display = licenseState.is_licensed ? "inline-block" : "none";
  }
}

async function activateLicenseKey() {
  const key = txtLicenseKey.value.trim();
  if (!key) {
    showLicenseFeedback("Please enter a valid license key.", false);
    return;
  }

  btnActivateLicense.disabled = true;
  btnActivateLicense.textContent = "Validating...";
  showLicenseFeedback("Connecting to activation server...", null);

  try {
    const res = await fetch('/api/license/activate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ license_key: key })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.message || "Activation failed");

    licenseState = data.license || licenseState;
    licenseState.is_licensed = true;
    updateLicenseUI();
    showLicenseFeedback("✓ " + data.message, true);
    txtLicenseKey.value = "";
    if (statusText) statusText.textContent = "✓ FastCut Pro activated successfully!";
  } catch (err) {
    showLicenseFeedback("⚠️ " + err.message, false);
  } finally {
    btnActivateLicense.disabled = false;
    btnActivateLicense.textContent = "Activate";
  }
}

async function deactivateLicenseKey() {
  if (!confirm("Are you sure you want to deactivate FastCut on this machine? You can reactivate it later with your key.")) return;
  try {
    const res = await fetch('/api/license/deactivate', { method: 'POST' });
    const data = await res.json();
    await fetchLicenseStatus();
    showLicenseFeedback(data.message || "License deactivated.", null);
    if (statusText) statusText.textContent = "FastCut deactivated on this PC.";
  } catch (err) {
    showLicenseFeedback("Error: " + err.message, false);
  }
}

function showLicenseFeedback(msg, isSuccess) {
  if (!licenseFeedback) return;
  licenseFeedback.style.display = "block";
  licenseFeedback.textContent = msg;
  if (isSuccess === true) {
    licenseFeedback.style.color = "var(--accent-green)";
  } else if (isSuccess === false) {
    licenseFeedback.style.color = "var(--accent-red)";
  } else {
    licenseFeedback.style.color = "var(--text-muted)";
  }
}

function setupEventListeners() {
  // Buy Me a Coffee in WebView
  if (btnBuyCoffee) {
    btnBuyCoffee.addEventListener('click', (e) => {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.open_url) {
        e.preventDefault();
        window.pywebview.api.open_url('https://buymeacoffee.com/vassity');
      }
    });
  }

  // Window Controls
  if (btnWinMin) {
    btnWinMin.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api) window.pywebview.api.minimize();
    });
  }
  if (btnWinMax) {
    btnWinMax.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api) window.pywebview.api.toggle_maximize();
    });
  }
  if (btnWinClose) {
    btnWinClose.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api) window.pywebview.api.close();
      else window.close();
    });
  }

  // Browse File (Native Windows picker with HTML5 fallback)
  btnBrowse.addEventListener('click', async () => {
    statusText.textContent = "Opening Windows file picker...";
    try {
      const res = await fetch('/api/native-browse', { method: 'POST' });
      const data = await res.json();
      if (data.file_path) {
        loadFile(data.file_path, data.file_name, data.metadata);
        return;
      }
    } catch (e) {
      console.log("Native browse fallback:", e);
    }
    fileInput.click();
  });

  fileInput.addEventListener('change', async (e) => {
    if (e.target.files.length > 0) {
      await handleFileUpload(e.target.files[0]);
    }
  });

  // Paste Path
  if (btnPastePath) {
    btnPastePath.addEventListener('click', async () => {
      let p = "";
      try {
        if (navigator.clipboard && navigator.clipboard.readText) {
          p = await navigator.clipboard.readText();
        }
      } catch (e) {}
      const input = prompt("Enter or paste absolute video/audio file path:", p);
      if (input && input.trim()) {
        loadFile(input.trim());
      }
    });
  }

  // Clear / Change File
  if (btnClearFile) {
    btnClearFile.addEventListener('click', () => {
      resetToFileInput();
    });
  }

  // Change Export Folder
  if (btnChangeExportDir) {
    btnChangeExportDir.addEventListener('click', async () => {
      try {
        const res = await fetch('/api/browse-folder?target_key=export_dir', { method: 'POST' });
        const data = await res.json();
        if (data.status === 'success' && data.folder) {
          appConfig.export_dir = data.folder;
          updateExportDirDisplay();
          statusText.textContent = `Export directory updated: ${data.folder}`;
        }
      } catch (e) {
        console.error(e);
      }
    });
  }

  // Open Destination Folder button
  if (btnOpenDestFolder) {
    btnOpenDestFolder.addEventListener('click', async () => {
      try {
        let res;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_folder) {
          res = await window.pywebview.api.open_folder();
        } else {
          const resp = await fetch('/api/open-folder', { method: 'POST' });
          res = await resp.json();
        }
        if (res && res.status === 'success') {
          if (statusText) statusText.textContent = "✓ Opened export folder in Explorer";
        }
      } catch (e) {
        console.error("Open folder error:", e);
      }
    });
  }

  // Click destination box to reveal in Explorer
  if (exportDestBox) {
    exportDestBox.addEventListener('click', () => {
      fetch('/api/open-folder', { method: 'POST' });
    });
  }

  // Settings Modal
  if (btnOpenSettings) {
    btnOpenSettings.addEventListener('click', () => {
      txtExportDir.value = appConfig.export_dir || "";
      settingsModal.style.display = 'flex';
    });
  }
  if (btnCloseSettings) btnCloseSettings.addEventListener('click', () => settingsModal.style.display = 'none');
  if (btnCancelSettings) btnCancelSettings.addEventListener('click', () => settingsModal.style.display = 'none');

  // License Activation Modal Listeners
  if (btnLicenseBadge) {
    btnLicenseBadge.addEventListener('click', () => {
      if (licenseFeedback) licenseFeedback.style.display = 'none';
      licenseModal.style.display = 'flex';
    });
  }
  if (btnOpenLicenseFromSettings) {
    btnOpenLicenseFromSettings.addEventListener('click', () => {
      settingsModal.style.display = 'none';
      if (licenseFeedback) licenseFeedback.style.display = 'none';
      licenseModal.style.display = 'flex';
    });
  }
  if (btnCloseLicense) btnCloseLicense.addEventListener('click', () => licenseModal.style.display = 'none');
  if (btnCloseLicenseBtn) btnCloseLicenseBtn.addEventListener('click', () => licenseModal.style.display = 'none');
  if (btnActivateLicense) btnActivateLicense.addEventListener('click', activateLicenseKey);
  if (txtLicenseKey) {
    txtLicenseKey.addEventListener('keyup', (e) => {
      if (e.key === 'Enter') activateLicenseKey();
    });
  }
  if (btnDeactivateLicense) btnDeactivateLicense.addEventListener('click', deactivateLicenseKey);

  if (btnBrowseExportDir) {
    btnBrowseExportDir.addEventListener('click', async () => {
      const res = await fetch('/api/browse-folder?target_key=export_dir', { method: 'POST' });
      const d = await res.json();
      if (d.folder) txtExportDir.value = d.folder;
    });
  }

  if (btnClearExportDir) {
    btnClearExportDir.addEventListener('click', () => {
      txtExportDir.value = "";
    });
  }

  if (btnSaveSettings) {
    btnSaveSettings.addEventListener('click', async () => {
      const payload = {
        export_dir: txtExportDir.value.trim(),
        default_intensity: currentPreset,
        davinci_export_timeline: chkAutoCuts ? chkAutoCuts.checked : true,
        premiere_export_timeline: chkPremiereXml ? chkPremiereXml.checked : true
      };
      const res = await fetch('/api/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        appConfig = await res.json();
        updateExportDirDisplay();
        settingsModal.style.display = 'none';
        statusText.textContent = "Settings saved persistently.";
      }
    });
  }

  // Drag and Drop
  ['dragenter', 'dragover'].forEach(evt => {
    window.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.add('drag-over');
    });
  });

  ['dragleave', 'dragend'].forEach(evt => {
    window.addEventListener(evt, (e) => {
      e.preventDefault();
      dropZone.classList.remove('drag-over');
    });
  });

  window.addEventListener('drop', async (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const file = e.dataTransfer.files[0];
      if (file.path) {
        loadFile(file.path, file.name);
      } else {
        await handleFileUpload(file);
      }
    }
  });

  // Open Folder in success card
  if (btnOpenFolder) {
    btnOpenFolder.addEventListener('click', async () => {
      const cleanPath = lastExportResult ? (lastExportResult.clean_file || lastExportResult.clean_mp4) : null;
      try {
        let res;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_file_location) {
          res = await window.pywebview.api.open_file_location(cleanPath || "");
        } else if (cleanPath) {
          const resp = await fetch('/api/open-file-location', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ file_path: cleanPath })
          });
          res = await resp.json();
        } else {
          const resp = await fetch('/api/open-folder', { method: 'POST' });
          res = await resp.json();
        }
        if (res && res.status === 'success') {
          if (statusText) statusText.textContent = "✓ Revealed in Windows Explorer";
        }
      } catch (e) {
        console.error("Open folder error:", e);
      }
    });
  }

  // Launch DaVinci Resolve button
  if (btnLaunchDaVinci) {
    btnLaunchDaVinci.addEventListener('click', async () => {
      const targetXml = lastExportResult ? lastExportResult.resolve_fcpxml : "";
      try {
        if (statusText) statusText.textContent = "Opening DaVinci Resolve & revealing timeline...";
        let res;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_davinci) {
          res = await window.pywebview.api.open_davinci(targetXml || "");
        } else {
          const resp = await fetch('/api/davinci/open', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ fcpxml_path: targetXml || "" })
          });
          res = await resp.json();
        }
        if (res && res.status === 'success') {
          if (statusText) statusText.textContent = `✓ ${res.message || "DaVinci Resolve timeline ready! Press Ctrl+Shift+I to import."}`;
        }
      } catch (e) {
        if (statusText) statusText.textContent = `⚠️ Error: ${e.message}`;
      }
    });
  }

  // Launch Adobe Premiere Pro button
  if (btnLaunchPremiere) {
    btnLaunchPremiere.addEventListener('click', async () => {
      const targetXml = lastExportResult ? lastExportResult.premiere_xml : "";
      try {
        if (statusText) statusText.textContent = "Opening Adobe Premiere Pro & revealing timeline...";
        let res;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_premiere) {
          res = await window.pywebview.api.open_premiere(targetXml || "");
        } else {
          const resp = await fetch('/api/premiere/open', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ xml_path: targetXml || "" })
          });
          res = await resp.json();
        }
        if (res && res.status === 'success') {
          if (statusText) statusText.textContent = `✓ ${res.message || "Premiere Pro timeline XML ready! Import via File > Import (Ctrl+I)."}`;
        }
      } catch (e) {
        if (statusText) statusText.textContent = `⚠️ Error: ${e.message}`;
      }
    });
  }

  // Start New Cut / Reset Project buttons
  if (btnStartNewCut) {
    btnStartNewCut.addEventListener('click', () => {
      resetToFileInput();
    });
  }

  if (btnHeaderReset) {
    btnHeaderReset.addEventListener('click', () => {
      resetToFileInput();
    });
  }

  // Intensity presets
  segmentBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      if (isExporting) return;
      segmentBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentPreset = btn.dataset.preset;
      updatePresetUI(currentPreset);
      if (currentFilePath) {
        scanSilences();
      }
    });
  });

  // Main Export Button
  btnMainExport.addEventListener('click', () => {
    if (!btnMainExport.disabled && !isAnalyzing && !isExporting) {
      startSingleExport();
    }
  });
}

function checkUrlParams() {
  const urlParams = new URLSearchParams(window.location.search);
  const fileArg = urlParams.get('file');
  if (fileArg) {
    loadFile(fileArg);
  }
}

function updatePresetUI(preset) {
  const cfg = PRESET_CONFIGS[preset];
  intensityPct.textContent = cfg.pct;
  presetDesc.textContent = cfg.desc;
}

async function handleFileUpload(file) {
  if (!file) return;
  statusText.textContent = `Importing ${file.name}...`;
  const formData = new FormData();
  formData.append('file', file);
  try {
    const res = await fetch('/api/upload', {
      method: 'POST',
      body: formData
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Upload failed');
    loadFile(data.file_path, data.file_name, data.metadata);
  } catch (err) {
    statusText.textContent = `Upload failed: ${err.message}`;
    alert(`Could not import file: ${err.message}`);
  }
}

function resetToFileInput() {
  currentFilePath = null;
  currentDuration = 0;
  analysisData = null;
  clientAnalysisCache = {};
  lastExportResult = null;
  isAnalyzing = false;
  isExporting = false;

  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }

  // Clear file input so the same file can be selected again
  if (fileInput) fileInput.value = '';

  // Switch cards
  emptyState.style.display = 'flex';
  fileLoadedCard.style.display = 'none';
  successCard.style.display = 'none';
  if (progressContainer) progressContainer.style.display = 'none';

  // Clear timeline lanes
  if (videoLane) videoLane.replaceChildren();
  if (audioLane) audioLane.replaceChildren();

  // Reset stats labels
  if (lblOriginalDur) lblOriginalDur.textContent = '0:00';
  if (lblCleanDur) lblCleanDur.textContent = '0:00';
  if (lblSilenceCount) lblSilenceCount.textContent = '0 cuts';
  if (lblTimeSaved) lblTimeSaved.textContent = '0.0s (0%)';
  if (lblFileName) lblFileName.textContent = '';
  if (lblStreamInfo) lblStreamInfo.textContent = '';

  // Reset progress indicators
  if (progressBarFill) progressBarFill.style.width = '0%';
  if (progressPct) progressPct.textContent = '0%';
  if (progressMsg) progressMsg.textContent = 'Processing...';

  // Hide NLE buttons
  if (btnLaunchDaVinci) btnLaunchDaVinci.style.display = 'none';
  if (btnLaunchPremiere) btnLaunchPremiere.style.display = 'none';

  // Reset main action button and status
  btnMainExport.disabled = true;
  btnMainExport.innerHTML = '✂️ EXPORT CLEAN TAKE';
  statusText.textContent = 'Drop video or audio file to start';

  // Reset background job on server
  fetch('/api/reset-job', { method: 'POST' }).catch(() => {});
}

function loadFile(filePath, label, meta) {
  currentFilePath = filePath;
  analysisData = null;
  clientAnalysisCache = {};

  emptyState.style.display = 'none';
  fileLoadedCard.style.display = 'flex';
  successCard.style.display = 'none';

  const displayName = label || filePath.split(/[\\/]/).pop();
  lblFileName.textContent = displayName;
  lblFileName.title = filePath;

  if (meta && lblStreamInfo) {
    if (meta.is_audio_only) {
      lblStreamInfo.textContent = `AUDIO ONLY (${meta.audio_codec.toUpperCase()})`;
    } else {
      lblStreamInfo.textContent = `${meta.width}x${meta.height} @ ${meta.fps}fps (${meta.video_codec.toUpperCase()})`;
    }
  }

  // Lock Export button immediately until silence scan completes
  btnMainExport.disabled = true;
  btnMainExport.innerHTML = '⏳ Scanning Audio...';
  statusText.textContent = `Scanning pauses with ${currentPreset.toUpperCase()} preset...`;

  scanSilences();
}

function formatMinutes(sec) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

function applyAnalysisData(data) {
  analysisData = data;
  currentDuration = data.total_duration;

  if (data.metadata && lblStreamInfo) {
    if (data.metadata.is_audio_only) {
      lblStreamInfo.textContent = `AUDIO (${data.metadata.audio_codec.toUpperCase()})`;
    } else {
      lblStreamInfo.textContent = `${data.metadata.width}x${data.metadata.height} @ ${data.metadata.fps}fps (${data.metadata.video_codec.toUpperCase()})`;
    }
  }

  lblOriginalDur.textContent = `${formatMinutes(data.total_duration)} (${data.total_duration.toFixed(1)}s)`;
  lblCleanDur.textContent = `${formatMinutes(data.kept_duration)} (${data.kept_duration.toFixed(1)}s)`;
  lblSilenceCount.textContent = `${data.silence_count} cuts`;
  lblTimeSaved.textContent = `${data.cut_duration.toFixed(1)}s (${data.time_saved_pct}%)`;

  renderTimelineCuts(data);

  statusText.textContent = `Ready! Found ${data.silence_count} pauses (${data.time_saved_pct}% dead air to cut). Press Export Clean Take.`;

  btnMainExport.disabled = false;
  btnMainExport.innerHTML = '✂️ EXPORT CLEAN TAKE';
}

async function scanSilences() {
  if (!currentFilePath) return;

  if (clientAnalysisCache[currentPreset]) {
    applyAnalysisData(clientAnalysisCache[currentPreset]);
    return;
  }

  isAnalyzing = true;
  btnMainExport.disabled = true;
  btnMainExport.innerHTML = '⏳ Scanning Audio...';
  statusText.textContent = `Analyzing audio track with ${currentPreset.toUpperCase()} preset...`;

  try {
    const res = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        file_path: currentFilePath,
        intensity: currentPreset,
        auto_thresh: true
      })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Analysis failed');

    clientAnalysisCache[currentPreset] = data;
    applyAnalysisData(data);
  } catch (err) {
    statusText.textContent = `Scan error: ${err.message}`;
    btnMainExport.disabled = true;
    btnMainExport.innerHTML = '⚠️ Scan Error';
  } finally {
    isAnalyzing = false;
  }
}

function renderTimelineCuts(data) {
  const total = data.total_duration;
  if (!total || total <= 0) return;

  const vFrag = document.createDocumentFragment();
  const aFrag = document.createDocumentFragment();

  data.keep_ranges.forEach(k => {
    const leftPct = (k.start / total) * 100;
    const widthPct = (k.duration / total) * 100;

    const block = document.createElement('div');
    block.className = 'time-block block-kept';
    block.style.left = `${leftPct}%`;
    block.style.width = `${widthPct}%`;
    block.title = `Keep: ${k.start.toFixed(1)}s - ${k.end.toFixed(1)}s (${k.duration.toFixed(2)}s)`;
    vFrag.appendChild(block);
  });

  data.silences.forEach(s => {
    const leftPct = (s.start / total) * 100;
    const widthPct = (s.duration / total) * 100;

    const block = document.createElement('div');
    block.className = 'time-block block-cut';
    block.style.left = `${leftPct}%`;
    block.style.width = `${widthPct}%`;
    block.title = `Silence: ${s.start.toFixed(1)}s - ${s.end.toFixed(1)}s (${s.duration.toFixed(2)}s)`;
    aFrag.appendChild(block);
  });

  videoLane.replaceChildren(vFrag);
  audioLane.replaceChildren(aFrag);
}

// Single Export Workflow
async function startSingleExport() {
  if (!currentFilePath || isExporting) return;
  if (!analysisData || !analysisData.keep_ranges) {
    alert("Please wait for audio scan to complete before exporting.");
    return;
  }

  isExporting = true;
  btnMainExport.disabled = true;
  btnMainExport.innerHTML = '⏳ Exporting Clean Take...';
  progressContainer.style.display = 'flex';
  successCard.style.display = 'none';

  const exportDestLabel = appConfig.export_dir ? appConfig.export_dir : "source folder";
  statusText.textContent = `Rendering clean take to ${exportDestLabel}...`;

  try {
    const res = await fetch('/api/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        file_path: currentFilePath,
        intensity: currentPreset,
        auto_thresh: true,
        output_dir: appConfig.export_dir || null,
        keep_ranges: analysisData.keep_ranges,
        export_davinci: chkAutoCuts ? chkAutoCuts.checked : true,
        export_premiere: chkPremiereXml ? chkPremiereXml.checked : true
      })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Export trigger failed');

    pollExportProgress();
  } catch (err) {
    statusText.textContent = `Export error: ${err.message}`;
    btnMainExport.disabled = false;
    btnMainExport.innerHTML = '✂️ EXPORT CLEAN TAKE';
    progressContainer.style.display = 'none';
    isExporting = false;
  }
}

function pollExportProgress() {
  if (pollTimer) clearInterval(pollTimer);

  pollTimer = setInterval(async () => {
    try {
      const res = await fetch('/api/progress');
      const job = await res.json();

      progressBarFill.style.width = `${job.progress}%`;
      progressPct.textContent = `${job.progress}%`;
      progressMsg.textContent = job.message;

      if (job.status === 'done') {
        clearInterval(pollTimer);
        onExportComplete(job.result);
      } else if (job.status === 'error') {
        clearInterval(pollTimer);
        statusText.textContent = `Export failed: ${job.message}`;
        btnMainExport.disabled = false;
        btnMainExport.innerHTML = '✂️ EXPORT CLEAN TAKE';
        isExporting = false;
      }
    } catch (e) {
      console.error(e);
    }
  }, 350);
}

function onExportComplete(result) {
  lastExportResult = result;
  isExporting = false;
  btnMainExport.disabled = false;
  btnMainExport.innerHTML = '✂️ EXPORT CLEAN TAKE';
  progressContainer.style.display = 'none';
  successCard.style.display = 'flex';

  statusText.textContent = '✓ Export complete!';
  const filePath = result.clean_file || result.clean_mp4;
  const fileName = filePath ? filePath.split(/[\\/]/).pop() : "clean_take";
  const durMin = result.clean_duration_sec ? (result.clean_duration_sec / 60).toFixed(1) : "0.0";
  successDetails.innerHTML = `Saved: <strong>${fileName}</strong> (~${durMin} min)<br>Location: <code id="lblExportPath" style="cursor:pointer; text-decoration:underline;" title="Click to reveal in Explorer">${filePath}</code>`;

  const lblExportPath = document.getElementById('lblExportPath');
  if (lblExportPath) {
    lblExportPath.addEventListener('click', () => {
      fetch('/api/open-file-location', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: filePath })
      });
    });
  }

  if (result.resolve_fcpxml && btnLaunchDaVinci) {
    btnLaunchDaVinci.style.display = 'inline-block';
    successDetails.innerHTML += `<br>🎬 <strong>DaVinci Resolve Sliced Timeline (.fcpxml) ready!</strong>`;
  } else if (btnLaunchDaVinci) {
    btnLaunchDaVinci.style.display = 'none';
  }

  if (result.premiere_xml && btnLaunchPremiere) {
    btnLaunchPremiere.style.display = 'inline-block';
    successDetails.innerHTML += `<br>🎞️ <strong>Adobe Premiere Pro Sliced Timeline (.xml) ready!</strong>`;
  } else if (btnLaunchPremiere) {
    btnLaunchPremiere.style.display = 'none';
  }

  if (result.is_trial_export) {
    successDetails.innerHTML += `<div style="margin-top: 10px; padding: 8px 12px; background: rgba(255, 122, 0, 0.12); border: 1px solid rgba(255, 122, 0, 0.35); border-radius: 6px; font-size: 11px; color: #ff9d3b; line-height: 1.4;">
      ⚠️ <strong>Trial Export:</strong> Output was capped to the first ${result.trial_limit_sec}s of clean speech. 
      <a href="#" id="linkUnlockTrial" style="color: #fff; text-decoration: underline; font-weight: 700; margin-left: 6px;">Unlock Lifetime Pro ($19)</a>
    </div>`;
    setTimeout(() => {
      const linkUnlock = document.getElementById('linkUnlockTrial');
      if (linkUnlock) {
        linkUnlock.addEventListener('click', (e) => {
          e.preventDefault();
          licenseModal.style.display = 'flex';
        });
      }
    }, 50);
  }
}

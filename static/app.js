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
  export_dir: "~/Videos/Cut",
  default_intensity: "compact",
  export_video: false,
  davinci_export_timeline: true,
  premiere_export_timeline: false,
  auto_load_editor: true
};

const PRESET_CONFIGS = {
  natural: { pct: '25%', db: -34, desc: 'Natural breathing room, relaxed pace (+140ms / +180ms padding)' },
  compact: { pct: '58%', db: -35, desc: 'Crisp tutorial pace, tight pauses (+80ms / +120ms padding)' },
  super:   { pct: '100%', db: -36, desc: 'Ultra-dense, zero dead air, high-energy flow (+30ms / +50ms padding)' }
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

const chkExportVideo = document.getElementById('chkExportVideo');
const chkFilmcraft = document.getElementById('chkFilmcraft');
const chkAutoCuts = document.getElementById('chkAutoCuts');
const chkPremiereXml = document.getElementById('chkPremiereXml');
const chkAutoLoadEditor = document.getElementById('chkAutoLoadEditor');
const badgeEditorStatus = document.getElementById('badgeEditorStatus');
const lblSelectedFormatsCount = document.getElementById('lblSelectedFormatsCount');

// AI Speech Pruner & Repetition Cutter Elements
const chkSemanticCut = document.getElementById('chkSemanticCut');
const cardSemantic = document.getElementById('cardSemantic');
const semanticOptionsDrawer = document.getElementById('semanticOptionsDrawer');
const chkPruneReps = document.getElementById('chkPruneReps');
const chkPruneBadWords = document.getElementById('chkPruneBadWords');
const chkPruneFillers = document.getElementById('chkPruneFillers');
const txtCustomFillers = document.getElementById('txtCustomFillers');
const btnOpenSemanticModal = document.getElementById('btnOpenSemanticModal');
const lblSemanticFoundBadge = document.getElementById('lblSemanticFoundBadge');
const lblSemanticStatusText = document.getElementById('lblSemanticStatusText');
const legendSemantic = document.getElementById('legendSemantic');
const statPillAi = document.getElementById('statPillAi');
const lblSemanticStatVal = document.getElementById('lblSemanticStatVal');

// Semantic Review Modal Elements
const semanticModal = document.getElementById('semanticModal');
const btnCloseSemanticModal = document.getElementById('btnCloseSemanticModal');
const btnCancelSemanticModal = document.getElementById('btnCancelSemanticModal');
const btnApplySemanticCuts = document.getElementById('btnApplySemanticCuts');
const semanticListContainer = document.getElementById('semanticListContainer');
const semanticEmptyState = document.getElementById('semanticEmptyState');
const lblSemanticSelectionSummary = document.getElementById('lblSemanticSelectionSummary');
const btnFilterAll = document.getElementById('btnFilterAll');
const btnFilterReps = document.getElementById('btnFilterReps');
const btnFilterFillers = document.getElementById('btnFilterFillers');
const btnFilterBadWords = document.getElementById('btnFilterBadWords');
const lblFilterCountAll = document.getElementById('lblFilterCountAll');
const lblFilterCountReps = document.getElementById('lblFilterCountReps');
const lblFilterCountFillers = document.getElementById('lblFilterCountFillers');
const lblFilterCountBadWords = document.getElementById('lblFilterCountBadWords');
const btnSelectAllSemantic = document.getElementById('btnSelectAllSemantic');
const btnDeselectAllSemantic = document.getElementById('btnDeselectAllSemantic');

let semanticState = {
  enabled: false,
  prune_repetitions: true,
  prune_custom_fillers: true,
  custom_filler_words: "so, um, uh, like, you know",
  prune_bad_words: true,
  custom_bad_words: "",
  detected_items: [],
  summary: null,
  activeFilter: 'all',
  isScanning: false,
  rawKeepRangesBackup: null
};

const updateBanner = document.getElementById('updateBanner');
const lblUpdateVersion = document.getElementById('lblUpdateVersion');
const btnDownloadUpdate = document.getElementById('btnDownloadUpdate');
const btnDismissUpdate = document.getElementById('btnDismissUpdate');
const chkAutoUpdates = document.getElementById('chkAutoUpdates');
const btnManualCheckUpdate = document.getElementById('btnManualCheckUpdate');
const lblUpdateCheckFeedback = document.getElementById('lblUpdateCheckFeedback');

const trialModal = document.getElementById('trialModal');
const btnCloseTrialModal = document.getElementById('btnCloseTrialModal');
const btnCloseTrialBtn = document.getElementById('btnCloseTrialBtn');
const lblTrialCooldownTime = document.getElementById('lblTrialCooldownTime');
const lblTrialModalDesc = document.getElementById('lblTrialModalDesc');
let latestDownloadUrl = 'https://github.com/777Business/FastCut-Releases/releases';

// Editor Auto-Load Sync Modal Elements
const editorSyncModal = document.getElementById('editorSyncModal');
const syncTitle = document.getElementById('syncTitle');
const syncSubtitle = document.getElementById('syncSubtitle');
const syncBadge = document.getElementById('syncBadge');
const syncSpinner = document.getElementById('syncSpinner');
const syncSuccessCheck = document.getElementById('syncSuccessCheck');
const syncProgressBar = document.getElementById('syncProgressBar');

const lblExportDir = document.getElementById('lblExportDir');
const btnChangeExportDir = document.getElementById('btnChangeExportDir');
const btnOpenDestFolder = document.getElementById('btnOpenDestFolder');
const exportDestBox = document.getElementById('exportDestBox');
const destIcon = document.getElementById('destIcon');

const btnMainExport = document.getElementById('btnMainExport');
const btnExportIcon = document.getElementById('btnExportIcon');
const btnExportLabel = document.getElementById('btnExportLabel');
const btnExportShortcut = document.getElementById('btnExportShortcut');

// Video Quality Selector Elements
const videoQualityContainer = document.getElementById('videoQualityContainer');
const btnQualityStudio = document.getElementById('btnQualityStudio');
const btnQualityStream = document.getElementById('btnQualityStream');
const qualityAdvisoryBox = document.getElementById('qualityAdvisoryBox');
const qualityAdvisoryText = document.getElementById('qualityAdvisoryText');
const qualityAdvisoryIcon = document.getElementById('qualityAdvisoryIcon');
let currentRenderMode = 'studio';

const progressContainer = document.getElementById('progressContainer');
const progressBarFill = document.getElementById('progressBarFill');
const progressMsg = document.getElementById('progressMsg');
const progressPct = document.getElementById('progressPct');

const successCard = document.getElementById('successCard');
const successDetails = document.getElementById('successDetails');
const btnOpenFolder = document.getElementById('btnOpenFolder');
const btnLaunchFilmcraft = document.getElementById('btnLaunchFilmcraft');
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
      if (chkExportVideo && appConfig.export_video !== undefined) {
        chkExportVideo.checked = appConfig.export_video;
      }
      if (chkFilmcraft && appConfig.filmcraft_export_timeline !== undefined) {
        chkFilmcraft.checked = appConfig.filmcraft_export_timeline;
      }
      if (chkAutoCuts && appConfig.davinci_export_timeline !== undefined) {
        chkAutoCuts.checked = appConfig.davinci_export_timeline;
      }
      if (chkPremiereXml && appConfig.premiere_export_timeline !== undefined) {
        chkPremiereXml.checked = appConfig.premiere_export_timeline;
      }
      if (chkAutoLoadEditor && appConfig.auto_load_editor !== undefined) {
        chkAutoLoadEditor.checked = appConfig.auto_load_editor;
      }
      if (chkAutoUpdates && appConfig.auto_check_updates !== undefined) {
        chkAutoUpdates.checked = appConfig.auto_check_updates;
      }
      if (chkSemanticCut && appConfig.enable_semantic_cut !== undefined) {
        chkSemanticCut.checked = appConfig.enable_semantic_cut;
        semanticState.enabled = appConfig.enable_semantic_cut;
        toggleSemanticDrawer(appConfig.enable_semantic_cut);
      }
      if (chkPruneReps && appConfig.prune_repetitions !== undefined) {
        chkPruneReps.checked = appConfig.prune_repetitions;
        semanticState.prune_repetitions = appConfig.prune_repetitions;
      }
      if (chkPruneFillers && appConfig.prune_custom_fillers !== undefined) {
        chkPruneFillers.checked = appConfig.prune_custom_fillers;
        semanticState.prune_custom_fillers = appConfig.prune_custom_fillers;
      }
      if (txtCustomFillers && appConfig.custom_filler_words) {
        txtCustomFillers.value = appConfig.custom_filler_words;
        semanticState.custom_filler_words = appConfig.custom_filler_words;
      }
      if (chkPruneBadWords && appConfig.prune_bad_words !== undefined) {
        chkPruneBadWords.checked = appConfig.prune_bad_words;
        semanticState.prune_bad_words = appConfig.prune_bad_words;
      }
      updateFormatSelectionCount();
      checkOpenEditors();

      if (appConfig.auto_check_updates !== false) {
        checkForUpdates(false);
      }
    }
  } catch (err) {
    console.error("Config fetch error:", err);
  }
}

function hasValidExportDir() {
  return Boolean(appConfig && appConfig.export_dir && appConfig.export_dir.trim());
}

function setRenderMode(mode) {
  currentRenderMode = mode;
  if (btnQualityStudio) btnQualityStudio.classList.toggle('active', mode === 'studio');
  if (btnQualityStream) btnQualityStream.classList.toggle('active', mode === 'stream');

  if (qualityAdvisoryText && qualityAdvisoryIcon) {
    if (mode === 'studio') {
      qualityAdvisoryIcon.textContent = '💡';
      qualityAdvisoryText.innerHTML = '<strong>Studio Master Quality (Recommended):</strong> Frame-accurate cuts with pristine, unconstrained bitrate motion (zero blur or macroblocking artifacts). Hardware accelerated.';
    } else {
      qualityAdvisoryIcon.textContent = '⚡';
      qualityAdvisoryText.innerHTML = '<strong>Ultra-Fast Stream Copy:</strong> Slices in ~1-2 seconds without re-encoding. <em>Notice:</em> Non-keyframe cuts during high-motion scenes may show macroblock smearing. For moving scenes, use Studio Master or FilmCraft.';
    }
  }
}

function setExportButtonState({ disabled, icon, label, shortcut, title }) {
  if (!btnMainExport) return;
  btnMainExport.disabled = Boolean(disabled);
  if (btnExportIcon && icon !== undefined) btnExportIcon.textContent = icon;
  if (btnExportLabel && label !== undefined) btnExportLabel.textContent = label;
  if (btnExportShortcut) {
    if (shortcut) {
      btnExportShortcut.textContent = shortcut;
      btnExportShortcut.style.display = 'inline-flex';
    } else {
      btnExportShortcut.style.display = 'none';
    }
  }
  if (title !== undefined) btnMainExport.title = title;
}

function updateExportButtonState() {
  if (isExporting) {
    setExportButtonState({
      disabled: true,
      icon: '⏳',
      label: 'EXPORTING CLEAN TAKE...',
      shortcut: null,
      title: 'Export is currently processing'
    });
    return;
  }

  if (isAnalyzing) {
    setExportButtonState({
      disabled: true,
      icon: '⏳',
      label: 'SCANNING AUDIO...',
      shortcut: null,
      title: 'Analyzing pause intervals'
    });
    return;
  }

  if (!currentFilePath) {
    setExportButtonState({
      disabled: true,
      icon: '✂️',
      label: 'EXPORT CLEAN TAKE',
      shortcut: 'Ctrl + E',
      title: 'Drop or select a video/audio file first'
    });
    return;
  }

  let count = 0;
  if (chkExportVideo && chkExportVideo.checked) count++;
  if (chkFilmcraft && chkFilmcraft.checked) count++;
  if (chkAutoCuts && chkAutoCuts.checked) count++;
  if (chkPremiereXml && chkPremiereXml.checked) count++;

  if (count === 0) {
    setExportButtonState({
      disabled: true,
      icon: '⚠️',
      label: 'SELECT AT LEAST 1 FORMAT',
      shortcut: null,
      title: 'Select at least 1 export format above'
    });
    return;
  }

  if (!hasValidExportDir()) {
    setExportButtonState({
      disabled: false,
      icon: '📁',
      label: 'SELECT EXPORT DESTINATION',
      shortcut: null,
      title: 'Choose an export destination folder before cutting'
    });
    return;
  }

  setExportButtonState({
    disabled: false,
    icon: '✂️',
    label: 'EXPORT CLEAN TAKE',
    shortcut: 'Ctrl + E',
    title: 'Cut dead air and export clean files'
  });
}

function updateFormatSelectionCount() {
  let count = 0;
  if (chkExportVideo && chkExportVideo.checked) count++;
  if (chkFilmcraft && chkFilmcraft.checked) count++;
  if (chkAutoCuts && chkAutoCuts.checked) count++;
  if (chkPremiereXml && chkPremiereXml.checked) count++;

  if (lblSelectedFormatsCount) {
    lblSelectedFormatsCount.textContent = `${count} selected`;
  }

  const cardFilmcraft = document.getElementById('cardFilmcraft');
  const cardDavinci = document.getElementById('cardDavinci');
  const cardPremiere = document.getElementById('cardPremiere');
  const cardVideo = document.getElementById('cardVideo');

  if (cardFilmcraft && chkFilmcraft) cardFilmcraft.classList.toggle('is-active', chkFilmcraft.checked);
  if (cardDavinci && chkAutoCuts) cardDavinci.classList.toggle('is-active', chkAutoCuts.checked);
  if (cardPremiere && chkPremiereXml) cardPremiere.classList.toggle('is-active', chkPremiereXml.checked);
  if (cardVideo && chkExportVideo) cardVideo.classList.toggle('is-active', chkExportVideo.checked);

  if (videoQualityContainer) {
    videoQualityContainer.style.display = (chkExportVideo && chkExportVideo.checked) ? 'flex' : 'none';
  }

  updateExportButtonState();
}

function updateExportDirDisplay() {
  const hasFolder = hasValidExportDir();
  if (lblExportDir) {
    if (hasFolder) {
      lblExportDir.textContent = appConfig.export_dir;
      lblExportDir.style.color = 'var(--text-main)';
    } else {
      lblExportDir.textContent = "Select an export folder";
      lblExportDir.style.color = 'var(--text-muted)';
    }
  }

  if (destIcon) {
    destIcon.style.display = 'none';
  }

  if (exportDestBox) {
    exportDestBox.classList.toggle('dest-required', !hasFolder);
  }

  updateExportButtonState();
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
      const isDev = licenseState.status === "dev_unlimited";
      btnLicenseBadge.textContent = isDev ? "PRO (UNLIMITED)" : "PRO ✓";
      btnLicenseBadge.className = "btn-license-badge licensed";
      btnLicenseBadge.title = isDev ? "Dev Testing Mode — All limits disabled" : `Licensed to ${licenseState.email || 'this PC'} (Click to manage)`;
    } else {
      btnLicenseBadge.textContent = "🔒 TRIAL";
      btnLicenseBadge.className = "btn-license-badge trial";
      btnLicenseBadge.title = "Trial Mode (5m / 3 days) — Click to Activate";
    }
  }

  if (lblSettingsLicStatus) {
    lblSettingsLicStatus.textContent = licenseState.is_licensed ? `Lifetime Pro (${licenseState.email || 'Active'})` : "Trial Mode (5m / 3 days)";
    lblSettingsLicStatus.style.color = licenseState.is_licensed ? "var(--accent-green)" : "var(--accent-orange)";
  }

  if (lblLicenseStatusTitle) {
    lblLicenseStatusTitle.textContent = licenseState.is_licensed ? "✓ Lifetime Pro License Active" : "🔒 Trial Mode (5m / 3 days)";
    lblLicenseStatusTitle.style.color = licenseState.is_licensed ? "var(--accent-green)" : "var(--accent-orange)";
  }

  if (lblLicenseHwid) {
    lblLicenseHwid.textContent = `ID: ${licenseState.machine_id || '****'}`;
  }

  if (lblLicenseDesc) {
    if (licenseState.is_licensed) {
      lblLicenseDesc.textContent = `Activated for ${licenseState.email || 'this machine'}. Unlimited lifetime exports unlocked with zero restrictions.`;
    } else {
      lblLicenseDesc.textContent = "Unlicensed copy. Free trial is limited to 5 minutes of speech once per week. Enter a license key to unlock unlimited lifetime cutting across 3 PCs.";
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

async function checkForUpdates(isManual = false) {
  if (isManual && lblUpdateCheckFeedback) {
    lblUpdateCheckFeedback.textContent = "Checking GitHub Releases...";
    lblUpdateCheckFeedback.style.color = "var(--text-muted)";
  }
  try {
    const res = await fetch('/api/check-update');
    const data = await res.json();
    if (data.update_available) {
      if (updateBanner) {
        updateBanner.style.display = 'flex';
      }
      if (lblUpdateVersion) {
        const verTag = data.latest_version ? (data.latest_version.toString().startsWith('v') ? data.latest_version : `v${data.latest_version}`) : 'new version';
        lblUpdateVersion.textContent = verTag;
      }
      if (data.download_url) {
        latestDownloadUrl = data.download_url;
      } else if (data.html_url) {
        latestDownloadUrl = data.html_url;
      }
      if (isManual && lblUpdateCheckFeedback) {
        lblUpdateCheckFeedback.textContent = `⚡ Update ${data.latest_version} available!`;
        lblUpdateCheckFeedback.style.color = "var(--accent-orange)";
      }
    } else {
      if (isManual && lblUpdateCheckFeedback) {
        lblUpdateCheckFeedback.textContent = `✓ You are running the latest version (${data.current_version}).`;
        lblUpdateCheckFeedback.style.color = "var(--accent-green)";
      }
    }
  } catch (err) {
    if (isManual && lblUpdateCheckFeedback) {
      lblUpdateCheckFeedback.textContent = `Could not reach update server: ${err.message}`;
      lblUpdateCheckFeedback.style.color = "var(--accent-red)";
    }
  }
}

async function showTrialModalNotice(msg) {
  try {
    const res = await fetch('/api/trial/status');
    if (res.ok) {
      const data = await res.json();
      if (data.trial_limits_disabled) {
        return; // Do not show trial modal during development
      }
      if (lblTrialCooldownTime && data.cooldown_str) {
        lblTrialCooldownTime.textContent = data.cooldown_str;
      }
      if (lblTrialModalDesc && data.cooldown_str) {
        lblTrialModalDesc.innerHTML = `Your next 5-minute trial will reset automatically in <strong id="lblTrialCooldownTime" style="color: #00e5ff;">${data.cooldown_str}</strong>.`;
      }
    }
  } catch (e) {}
  if (trialModal) trialModal.style.display = 'flex';
}

function showToast(msg, type = "info") {
  const container = document.getElementById('toastContainer');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = 'toast';
  const icon = type === 'success' ? '✓' : (type === 'error' ? '⚠️' : '⚡');
  toast.innerHTML = `<span style="font-size:13px; font-weight:700;">${icon}</span> <span>${msg}</span>`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3200);
}

function closeAllModals() {
  if (settingsModal) settingsModal.style.display = 'none';
  if (licenseModal) licenseModal.style.display = 'none';
  if (trialModal) trialModal.style.display = 'none';
  if (semanticModal) semanticModal.style.display = 'none';
}

function setupEventListeners() {
  // Global Keyboard Shortcuts
  window.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') {
      if (e.key === 'Escape') closeAllModals();
      return;
    }

    if ((e.ctrlKey || e.metaKey) && (e.key === 'o' || e.key === 'O')) {
      e.preventDefault();
      if (btnBrowse) btnBrowse.click();
    } else if ((e.ctrlKey || e.metaKey) && (e.key === 'e' || e.key === 'E' || e.key === 'Enter')) {
      e.preventDefault();
      if (!isAnalyzing && !isExporting) {
        if (!hasValidExportDir()) {
          showToast("Please choose an export destination folder first.", "warning");
          if (btnChangeExportDir) btnChangeExportDir.click();
        } else if (btnMainExport && !btnMainExport.disabled) {
          startSingleExport();
        }
      }
    } else if ((e.ctrlKey || e.metaKey) && (e.key === 'n' || e.key === 'N')) {
      e.preventDefault();
      resetToFileInput();
      showToast("Project reset. Drop or browse a new file.");
    } else if ((e.ctrlKey || e.metaKey) && (e.key === ',' || e.key === 'p' || e.key === 'P')) {
      e.preventDefault();
      if (btnOpenSettings) btnOpenSettings.click();
    } else if (e.key === 'Escape') {
      closeAllModals();
    } else if (e.key === '1') {
      const b = document.getElementById('btnNatural');
      if (b) b.click();
    } else if (e.key === '2') {
      const b = document.getElementById('btnCompact');
      if (b) b.click();
    } else if (e.key === '3') {
      const b = document.getElementById('btnSuper');
      if (b) b.click();
    }
  });

  // Close modals on overlay backdrop click
  [settingsModal, licenseModal, trialModal].forEach(m => {
    if (m) {
      m.addEventListener('click', (e) => {
        if (e.target === m) m.style.display = 'none';
      });
    }
  });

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

  // Click destination box to reveal in Explorer or choose destination
  if (exportDestBox) {
    exportDestBox.addEventListener('click', (e) => {
      if (e.target.closest('.btn-dest-action')) return;
      if (!hasValidExportDir()) {
        if (btnChangeExportDir) btnChangeExportDir.click();
      } else {
        fetch('/api/open-folder', { method: 'POST' });
      }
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
        export_video: chkExportVideo ? chkExportVideo.checked : false,
        filmcraft_export_timeline: chkFilmcraft ? chkFilmcraft.checked : true,
        davinci_export_timeline: chkAutoCuts ? chkAutoCuts.checked : true,
        premiere_export_timeline: chkPremiereXml ? chkPremiereXml.checked : false,
        auto_load_editor: chkAutoLoadEditor ? chkAutoLoadEditor.checked : true,
        auto_check_updates: chkAutoUpdates ? chkAutoUpdates.checked : true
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
        showToast("Preferences saved persistently.", "success");
      }
    });
  }

  // Format selection toggle listeners
  if (chkExportVideo) {
    chkExportVideo.addEventListener('change', updateFormatSelectionCount);
  }
  if (chkFilmcraft) {
    chkFilmcraft.addEventListener('change', updateFormatSelectionCount);
  }
  if (chkAutoCuts) {
    chkAutoCuts.addEventListener('change', updateFormatSelectionCount);
  }
  if (chkPremiereXml) {
    chkPremiereXml.addEventListener('change', updateFormatSelectionCount);
  }
  if (chkAutoLoadEditor) {
    chkAutoLoadEditor.addEventListener('change', async () => {
      try {
        const res = await fetch('/api/config', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ auto_load_editor: chkAutoLoadEditor.checked })
        });
        if (res.ok) {
          appConfig = await res.json();
        }
      } catch (e) {
        console.error("Failed to persist auto_load_editor", e);
      }
    });
  }

  // Software Updates
  if (btnDownloadUpdate) {
    btnDownloadUpdate.addEventListener('click', () => {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.open_url) {
        window.pywebview.api.open_url(latestDownloadUrl);
      } else {
        window.open(latestDownloadUrl, '_blank');
      }
    });
  }
  if (btnDismissUpdate) {
    btnDismissUpdate.addEventListener('click', () => {
      if (updateBanner) updateBanner.style.display = 'none';
    });
  }
  if (btnManualCheckUpdate) {
    btnManualCheckUpdate.addEventListener('click', () => {
      checkForUpdates(true);
    });
  }

  // Trial Cooldown Modal Listeners
  if (btnCloseTrialModal) {
    btnCloseTrialModal.addEventListener('click', () => {
      if (trialModal) trialModal.style.display = 'none';
    });
  }
  if (btnCloseTrialBtn) {
    btnCloseTrialBtn.addEventListener('click', () => {
      if (trialModal) trialModal.style.display = 'none';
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

  // Launch FilmCraft button
  if (btnLaunchFilmcraft) {
    btnLaunchFilmcraft.addEventListener('click', async () => {
      const targetProj = lastExportResult ? (lastExportResult.filmcraft_fcproj || lastExportResult.fcproj_file) : "";
      try {
        if (statusText) statusText.textContent = "Opening project in FilmCraft...";
        let res;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_filmcraft) {
          res = await window.pywebview.api.open_filmcraft(targetProj || "");
        } else {
          const resp = await fetch('/api/filmcraft/open', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ fcproj_path: targetProj || "" })
          });
          res = await resp.json();
        }
        if (res && res.status === 'success') {
          if (statusText) statusText.textContent = `✓ ${res.message || "Project opened in FilmCraft!"}`;
        }
      } catch (e) {
        if (statusText) statusText.textContent = `⚠️ Error: ${e.message}`;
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

  // Video Quality Pills
  if (btnQualityStudio) {
    btnQualityStudio.addEventListener('click', () => setRenderMode('studio'));
  }
  if (btnQualityStream) {
    btnQualityStream.addEventListener('click', () => setRenderMode('stream'));
  }

  // Main Export Button
  btnMainExport.addEventListener('click', () => {
    if (isAnalyzing || isExporting) return;
    if (!hasValidExportDir()) {
      showToast("Please choose an export destination folder first.", "warning");
      if (btnChangeExportDir) btnChangeExportDir.click();
      return;
    }
    if (!btnMainExport.disabled) {
      startSingleExport();
    }
  });

  // AI Speech Pruner & Repetition Cutter Listeners
  if (chkSemanticCut) {
    chkSemanticCut.addEventListener('change', async () => {
      const enabled = chkSemanticCut.checked;
      semanticState.enabled = enabled;
      toggleSemanticDrawer(enabled);
      persistSemanticConfig();

      if (enabled && currentFilePath && semanticState.detected_items.length === 0 && !semanticState.isScanning) {
        await runSemanticScan(false);
      } else if (!enabled && analysisData) {
        if (semanticState.rawKeepRangesBackup) {
          analysisData.keep_ranges = JSON.parse(JSON.stringify(semanticState.rawKeepRangesBackup));
          updateCleanDurationDisplay();
          renderTimelineCuts(analysisData);
        }
      }
    });
  }

  if (chkPruneReps) {
    chkPruneReps.addEventListener('change', () => {
      semanticState.prune_repetitions = chkPruneReps.checked;
      persistSemanticConfig();
      if (semanticState.enabled && currentFilePath) runSemanticScan(false);
    });
  }

  if (chkPruneBadWords) {
    chkPruneBadWords.addEventListener('change', () => {
      semanticState.prune_bad_words = chkPruneBadWords.checked;
      persistSemanticConfig();
      if (semanticState.enabled && currentFilePath) runSemanticScan(false);
    });
  }

  if (chkPruneFillers) {
    chkPruneFillers.addEventListener('change', () => {
      semanticState.prune_custom_fillers = chkPruneFillers.checked;
      persistSemanticConfig();
      if (semanticState.enabled && currentFilePath) runSemanticScan(false);
    });
  }

  if (txtCustomFillers) {
    txtCustomFillers.addEventListener('change', () => {
      semanticState.custom_filler_words = txtCustomFillers.value.trim();
      persistSemanticConfig();
      if (semanticState.enabled && currentFilePath) runSemanticScan(false);
    });
  }

  if (btnOpenSemanticModal) {
    btnOpenSemanticModal.addEventListener('click', async () => {
      if (!currentFilePath) {
        showToast("Please load a video or audio file first.", "warning");
        return;
      }
      if (semanticState.detected_items.length === 0 && !semanticState.isScanning) {
        await runSemanticScan(true);
      } else {
        openSemanticModal();
      }
    });
  }

  if (btnCloseSemanticModal) {
    btnCloseSemanticModal.addEventListener('click', closeSemanticModal);
  }
  if (btnCancelSemanticModal) {
    btnCancelSemanticModal.addEventListener('click', closeSemanticModal);
  }
  if (btnApplySemanticCuts) {
    btnApplySemanticCuts.addEventListener('click', applySemanticCutsFromModal);
  }

  // Filter pills
  [btnFilterAll, btnFilterReps, btnFilterFillers, btnFilterBadWords].forEach(btn => {
    if (!btn) return;
    btn.addEventListener('click', () => {
      [btnFilterAll, btnFilterReps, btnFilterFillers, btnFilterBadWords].forEach(b => {
        if (b) b.classList.remove('active');
      });
      btn.classList.add('active');
      semanticState.activeFilter = btn.dataset.filter;
      renderSemanticList();
    });
  });

  // Batch action buttons
  if (btnSelectAllSemantic) {
    btnSelectAllSemantic.addEventListener('click', () => {
      semanticState.detected_items.forEach(c => {
        if (semanticState.activeFilter === 'all' || c.type === semanticState.activeFilter) {
          c.enabled = true;
        }
      });
      renderSemanticList();
      updateSemanticModalSummary();
    });
  }

  if (btnDeselectAllSemantic) {
    btnDeselectAllSemantic.addEventListener('click', () => {
      semanticState.detected_items.forEach(c => {
        if (semanticState.activeFilter === 'all' || c.type === semanticState.activeFilter) {
          c.enabled = false;
        }
      });
      renderSemanticList();
      updateSemanticModalSummary();
    });
  }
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
  if (btnLaunchFilmcraft) btnLaunchFilmcraft.style.display = 'none';
  if (btnLaunchDaVinci) btnLaunchDaVinci.style.display = 'none';
  if (btnLaunchPremiere) btnLaunchPremiere.style.display = 'none';

  // Reset main action button and status
  updateExportButtonState();
  statusText.textContent = 'Drop video or audio file to start';

  // Reset semantic pruner state
  semanticState.detected_items = [];
  semanticState.summary = null;
  semanticState.rawKeepRangesBackup = null;
  if (lblSemanticFoundBadge) lblSemanticFoundBadge.style.display = 'none';
  if (lblSemanticStatusText) lblSemanticStatusText.textContent = 'Ready to scan';
  if (statPillAi) statPillAi.style.display = 'none';
  if (semanticListContainer) semanticListContainer.innerHTML = '';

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
  updateExportButtonState();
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

  updateExportButtonState();

  // If AI Semantic Pruner is enabled, automatically trigger speech scan
  if (chkSemanticCut && chkSemanticCut.checked && !semanticState.isScanning) {
    runSemanticScan(false);
  }
}

async function scanSilences() {
  if (!currentFilePath) return;

  if (clientAnalysisCache[currentPreset]) {
    applyAnalysisData(clientAnalysisCache[currentPreset]);
    return;
  }

  isAnalyzing = true;
  updateExportButtonState();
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
    setExportButtonState({ disabled: true, icon: '⚠️', label: 'SCAN ERROR', shortcut: null, title: err.message });
  } finally {
    isAnalyzing = false;
    updateExportButtonState();
  }
}

function renderTimelineCuts(data, semanticCuts = null) {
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

  if (data.silences) {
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
  }

  // Draw AI Semantic Cuts on audio lane in vibrant purple
  const cutsToDraw = semanticCuts || (semanticState.enabled ? semanticState.detected_items : null);
  if (cutsToDraw && Array.isArray(cutsToDraw)) {
    cutsToDraw.filter(c => c.enabled !== false).forEach(c => {
      const leftPct = (c.start / total) * 100;
      const widthPct = (c.duration / total) * 100;

      const block = document.createElement('div');
      block.className = 'time-block block-semantic';
      block.style.left = `${leftPct}%`;
      block.style.width = `${Math.max(widthPct, 0.35)}%`;
      block.title = `AI Cut [${c.type.toUpperCase()}]: ${c.label} (${c.start.toFixed(2)}s - ${c.end.toFixed(2)}s)`;
      aFrag.appendChild(block);
    });
  }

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

  if (!hasValidExportDir()) {
    showToast("Please choose an export destination folder first.", "warning");
    if (btnChangeExportDir) btnChangeExportDir.click();
    return;
  }

  let selCount = 0;
  if (chkExportVideo && chkExportVideo.checked) selCount++;
  if (chkFilmcraft && chkFilmcraft.checked) selCount++;
  if (chkAutoCuts && chkAutoCuts.checked) selCount++;
  if (chkPremiereXml && chkPremiereXml.checked) selCount++;
  if (selCount === 0) {
    alert("Please select at least one export format (FilmCraft, DaVinci Resolve, Adobe Premiere, or Cut Video) before exporting.");
    return;
  }

  isExporting = true;
  updateExportButtonState();
  progressContainer.style.display = 'flex';
  successCard.style.display = 'none';

  const exportDestLabel = appConfig.export_dir ? appConfig.export_dir : "selected export folder";
  statusText.textContent = `Rendering clean take (${currentRenderMode === 'studio' ? 'Studio Master' : 'Ultra-Fast'}) to ${exportDestLabel}...`;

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
        export_video: chkExportVideo ? chkExportVideo.checked : false,
        export_filmcraft: chkFilmcraft ? chkFilmcraft.checked : true,
        export_davinci: chkAutoCuts ? chkAutoCuts.checked : true,
        export_premiere: chkPremiereXml ? chkPremiereXml.checked : false,
        video_render_mode: currentRenderMode,
        enable_semantic_cut: chkSemanticCut ? chkSemanticCut.checked : false,
        semantic_cuts: (chkSemanticCut && chkSemanticCut.checked && semanticState.detected_items.length > 0) ? semanticState.detected_items : null
      })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Export trigger failed');

    pollExportProgress();
  } catch (err) {
    statusText.textContent = `Export error: ${err.message}`;
    isExporting = false;
    updateExportButtonState();
    progressContainer.style.display = 'none';
    if (err.message && (err.message.includes("Trial") || err.message.includes("cooldown") || err.message.includes("Weekly") || err.message.includes("limit"))) {
      showTrialModalNotice(err.message);
    }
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
        isExporting = false;
        updateExportButtonState();
        if (job.message && (job.message.includes("Trial") || job.message.includes("cooldown") || job.message.includes("Weekly") || job.message.includes("limit"))) {
          showTrialModalNotice(job.message);
        }
      }
    } catch (e) {
      console.error(e);
    }
  }, 350);
}

function onExportComplete(result) {
  lastExportResult = result;
  isExporting = false;
  updateExportButtonState();
  progressContainer.style.display = 'none';
  successCard.style.display = 'flex';

  statusText.textContent = '✓ Export complete!';
  showToast('Export completed successfully!', 'success');
  const filePath = result.clean_file || result.clean_mp4;
  const fileName = filePath ? filePath.split(/[\\/]/).pop() : null;
  const durMin = result.clean_duration_sec ? (result.clean_duration_sec / 60).toFixed(1) : "0.0";
  
  let detailsHtml = "";
  if (filePath && fileName) {
    detailsHtml += `Saved Video: <strong>${fileName}</strong> (~${durMin} min)<br>Location: <code id="lblExportPath" style="cursor:pointer; text-decoration:underline;" title="Click to reveal in Explorer">${filePath}</code>`;
  } else {
    detailsHtml += `Processed: <strong>${analysisData ? analysisData.file_name : 'Clean Take'}</strong> (~${durMin} min clean speech)`;
  }

  if (result.filmcraft_fcproj || result.fcproj_file) {
    const fcName = (result.filmcraft_fcproj || result.fcproj_file).split(/[\\/]/).pop();
    detailsHtml += `<br>🎬 <strong>FilmCraft:</strong> <code>${fcName}</code>`;
  }
  if (result.resolve_fcpxml) {
    const xmlName = result.resolve_fcpxml.split(/[\\/]/).pop();
    detailsHtml += `<br>🎞️ <strong>DaVinci Resolve:</strong> <code>${xmlName}</code>`;
  }
  if (result.premiere_xml) {
    const pxmlName = result.premiere_xml.split(/[\\/]/).pop();
    detailsHtml += `<br>🎞️ <strong>Adobe Premiere:</strong> <code>${pxmlName}</code>`;
  }

  if (result.is_trial_export) {
    detailsHtml += `<div style="margin-top: 10px; padding: 8px 12px; background: rgba(255, 122, 0, 0.12); border: 1px solid rgba(255, 122, 0, 0.35); border-radius: 6px; font-size: 11px; color: #ff9d3b; line-height: 1.4;">
      🔒 <strong>Free Trial Export:</strong> Output was capped to the first 5 minutes (${result.trial_limit_sec || 300}s) of clean speech. Weekly cooldown active.
      <a href="#" id="linkUnlockTrial" style="color: #fff; text-decoration: underline; font-weight: 700; margin-left: 6px;">Unlock Lifetime Pro ($19)</a>
    </div>`;
  }

  successDetails.innerHTML = detailsHtml;

  const lblExportPath = document.getElementById('lblExportPath');
  if (lblExportPath && filePath) {
    lblExportPath.addEventListener('click', () => {
      fetch('/api/open-file-location', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ file_path: filePath })
      });
    });
  }

  if ((result.filmcraft_fcproj || result.fcproj_file) && btnLaunchFilmcraft) {
    btnLaunchFilmcraft.style.display = 'inline-block';
  } else if (btnLaunchFilmcraft) {
    btnLaunchFilmcraft.style.display = 'none';
  }

  if (result.resolve_fcpxml && btnLaunchDaVinci) {
    btnLaunchDaVinci.style.display = 'inline-block';
  } else if (btnLaunchDaVinci) {
    btnLaunchDaVinci.style.display = 'none';
  }

  if (result.premiere_xml && btnLaunchPremiere) {
    btnLaunchPremiere.style.display = 'inline-block';
  } else if (btnLaunchPremiere) {
    btnLaunchPremiere.style.display = 'none';
  }

  // Automatically load into open editing tool if checkbox is checked
  if (chkAutoLoadEditor && chkAutoLoadEditor.checked) {
    triggerAutoLoad(result);
  }

  if (result.is_trial_export) {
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

async function triggerAutoLoad(result) {
  let targetEditor = 'Open Editor';
  if (badgeEditorStatus && badgeEditorStatus.textContent.includes('DaVinci')) {
    targetEditor = 'DaVinci Resolve';
  } else if (badgeEditorStatus && badgeEditorStatus.textContent.includes('Premiere')) {
    targetEditor = 'Adobe Premiere Pro';
  } else if (result.resolve_fcpxml) {
    targetEditor = 'DaVinci Resolve';
  } else if (result.premiere_xml) {
    targetEditor = 'Adobe Premiere Pro';
  }

  // Show premium blurred loading modal
  if (editorSyncModal) {
    editorSyncModal.classList.remove('fade-out');
    editorSyncModal.style.display = 'flex';
    if (syncSpinner) syncSpinner.style.display = 'block';
    if (syncSuccessCheck) syncSuccessCheck.style.display = 'none';
    if (syncTitle) syncTitle.textContent = `Syncing with ${targetEditor}...`;
    if (syncSubtitle) syncSubtitle.textContent = `Transmitting clean cut timeline & media directly to your active project...`;
    if (syncBadge) {
      syncBadge.textContent = `⚡ Direct ${targetEditor} Bridge`;
      syncBadge.style.color = 'var(--accent-cyan)';
    }
  }

  try {
    const payload = {
      resolve_fcpxml: result.resolve_fcpxml || null,
      premiere_xml: result.premiere_xml || null,
      clean_file: result.clean_file || result.clean_mp4 || null
    };

    if (statusText) statusText.textContent = `Syncing with ${targetEditor}...`;

    let res;
    if (window.pywebview && window.pywebview.api && window.pywebview.api.auto_load_editor) {
      res = await window.pywebview.api.auto_load_editor(payload);
    } else {
      const resp = await fetch('/api/editor/auto-load', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      res = await resp.json();
    }

    if (res && res.status === 'success') {
      const tool = res.tool || targetEditor;
      if (statusText) statusText.textContent = `✓ ${res.message || `Loaded directly into ${tool}!`}`;

      if (editorSyncModal) {
        if (syncSpinner) syncSpinner.style.display = 'none';
        if (syncSuccessCheck) syncSuccessCheck.style.display = 'flex';
        if (syncTitle) syncTitle.textContent = `Loaded into ${tool} Complete!`;
        if (syncSubtitle) {
          syncSubtitle.textContent = res.is_timeline
            ? 'Your clean cut take is now open on Track 1 and ready to edit.'
            : 'Your clean video is loaded and ready in your active project bin.';
        }
        if (syncBadge) {
          syncBadge.textContent = '✓ Sync Complete';
          syncBadge.style.color = 'var(--accent-green)';
        }

        // Keep visible for 1.4s so user clearly validates, then smoothly fade out
        setTimeout(() => {
          editorSyncModal.classList.add('fade-out');
          setTimeout(() => {
            editorSyncModal.style.display = 'none';
          }, 300);
        }, 1400);
      }
    } else if (res && res.status === 'partial') {
      if (statusText) statusText.textContent = `ℹ️ ${res.message}`;
      if (editorSyncModal) {
        if (syncSpinner) syncSpinner.style.display = 'none';
        if (syncTitle) syncTitle.textContent = `${res.tool || targetEditor} Detected`;
        if (syncSubtitle) syncSubtitle.textContent = res.message;
        setTimeout(() => {
          editorSyncModal.classList.add('fade-out');
          setTimeout(() => {
            editorSyncModal.style.display = 'none';
          }, 300);
        }, 2200);
      }
    } else if (res && res.status === 'no_editor_open') {
      if (statusText) statusText.textContent = `✓ Export complete! (No open editor detected — ready in destination)`;
      if (editorSyncModal) {
        editorSyncModal.style.display = 'none';
      }
    } else {
      if (editorSyncModal) {
        editorSyncModal.style.display = 'none';
      }
    }
  } catch (err) {
    console.error("Auto-load trigger error:", err);
    if (editorSyncModal) {
      editorSyncModal.style.display = 'none';
    }
  }
}

// Allow user to click outside to dismiss sync modal if needed
if (editorSyncModal) {
  editorSyncModal.addEventListener('click', (e) => {
    if (e.target === editorSyncModal) {
      editorSyncModal.style.display = 'none';
    }
  });
}

// ==========================================================================
// AI Speech Pruner & Repetition Cutter Helpers
// ==========================================================================

function toggleSemanticDrawer(enabled) {
  if (semanticOptionsDrawer) semanticOptionsDrawer.style.display = enabled ? 'flex' : 'none';
  if (cardSemantic) cardSemantic.classList.toggle('is-active', enabled);
  if (legendSemantic) legendSemantic.style.display = enabled ? 'inline-flex' : 'none';
  if (statPillAi) statPillAi.style.display = enabled ? 'flex' : 'none';
}

async function persistSemanticConfig() {
  try {
    await fetch('/api/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        enable_semantic_cut: chkSemanticCut ? chkSemanticCut.checked : false,
        prune_repetitions: chkPruneReps ? chkPruneReps.checked : true,
        prune_custom_fillers: chkPruneFillers ? chkPruneFillers.checked : true,
        custom_filler_words: txtCustomFillers ? txtCustomFillers.value.trim() : "so, um, uh, like, you know",
        prune_bad_words: chkPruneBadWords ? chkPruneBadWords.checked : true
      })
    });
  } catch (e) {
    console.error("Failed to persist semantic config:", e);
  }
}

async function runSemanticScan(autoOpenModal = false) {
  if (!currentFilePath || semanticState.isScanning) return;
  semanticState.isScanning = true;
  if (lblSemanticStatusText) lblSemanticStatusText.textContent = "Scanning speech & stumbles (AI)...";
  if (lblSemanticFoundBadge) lblSemanticFoundBadge.style.display = 'none';

  if (autoOpenModal) {
    openSemanticModal();
    if (semanticListContainer) {
      semanticListContainer.innerHTML = `
        <div class="semantic-empty-state">
          <div class="sync-spinner" style="width: 28px; height: 28px; border-width: 3px;"></div>
          <p>Running high-speed speech analysis for repeated takes, custom filler words ('so'), and profanities...</p>
        </div>`;
    }
  }

  try {
    const res = await fetch('/api/semantic/scan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        file_path: currentFilePath,
        prune_repetitions: chkPruneReps ? chkPruneReps.checked : true,
        prune_custom_fillers: chkPruneFillers ? chkPruneFillers.checked : true,
        custom_filler_words: txtCustomFillers ? txtCustomFillers.value.trim() : "so, um, uh, like, you know",
        prune_bad_words: chkPruneBadWords ? chkPruneBadWords.checked : true,
        custom_bad_words: ""
      })
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Scan failed');

    semanticState.detected_items = data.detected_items || [];
    semanticState.summary = data.summary || {};

    const count = semanticState.detected_items.length;
    if (lblSemanticFoundBadge) {
      lblSemanticFoundBadge.textContent = count;
      lblSemanticFoundBadge.style.display = count > 0 ? 'inline-block' : 'none';
    }
    if (lblSemanticStatusText) {
      lblSemanticStatusText.textContent = count > 0 
        ? `${count} cuts found (${data.summary.total_ai_cuts_sec}s pruned)`
        : "Speech clean (no repetitions found)";
    }

    // Update filter counts
    if (lblFilterCountAll) lblFilterCountAll.textContent = count;
    if (lblFilterCountReps) lblFilterCountReps.textContent = data.summary.repetitions_count || 0;
    if (lblFilterCountFillers) lblFilterCountFillers.textContent = data.summary.fillers_count || 0;
    if (lblFilterCountBadWords) lblFilterCountBadWords.textContent = data.summary.bad_words_count || 0;

    // Apply preview on timeline
    if (analysisData && analysisData.keep_ranges) {
      await updateTimelinePreviewWithSemantic();
    }

    if (autoOpenModal || (semanticModal && semanticModal.style.display === 'flex')) {
      renderSemanticList();
      updateSemanticModalSummary();
    }
  } catch (err) {
    if (lblSemanticStatusText) lblSemanticStatusText.textContent = `AI scan error: ${err.message}`;
    if (semanticListContainer) {
      semanticListContainer.innerHTML = `<div class="semantic-empty-state"><p style="color:#ef4444;">Speech scan failed: ${err.message}</p></div>`;
    }
  } finally {
    semanticState.isScanning = false;
  }
}

function openSemanticModal() {
  if (semanticModal) {
    semanticModal.style.display = 'flex';
    renderSemanticList();
    updateSemanticModalSummary();
  }
}

function closeSemanticModal() {
  if (semanticModal) semanticModal.style.display = 'none';
}

function renderSemanticList() {
  if (!semanticListContainer) return;
  const filter = semanticState.activeFilter;
  const items = semanticState.detected_items.filter(item => filter === 'all' || item.type === filter);

  if (items.length === 0) {
    semanticListContainer.innerHTML = `
      <div class="semantic-empty-state">
        <p>No ${filter === 'all' ? 'repetitions or words' : filter} detected in this recording.</p>
      </div>`;
    return;
  }

  const frag = document.createDocumentFragment();
  items.forEach(item => {
    const row = document.createElement('div');
    row.className = `semantic-item-row ${item.enabled === false ? 'is-disabled' : ''}`;

    const tagClass = item.type === 'repetition' ? 'semantic-tag-repetition' 
                   : (item.type === 'filler' ? 'semantic-tag-filler' : 'semantic-tag-badword');

    const tagLabel = item.type === 'repetition' ? 'REPEATED TAKE'
                   : (item.type === 'filler' ? (item.target_word ? `FILLER: "${item.target_word.toUpperCase()}"` : 'FILLER WORD') : 'BAD WORD');

    let textHtml = '';
    if (item.type === 'repetition') {
      textHtml = `<span class="semantic-stumble-text">"${item.stumble_text}"</span> ➔ <span class="semantic-kept-text">"${item.kept_text}"</span>`;
    } else {
      const escaped = (item.text || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      const highlighted = escaped.replace(/\[(.*?)\]/g, '<span class="semantic-word-highlight">[$1]</span>');
      textHtml = highlighted;
    }

    row.innerHTML = `
      <input type="checkbox" class="semantic-item-checkbox" data-id="${item.id}" ${item.enabled !== false ? 'checked' : ''}>
      <div class="semantic-item-content">
        <div class="semantic-item-header">
          <span class="semantic-tag ${tagClass}">${tagLabel}</span>
          <span class="semantic-time">${formatMinutes(item.start)} - ${formatMinutes(item.end)} (${item.duration.toFixed(2)}s)</span>
        </div>
        <div class="semantic-text">${textHtml}</div>
      </div>
    `;

    const chk = row.querySelector('.semantic-item-checkbox');
    chk.addEventListener('change', () => {
      item.enabled = chk.checked;
      row.classList.toggle('is-disabled', !chk.checked);
      updateSemanticModalSummary();
    });

    frag.appendChild(row);
  });

  semanticListContainer.replaceChildren(frag);
}

function updateSemanticModalSummary() {
  if (!lblSemanticSelectionSummary) return;
  const enabledItems = semanticState.detected_items.filter(c => c.enabled !== false);
  const totalSec = enabledItems.reduce((acc, c) => acc + c.duration, 0);
  lblSemanticSelectionSummary.textContent = `${enabledItems.length} of ${semanticState.detected_items.length} cuts selected · ${totalSec.toFixed(1)}s will be excised`;
}

async function updateTimelinePreviewWithSemantic() {
  if (!analysisData) return;
  if (!semanticState.rawKeepRangesBackup && analysisData.keep_ranges) {
    semanticState.rawKeepRangesBackup = JSON.parse(JSON.stringify(analysisData.keep_ranges));
  }

  const activeCuts = semanticState.detected_items.filter(c => c.enabled !== false);
  if (activeCuts.length === 0) {
    if (semanticState.rawKeepRangesBackup) {
      analysisData.keep_ranges = JSON.parse(JSON.stringify(semanticState.rawKeepRangesBackup));
    }
    renderTimelineCuts(analysisData, null);
    updateCleanDurationDisplay();
    return;
  }

  try {
    const res = await fetch('/api/semantic/preview-ranges', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        keep_ranges: semanticState.rawKeepRangesBackup || analysisData.keep_ranges,
        semantic_cuts: activeCuts
      })
    });
    if (res.ok) {
      const data = await res.json();
      analysisData.keep_ranges = data.keep_ranges;
      updateCleanDurationDisplay(data.refined_duration, data.ai_time_saved_sec, activeCuts.length);
      renderTimelineCuts(analysisData, activeCuts);
    }
  } catch (e) {
    console.error("Failed to update timeline preview:", e);
  }
}

function updateCleanDurationDisplay(refinedDur = null, aiCutSec = 0, cutCount = 0) {
  if (!analysisData) return;
  const cleanSec = refinedDur !== null ? refinedDur : sumKeepDur(analysisData.keep_ranges);
  if (lblCleanDur) {
    lblCleanDur.textContent = `${formatMinutes(cleanSec)} (${cleanSec.toFixed(1)}s)`;
  }
  if (statPillAi && lblSemanticStatVal) {
    if (cutCount > 0) {
      statPillAi.style.display = 'flex';
      lblSemanticStatVal.textContent = `${cutCount} cuts (${aiCutSec.toFixed(1)}s)`;
    } else {
      statPillAi.style.display = 'none';
    }
  }
}

function sumKeepDur(ranges) {
  return ranges ? ranges.reduce((acc, k) => acc + (k.duration || 0), 0) : 0;
}

async function applySemanticCutsFromModal() {
  closeSemanticModal();
  await updateTimelinePreviewWithSemantic();
  showToast(`Applied ${semanticState.detected_items.filter(c => c.enabled !== false).length} speech cuts to timeline.`, "success");
}

let isCheckingEditors = false;
async function checkOpenEditors() {
  if (!badgeEditorStatus || isCheckingEditors) return;
  isCheckingEditors = true;
  try {
    let res;
    if (window.pywebview && window.pywebview.api && window.pywebview.api.detect_editors) {
      res = await window.pywebview.api.detect_editors();
    } else {
      const resp = await fetch('/api/editor/detect');
      res = await resp.json();
    }
    if (res && res.editors && res.editors.length > 0) {
      const names = res.editors.map(e => e.name).join(', ');
      badgeEditorStatus.innerHTML = `<span class="editor-dot"></span><span>${res.editors[0].name} Open</span>`;
      badgeEditorStatus.title = `Detected: ${names}. Cuts will automatically load directly!`;
      badgeEditorStatus.style.display = 'inline-flex';
    } else {
      badgeEditorStatus.style.display = 'none';
    }
  } catch (e) {
    // Silent
  } finally {
    isCheckingEditors = false;
  }
}

// Check editor status periodically without focus spam
setInterval(checkOpenEditors, 8000);


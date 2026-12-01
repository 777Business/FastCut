// FastCut Promotional Website Interactive Logic (app.js)

document.addEventListener('DOMContentLoaded', () => {
  setupInteractiveDemo();
  setupFaqAccordion();
  setupRecoverModal();
});

// Interactive Demo Simulation Data
const DEMO_PRESETS = {
  natural: {
    origDur: "14:20",
    silences: "24 pauses",
    cleanDur: "11:15",
    savedPct: "3m 05s (21.5%)",
    density: "25% Density",
    slices: [
      { start: 0, dur: 18, type: 'kept' },
      { start: 18, dur: 4, type: 'cut' },
      { start: 22, dur: 22, type: 'kept' },
      { start: 44, dur: 5, type: 'cut' },
      { start: 49, dur: 16, type: 'kept' },
      { start: 65, dur: 6, type: 'cut' },
      { start: 71, dur: 29, type: 'kept' }
    ]
  },
  compact: {
    origDur: "14:20",
    silences: "38 pauses",
    cleanDur: "09:44",
    savedPct: "4m 36s (32.1%)",
    density: "50% Density",
    slices: [
      { start: 0, dur: 14, type: 'kept' },
      { start: 14, dur: 7, type: 'cut' },
      { start: 21, dur: 18, type: 'kept' },
      { start: 39, dur: 8, type: 'cut' },
      { start: 47, dur: 12, type: 'kept' },
      { start: 59, dur: 9, type: 'cut' },
      { start: 68, dur: 21, type: 'kept' },
      { start: 89, dur: 11, type: 'cut' }
    ]
  },
  super: {
    origDur: "14:20",
    silences: "52 pauses",
    cleanDur: "07:50",
    savedPct: "6m 30s (45.3%)",
    density: "100% Density",
    slices: [
      { start: 0, dur: 10, type: 'kept' },
      { start: 10, dur: 10, type: 'cut' },
      { start: 20, dur: 13, type: 'kept' },
      { start: 33, dur: 12, type: 'cut' },
      { start: 45, dur: 9, type: 'kept' },
      { start: 54, dur: 14, type: 'cut' },
      { start: 68, dur: 15, type: 'kept' },
      { start: 83, dur: 17, type: 'cut' }
    ]
  }
};

function setupInteractiveDemo() {
  const btnPresetNatural = document.getElementById('btnPresetNatural');
  const btnPresetCompact = document.getElementById('btnPresetCompact');
  const btnPresetSuper = document.getElementById('btnPresetSuper');
  const demoPresetPct = document.getElementById('demoPresetPct');
  const demoOrigDur = document.getElementById('demoOrigDur');
  const demoSilenceCount = document.getElementById('demoSilenceCount');
  const demoCleanDur = document.getElementById('demoCleanDur');
  const demoSavedPct = document.getElementById('demoSavedPct');
  const demoTimelineV1 = document.getElementById('demoTimelineV1');
  const demoTimelineA1 = document.getElementById('demoTimelineA1');
  const btnDemoExport = document.getElementById('btnDemoExport');

  const demoBtnStudio = document.getElementById('demoBtnStudio');
  const demoBtnStream = document.getElementById('demoBtnStream');
  const demoQualityAdvisory = document.getElementById('demoQualityAdvisory');
  let currentDemoEngine = 'studio';

  const presetButtons = [btnPresetNatural, btnPresetCompact, btnPresetSuper];

  function applyPreset(presetKey) {
    const data = DEMO_PRESETS[presetKey];
    if (!data) return;

    presetButtons.forEach(btn => {
      if (btn) btn.classList.toggle('active', btn.dataset.preset === presetKey);
    });

    if (demoPresetPct) demoPresetPct.textContent = data.density;
    if (demoOrigDur) demoOrigDur.textContent = data.origDur;
    if (demoSilenceCount) demoSilenceCount.textContent = data.silences;
    if (demoCleanDur) demoCleanDur.textContent = data.cleanDur;
    if (demoSavedPct) demoSavedPct.textContent = data.savedPct;

    // Render V1 Track (Video Kept Blocks)
    if (demoTimelineV1) {
      demoTimelineV1.innerHTML = '';
      data.slices.filter(s => s.type === 'kept').forEach(s => {
        const el = document.createElement('div');
        el.className = 'slice-video';
        el.style.left = `${s.start}%`;
        el.style.width = `${s.dur}%`;
        el.title = `V1 Video Take (${s.dur}%)`;
        demoTimelineV1.appendChild(el);
      });
    }

    // Render A1 Track (Audio Kept + Cut Dead Air)
    if (demoTimelineA1) {
      demoTimelineA1.innerHTML = '';
      data.slices.forEach(s => {
        const el = document.createElement('div');
        el.className = s.type === 'kept' ? 'slice-audio-kept' : 'slice-audio-cut';
        el.style.left = `${s.start}%`;
        el.style.width = `${s.dur}%`;
        el.title = s.type === 'kept' ? `A1 Kept Speech (${s.dur}%)` : `Trimmed Pause (${s.dur}%)`;
        demoTimelineA1.appendChild(el);
      });
    }
  }

  // Quality Pill Toggles
  if (demoBtnStudio && demoBtnStream) {
    demoBtnStudio.addEventListener('click', () => {
      currentDemoEngine = 'studio';
      demoBtnStudio.classList.add('active');
      demoBtnStream.classList.remove('active');
      if (demoQualityAdvisory) {
        demoQualityAdvisory.innerHTML = '<span class="advisory-icon">💡</span><span class="advisory-txt"><strong>Studio Master Quality:</strong> Pristine, frame-accurate motion (zero blur or tearing). Re-encoding takes a few extra seconds.</span>';
      }
    });

    demoBtnStream.addEventListener('click', () => {
      currentDemoEngine = 'stream';
      demoBtnStream.classList.add('active');
      demoBtnStudio.classList.remove('active');
      if (demoQualityAdvisory) {
        demoQualityAdvisory.innerHTML = '<span class="advisory-icon">⚡</span><span class="advisory-txt"><strong>Ultra-Fast Stream Copy:</strong> Slices in ~1.2s without re-encoding. <em>Notice:</em> Non-keyframe motion may have slight compression blur.</span>';
      }
    });
  }

  // Initial load
  applyPreset('compact');

  presetButtons.forEach(btn => {
    if (btn) {
      btn.addEventListener('click', () => {
        applyPreset(btn.dataset.preset);
      });
    }
  });

  // Export button animation
  if (btnDemoExport) {
    btnDemoExport.addEventListener('click', () => {
      btnDemoExport.disabled = true;
      const isStudio = currentDemoEngine === 'studio';
      btnDemoExport.innerHTML = `<span>⏳ ${isStudio ? 'Studio Master Rendering (CRF 17)...' : 'Lossless Stream Copying...'}</span><small>${isStudio ? '100% sharp frame-accurate motion' : 'Instant 1-second splice'}</small>`;

      setTimeout(() => {
        btnDemoExport.innerHTML = `<span>✓ Complete in ${isStudio ? '3.8s' : '1.1s'}!</span><small>Loaded to DaVinci Resolve &amp; Clean MP4 Ready</small>`;
        btnDemoExport.style.background = '#00c853';
        setTimeout(() => {
          btnDemoExport.innerHTML = '<span>✂️ EXPORT CLEAN TAKE</span><small>Ctrl + E • ' + (isStudio ? 'Studio Master' : 'Ultra-Fast') + '</small>';
          btnDemoExport.style.background = '';
          btnDemoExport.disabled = false;
        }, 3200);
      }, isStudio ? 1800 : 1100);
    });
  }
}

function setupFaqAccordion() {
  const faqItems = document.querySelectorAll('.faq-item');
  faqItems.forEach(item => {
    const btn = item.querySelector('.faq-question');
    btn.addEventListener('click', () => {
      const isOpen = item.classList.contains('open');
      faqItems.forEach(i => i.classList.remove('open'));
      if (!isOpen) {
        item.classList.add('open');
      }
    });
  });
}

function setupRecoverModal() {
  const btnOpen = document.getElementById('btnOpenRecover');
  const btnClose = document.getElementById('btnCloseRecover');
  const modal = document.getElementById('recoverModal');
  const form = document.getElementById('recoverForm');
  const txtEmail = document.getElementById('txtRecoverEmail');
  const feedback = document.getElementById('recoverFeedback');
  const btnSubmit = document.getElementById('btnSubmitRecover');

  if (!btnOpen || !modal) return;

  btnOpen.addEventListener('click', () => {
    modal.style.display = 'flex';
    if (feedback) feedback.style.display = 'none';
    if (txtEmail) txtEmail.focus();
  });

  btnClose.addEventListener('click', () => {
    modal.style.display = 'none';
  });

  modal.addEventListener('click', (e) => {
    if (e.target === modal) modal.style.display = 'none';
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = txtEmail.value.trim();
    if (!email) return;

    btnSubmit.disabled = true;
    btnSubmit.textContent = 'Checking...';
    feedback.style.display = 'none';

    try {
      const res = await fetch('/api/license/recover', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email })
      });

      const data = await res.json();
      feedback.style.display = 'block';

      if (res.ok) {
        feedback.style.background = 'rgba(0, 229, 255, 0.1)';
        feedback.style.border = '1px solid #00e5ff';
        feedback.style.color = '#00e5ff';
        feedback.textContent = '✓ ' + (data.message || 'License key sent! Check your inbox.');
        txtEmail.value = '';
      } else {
        feedback.style.background = 'rgba(255, 82, 82, 0.1)';
        feedback.style.border = '1px solid #ff5252';
        feedback.style.color = '#ff5252';
        feedback.textContent = '⚠ ' + (data.error || 'No purchase found for this email.');
      }
    } catch (err) {
      feedback.style.display = 'block';
      feedback.style.background = 'rgba(255, 82, 82, 0.1)';
      feedback.style.border = '1px solid #ff5252';
      feedback.style.color = '#ff5252';
      feedback.textContent = 'Connection error. Please try again later.';
    } finally {
      btnSubmit.disabled = false;
      btnSubmit.textContent = 'Resend License Key';
    }
  });
}

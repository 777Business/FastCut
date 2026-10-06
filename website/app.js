// FastCut Promotional Website Interactive Logic (app.js)

document.addEventListener('DOMContentLoaded', () => {
  setupInteractiveDemo();
  setupFaqAccordion();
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
  const demoTimelineStrip = document.getElementById('demoTimelineStrip');
  const btnDemoExport = document.getElementById('btnDemoExport');

  const presetButtons = [btnPresetNatural, btnPresetCompact, btnPresetSuper];

  function applyPreset(presetKey) {
    const data = DEMO_PRESETS[presetKey];
    if (!data) return;

    presetButtons.forEach(btn => {
      btn.classList.toggle('active', btn.dataset.preset === presetKey);
    });

    demoPresetPct.textContent = data.density;
    demoOrigDur.textContent = data.origDur;
    demoSilenceCount.textContent = data.silences;
    demoCleanDur.textContent = data.cleanDur;
    demoSavedPct.textContent = data.savedPct;

    // Render timeline strip
    demoTimelineStrip.innerHTML = '';
    data.slices.forEach(s => {
      const el = document.createElement('div');
      el.className = `time-slice ${s.type === 'kept' ? 'slice-kept' : 'slice-cut'}`;
      el.style.left = `${s.start}%`;
      el.style.width = `${s.dur}%`;
      el.title = `${s.type === 'kept' ? 'Kept Speech' : 'Cut Silence'}`;
      demoTimelineStrip.appendChild(el);
    });
  }

  // Initial load
  applyPreset('compact');

  presetButtons.forEach(btn => {
    btn.addEventListener('click', () => {
      applyPreset(btn.dataset.preset);
    });
  });

  // Export button animation
  if (btnDemoExport) {
    btnDemoExport.addEventListener('click', () => {
      btnDemoExport.disabled = true;
      btnDemoExport.innerHTML = '<span>⏳ Lossless Stream Slicing...</span><small>Scanning 16kHz mono audio</small>';
      setTimeout(() => {
        btnDemoExport.innerHTML = '<span>✓ Complete in 1.1s!</span><small>Clean MP4 & DaVinci FCPXML ready</small>';
        btnDemoExport.style.background = '#00c853';
        setTimeout(() => {
          btnDemoExport.innerHTML = '<span>✂️ EXPORT CLEAN TAKE</span><small>Render speed: ~1.2s</small>';
          btnDemoExport.style.background = '';
          btnDemoExport.disabled = false;
        }, 3000);
      }, 1200);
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

import crypto from 'crypto';

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL;
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN;
const RESEND_API_KEY = process.env.RESEND_API_KEY;

export async function redisGet(key) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) {
    throw new Error('UPSTASH_REDIS_REST_URL or UPSTASH_REDIS_REST_TOKEN not configured.');
  }

  const res = await fetch(`${UPSTASH_URL}/get/${encodeURIComponent(key)}`, {
    headers: {
      Authorization: `Bearer ${UPSTASH_TOKEN}`
    }
  });

  if (!res.ok) {
    throw new Error(`Upstash Redis GET failed: ${res.statusText}`);
  }

  const data = await res.json();
  if (!data.result) return null;

  try {
    return JSON.parse(data.result);
  } catch {
    return data.result;
  }
}

export async function redisSet(key, value) {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) {
    throw new Error('UPSTASH_REDIS_REST_URL or UPSTASH_REDIS_REST_TOKEN not configured.');
  }

  const stringVal = typeof value === 'object' ? JSON.stringify(value) : String(value);

  const res = await fetch(`${UPSTASH_URL}/set/${encodeURIComponent(key)}`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${UPSTASH_TOKEN}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify(stringVal)
  });

  if (!res.ok) {
    throw new Error(`Upstash Redis SET failed: ${res.statusText}`);
  }

  return await res.json();
}

export function generateLicenseKey() {
  const bytes = crypto.randomBytes(8).toString('hex').toUpperCase();
  // Format as FCPRO-XXXX-XXXX-XXXX-XXXX
  return `FCPRO-${bytes.slice(0, 4)}-${bytes.slice(4, 8)}-${bytes.slice(8, 12)}-${bytes.slice(12, 16)}`;
}

export async function sendLicenseEmail(toEmail, customerName, licenseKey) {
  if (!RESEND_API_KEY) {
    console.warn('RESEND_API_KEY is not set. Skipping email delivery.');
    return { success: false, reason: 'Missing RESEND_API_KEY' };
  }

  const cleanName = customerName || 'Creator';
  const downloadUrl = 'https://github.com/777Business/FastCut-Releases/releases/download/v1.0.0/FastCut_Setup_v1.0.0.exe';

  const html = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #0b0c10; color: #e0e5ed; margin: 0; padding: 24px; }
    .container { max-width: 580px; margin: 0 auto; background-color: #141720; border: 1px solid #252b3b; border-radius: 12px; overflow: hidden; }
    .header { background: linear-gradient(135deg, #1b2030, #0f121a); padding: 32px 28px; text-align: center; border-bottom: 1px solid #252b3b; }
    .logo-badge { display: inline-block; background: rgba(255, 122, 0, 0.12); border: 1px solid rgba(255, 122, 0, 0.3); color: #ff7a00; font-weight: 700; font-size: 13px; padding: 4px 12px; border-radius: 20px; letter-spacing: 0.5px; margin-bottom: 12px; }
    h1 { margin: 0; color: #ffffff; font-size: 24px; font-weight: 700; }
    .content { padding: 32px 28px; line-height: 1.6; font-size: 15px; color: #b8c0d0; }
    .key-box { background: #0c0e14; border: 2px dashed #ff7a00; border-radius: 8px; padding: 20px; text-align: center; margin: 24px 0; }
    .key-label { font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #8b92a0; margin-bottom: 8px; font-weight: 600; }
    .key-code { font-family: 'JetBrains Mono', 'Courier New', Courier, monospace; font-size: 22px; font-weight: 800; color: #00e5ff; letter-spacing: 2px; }
    .specs-grid { background: #191e2b; border-radius: 8px; padding: 16px 20px; margin: 24px 0; font-size: 13px; }
    .spec-row { display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid #252b3b; }
    .spec-row:last-child { border-bottom: none; }
    .spec-title { color: #8b92a0; }
    .spec-val { color: #ffffff; font-weight: 600; }
    .btn-download { display: block; background: linear-gradient(135deg, #ff7a00, #ff9500); color: #ffffff !important; text-decoration: none; font-weight: 700; font-size: 15px; text-align: center; padding: 14px 24px; border-radius: 8px; margin: 28px 0 16px; box-shadow: 0 4px 16px rgba(255, 122, 0, 0.3); }
    .steps { margin: 24px 0; padding-left: 20px; }
    .steps li { margin-bottom: 10px; }
    .footer { padding: 20px 28px; background: #0c0e14; text-align: center; font-size: 12px; color: #626a7a; border-top: 1px solid #1f2535; }
    .footer a { color: #8b92a0; text-decoration: underline; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div class="logo-badge">⚡ FASTCUT PRO</div>
      <h1>Your Lifetime License Key</h1>
    </div>
    <div class="content">
      <p>Hi <strong>${cleanName}</strong>,</p>
      <p>Thank you for supporting FastCut Pro! Your lifetime commercial license is ready. Below is your official license key:</p>

      <div class="key-box">
        <div class="key-label">Lifetime License Key</div>
        <div class="key-code">${licenseKey}</div>
      </div>

      <div class="specs-grid">
        <div class="spec-row">
          <span class="spec-title">Allowed Seats:</span>
          <span class="spec-val">Up to 3 of your own PCs</span>
        </div>
        <div class="spec-row">
          <span class="spec-title">Duration:</span>
          <span class="spec-val">Lifetime Access (No Subscriptions)</span>
        </div>
        <div class="spec-row">
          <span class="spec-title">Offline Guarantee:</span>
          <span class="spec-val">100% Local Processing &amp; Privacy</span>
        </div>
        <div class="spec-row">
          <span class="spec-title">Future Updates:</span>
          <span class="spec-val">Included (including Mac/Linux roadmap)</span>
        </div>
      </div>

      <a href="${downloadUrl}" class="btn-download">Download FastCut Pro for Windows (.exe)</a>

      <h3 style="color: #ffffff; font-size: 15px; margin-top: 24px;">How to Activate:</h3>
      <ol class="steps">
        <li>Install and launch <strong>FastCut Pro</strong> on your PC.</li>
        <li>Click <strong>"Manage License"</strong> (or the trial banner).</li>
        <li>Paste your key: <code style="color: #00e5ff; background: #0c0e14; padding: 2px 6px; border-radius: 4px;">${licenseKey}</code></li>
        <li>Click <strong>Activate</strong>. FastCut Pro locks in offline lifetime mode immediately!</li>
      </ol>

      <p style="font-size: 13px; color: #8b92a0; margin-top: 24px;">
        Need to use FastCut Pro on your second computer or laptop? Simply paste this exact same key on up to 3 of your machines.
      </p>
    </div>
    <div class="footer">
      FastCut Pro • Lossless Container-Level Video Silence Cutter<br>
      Need assistance? Reply directly to this email or visit <a href="https://buymeacoffee.com/vassity">FastCut Support</a>.
    </div>
  </div>
</body>
</html>
  `;

  try {
    const res = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${RESEND_API_KEY}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        from: 'FastCut Pro <onboarding@resend.dev>',
        to: [toEmail],
        subject: 'Your FastCut Pro Lifetime License Key ⚡',
        html: html
      })
    });

    const data = await res.json();
    return { success: res.ok, data };
  } catch (err) {
    console.error('Error sending Resend email:', err);
    return { success: false, error: err.message };
  }
}

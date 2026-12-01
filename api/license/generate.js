import { redisSet, generateLicenseKey, sendLicenseEmail } from '../lib/db.js';

export default async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'POST,OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization');

  if (req.method === 'OPTIONS') {
    return res.status(200).end();
  }

  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed. Use POST.' });
  }

  try {
    const { email, name, max_devices, admin_secret } = req.body || {};

    const configuredSecret = process.env.ADMIN_SECRET;
    if (!configuredSecret || !admin_secret || admin_secret !== configuredSecret) {
      return res.status(401).json({ error: 'Unauthorized: Invalid admin secret.' });
    }

    if (!email || typeof email !== 'string') {
      return res.status(400).json({ error: 'Recipient email is required.' });
    }

    const cleanEmail = email.trim().toLowerCase();
    const cleanName = name || 'FastCut VIP';
    const seats = parseInt(max_devices, 10) || 3;

    const licenseKey = generateLicenseKey();

    const licenseData = {
      key: licenseKey,
      email: cleanEmail,
      name: cleanName,
      max_devices: seats,
      devices: [],
      status: 'active',
      source: 'admin_manual',
      created_at: new Date().toISOString()
    };

    await redisSet(`license:${licenseKey}`, licenseData);
    await redisSet(`email:${cleanEmail}`, licenseKey);

    let emailSent = false;
    if (process.env.RESEND_API_KEY) {
      const emailRes = await sendLicenseEmail(cleanEmail, cleanName, licenseKey);
      emailSent = emailRes.success;
    }

    return res.status(200).json({
      success: true,
      message: 'License key created successfully.',
      key: licenseKey,
      email: cleanEmail,
      max_devices: seats,
      email_sent: emailSent
    });

  } catch (error) {
    console.error('Admin generate error:', error);
    return res.status(500).json({ error: 'Generation failed: ' + error.message });
  }
}

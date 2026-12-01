import { redisGet, sendLicenseEmail } from '../lib/db.js';

export default async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET,POST,OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

  if (req.method === 'OPTIONS') {
    return res.status(200).end();
  }

  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed. Use POST.' });
  }

  try {
    const { email } = req.body || {};
    if (!email || typeof email !== 'string') {
      return res.status(400).json({ error: 'Please enter a valid email address.' });
    }

    const cleanEmail = email.trim().toLowerCase();

    const licenseKey = await redisGet(`email:${cleanEmail}`);
    if (!licenseKey) {
      return res.status(404).json({
        error: 'No active license found for this email. Please check your Buy Me a Coffee receipt or contact support.'
      });
    }

    const license = await redisGet(`license:${licenseKey}`);
    const customerName = license?.name || 'FastCut Creator';

    const emailRes = await sendLicenseEmail(cleanEmail, customerName, licenseKey);

    return res.status(200).json({
      success: true,
      message: 'Your license key has been resent to your email address.',
      email_sent: emailRes.success
    });

  } catch (error) {
    console.error('Recover license error:', error);
    return res.status(500).json({ error: 'License recovery error: ' + error.message });
  }
}

import { redisGet, redisSet } from '../lib/db.js';

export default async function handler(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'POST,OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

  if (req.method === 'OPTIONS') {
    return res.status(200).end();
  }

  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed. Use POST.' });
  }

  try {
    const { license_key, hwid } = req.body || {};

    if (!license_key || !hwid) {
      return res.status(400).json({ error: 'License key and HWID are required.' });
    }

    const cleanKey = license_key.trim().toUpperCase();
    const cleanHwid = hwid.trim().toUpperCase();

    const license = await redisGet(`license:${cleanKey}`);
    if (!license) {
      return res.status(404).json({ error: 'License key not found.' });
    }

    const devices = Array.isArray(license.devices) ? license.devices : [];
    const idx = devices.indexOf(cleanHwid);

    if (idx !== -1) {
      devices.splice(idx, 1);
      license.devices = devices;
      await redisSet(`license:${cleanKey}`, license);

      return res.status(200).json({
        success: true,
        message: `Machine successfully deactivated. Active seats remaining: ${devices.length} of ${license.max_devices || 3}.`
      });
    }

    return res.status(200).json({
      success: true,
      message: 'This machine was not actively registered on this license.'
    });

  } catch (error) {
    console.error('Deactivate error:', error);
    return res.status(500).json({ error: 'Failed to deactivate machine: ' + error.message });
  }
}

import { redisGet, redisSet } from '../lib/db.js';

export default async function handler(req, res) {
  // Set CORS headers
  res.setHeader('Access-Control-Allow-Credentials', true);
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET,OPTIONS,PATCH,DELETE,POST,PUT');
  res.setHeader(
    'Access-Control-Allow-Headers',
    'X-CSRF-Token, X-Requested-With, Accept, Accept-Version, Content-Length, Content-MD5, Content-Type, Date, X-Api-Version'
  );

  if (req.method === 'OPTIONS') {
    return res.status(200).end();
  }

  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed. Use POST.' });
  }

  try {
    const { license_key, hwid } = req.body || {};

    if (!license_key || typeof license_key !== 'string') {
      return res.status(400).json({ error: 'License key is required.' });
    }

    if (!hwid || typeof hwid !== 'string') {
      return res.status(400).json({ error: 'Machine hardware ID (HWID) is required.' });
    }

    const cleanKey = license_key.trim().toUpperCase();
    const cleanHwid = hwid.trim().toUpperCase();

    // Developer / Internal Testing Master Key
    if (cleanKey === 'FASTCUT-PRO-LIFETIME-DEVELOPER') {
      return res.status(200).json({
        success: true,
        message: 'Master Developer Key Verified.',
        email: 'developer@fastcut.local',
        seats: '1 of 3 (Developer Override)',
        merchant: 'master_override'
      });
    }

    // Lookup license in Upstash Redis
    let license;
    try {
      license = await redisGet(`license:${cleanKey}`);
    } catch (dbErr) {
      console.error('Database connection error in activate:', dbErr);
      return res.status(500).json({ error: 'Licensing service unavailable. Please retry in a few moments.' });
    }

    if (!license) {
      return res.status(400).json({
        error: 'Invalid license key. Please check the key in your Buy Me a Coffee purchase email.'
      });
    }

    if (license.status === 'revoked') {
      return res.status(403).json({
        error: 'This license key has been revoked or refunded.'
      });
    }

    const maxDevices = license.max_devices || 3;
    const devices = Array.isArray(license.devices) ? license.devices : [];

    // Check if current HWID is already registered to this license
    const existingIndex = devices.indexOf(cleanHwid);
    if (existingIndex !== -1) {
      return res.status(200).json({
        success: true,
        message: `Device verified! (Seat ${existingIndex + 1} of ${maxDevices})`,
        email: license.email || 'customer@buymeacoffee.com',
        seats: `${existingIndex + 1} of ${maxDevices}`,
        merchant: 'buymeacoffee'
      });
    }

    // New device activation: Check seat capacity
    if (devices.length >= maxDevices) {
      return res.status(403).json({
        error: `3-device limit reached (${devices.length} of ${maxDevices} active PCs). To transfer a seat, please deactivate an old machine or contact support.`
      });
    }

    // Register new device
    devices.push(cleanHwid);
    license.devices = devices;
    license.last_activated_at = new Date().toISOString();

    await redisSet(`license:${cleanKey}`, license);

    return res.status(200).json({
      success: true,
      message: `FastCut Pro activated successfully! (Seat ${devices.length} of ${maxDevices})`,
      email: license.email || 'customer@buymeacoffee.com',
      seats: `${devices.length} of ${maxDevices}`,
      merchant: 'buymeacoffee'
    });

  } catch (error) {
    console.error('Activation endpoint unhandled error:', error);
    return res.status(500).json({ error: 'Internal activation error: ' + error.message });
  }
}

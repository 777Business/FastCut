import { redisGet, redisSet, generateLicenseKey, sendLicenseEmail } from '../lib/db.js';

export default async function handler(req, res) {
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed. Use POST.' });
  }

  try {
    const payload = req.body || {};
    console.log('Buy Me a Coffee Webhook Received:', JSON.stringify(payload));

    // Extract email and name across possible Buy Me a Coffee payload structures
    const dataObj = payload.data || payload.response || payload;
    const rawEmail = dataObj.payer_email || dataObj.email || payload.payer_email;
    const rawName = dataObj.payer_name || dataObj.name || payload.payer_name || 'FastCut Creator';

    if (!rawEmail || typeof rawEmail !== 'string') {
      console.warn('Webhook received without valid payer_email:', payload);
      return res.status(400).json({ error: 'Missing payer_email in webhook payload.' });
    }

    const cleanEmail = rawEmail.trim().toLowerCase();
    const cleanName = typeof rawName === 'string' ? rawName.trim() : 'FastCut Creator';

    // Check if a license key is already associated with this email
    let licenseKey = null;
    try {
      const existingKey = await redisGet(`email:${cleanEmail}`);
      if (existingKey) {
        licenseKey = existingKey;
        console.log(`Existing license found for ${cleanEmail}: ${licenseKey}`);
      }
    } catch (err) {
      console.warn('Error checking existing email index in Redis:', err);
    }

    // If new buyer, generate unique key and store in Redis
    if (!licenseKey) {
      licenseKey = generateLicenseKey();

      const licenseData = {
        key: licenseKey,
        email: cleanEmail,
        name: cleanName,
        max_devices: 3,
        devices: [],
        status: 'active',
        source: 'buymeacoffee',
        created_at: new Date().toISOString(),
        order_meta: {
          extra_title: dataObj.extra_title || payload.extra_title || 'FastCut Pro Lifetime License',
          amount: dataObj.amount || payload.amount || '19.00',
          currency: dataObj.currency || payload.currency || 'USD'
        }
      };

      await redisSet(`license:${licenseKey}`, licenseData);
      await redisSet(`email:${cleanEmail}`, licenseKey);

      console.log(`Successfully generated and registered new license ${licenseKey} for ${cleanEmail}`);
    }

    // Deliver license key via Resend transactional email
    const emailResult = await sendLicenseEmail(cleanEmail, cleanName, licenseKey);
    console.log(`Resend email status for ${cleanEmail}:`, emailResult);

    return res.status(200).json({
      success: true,
      message: 'License processed and delivered successfully.',
      key: licenseKey,
      email: cleanEmail,
      email_sent: emailResult.success
    });

  } catch (error) {
    console.error('BMAC webhook handler error:', error);
    return res.status(500).json({ error: 'Failed to process Buy Me a Coffee webhook: ' + error.message });
  }
}

// FastCut Dynamic Latest Installer Redirect
// Always redirects to the latest .exe release asset on GitHub

export default async function handler(req, res) {
  try {
    const ghRes = await fetch("https://api.github.com/repos/777Business/FastCut-Releases/releases/latest", {
      headers: {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "FastCut-Website-Downloader"
      }
    });

    if (ghRes.ok) {
      const data = await ghRes.json();
      const assets = data.assets || [];
      const exeAsset = assets.find(a => a.name && a.name.toLowerCase().endsWith(".exe"));
      if (exeAsset && exeAsset.browser_download_url) {
        return res.redirect(302, exeAsset.browser_download_url);
      }
    }
  } catch (err) {
    console.error("Dynamic release redirect error:", err);
  }

  // Fallback to v1.0.1 direct link
  return res.redirect(302, "https://github.com/777Business/FastCut-Releases/releases/download/v1.0.1/FastCut_Setup_v1.0.1.exe");
}

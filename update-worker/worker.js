// Sistem Bengkel Mobil - update server (Cloudflare Worker + KV)
// KV keys: "version.json" (metadata), "app.apk.b64" (binary APK as base64 string),
// or chunked upload: "app.apk.b64.count" + "app.apk.b64.0".."app.apk.b64.N-1"
// (chunked because the connector cannot pass ~1MB in one argument; if APK
// grows >~15MB move to R2 later)
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/health') return Response.json({ ok: true, service: 'bengkel-update' });
    if (url.pathname === '/version.json') {
      const v = await env.UPDATE_KV.get('version.json');
      if (!v) return Response.json({ versionCode: 0, versionName: '0.0.0', apkUrl: '', notes: '' });
      return new Response(v, { headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });
    }
    if (url.pathname === '/app.apk') {
      let b64 = await env.UPDATE_KV.get('app.apk.b64');
      if (!b64) {
        const count = parseInt(await env.UPDATE_KV.get('app.apk.b64.count') || '0', 10);
        if (!count) return new Response('APK belum tersedia', { status: 404 });
        const parts = await Promise.all(
          Array.from({ length: count }, (_, i) => env.UPDATE_KV.get(`app.apk.b64.${i}`))
        );
        if (parts.some(p => !p)) return new Response('APK belum lengkap', { status: 404 });
        b64 = parts.join('');
      }
      const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
      return new Response(bin, { headers: {
        'content-type': 'application/vnd.android.package-archive',
        'content-disposition': 'attachment; filename="Sistem-Bengkel-Mobil.apk"',
        'content-length': String(bin.length),
        'cache-control': 'no-store'
      }});
    }
    return new Response('Sistem Bengkel Mobil update server', { status: 200 });
  }
};

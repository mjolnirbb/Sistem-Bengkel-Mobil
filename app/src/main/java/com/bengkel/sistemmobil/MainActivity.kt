package com.bengkel.sistemmobil

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import android.provider.Settings
import android.util.Base64
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.view.ViewGroup
import android.view.WindowInsets
import android.widget.Toast
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.util.UUID
import kotlin.concurrent.thread

class MainActivity : Activity() {

    private lateinit var webView: WebView
    private val prefs by lazy { getSharedPreferences("bengkel", Context.MODE_PRIVATE) }

    private var pendingAfterPermission: (() -> Unit)? = null

    companion object {
        private const val REQ_BT = 41
        private const val REQ_STORAGE = 42
        private const val UPDATE_BASE = "https://bengkel-update.dani-ridwan0893.workers.dev"
        private val SPP_UUID: UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB")
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        webView = WebView(this)
        // WebView selalu memenuhi window, di semua orientasi/ukuran layar,
        // rotasi, dan split screen. Tanpa layout params eksplisit, Android
        // baru bisa menaruhnya dalam kotak kompatibilitas kecil di pojok
        // kiri atas dengan sisa layar hitam.
        webView.layoutParams = ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT
        )
        webView.setBackgroundColor(Color.parseColor("#F4F6F8"))
        setContentView(webView)
        // targetSdk 35: edge-to-edge dipaksakan, konten bisa masuk ke bawah
        // status/navigation bar. Beri padding sebesar system bars + cutout
        // supaya UI web tidak tertutup, dan padding ikut berubah saat rotasi.
        webView.setOnApplyWindowInsetsListener { view, insets ->
            if (Build.VERSION.SDK_INT >= 30) {
                val bars = insets.getInsets(
                    WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout()
                )
                view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            } else {
                @Suppress("DEPRECATION")
                view.setPadding(
                    insets.systemWindowInsetLeft, insets.systemWindowInsetTop,
                    insets.systemWindowInsetRight, insets.systemWindowInsetBottom
                )
            }
            insets
        }

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true          // localStorage data bengkel, persisten antar update
            databaseEnabled = true
            cacheMode = WebSettings.LOAD_DEFAULT
            allowFileAccess = true            // hanya untuk aset lokal aplikasi sendiri
            allowContentAccess = false
            setSupportZoom(false)
            useWideViewPort = true
            loadWithOverviewMode = true
        }
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url.toString()
                // Bridge hanya boleh hidup di aset lokal aplikasi sendiri.
                // Navigasi keluar diblokir supaya halaman web eksternal tidak
                // pernah bisa memanggil BengkelNative.
                return !url.startsWith("file:///android_asset/")
            }
        }
        webView.addJavascriptInterface(Bridge(), "BengkelNative")
        webView.loadUrl("file:///android_asset/index.html")
    }

    override fun onBackPressed() {
        if (webView.canGoBack()) webView.goBack() else super.onBackPressed()
    }

    // ---------- hasil ke JS ----------
    private fun sendResult(type: String, ok: Boolean, message: String) {
        runOnUiThread {
            val js = "window.onNativeResult && window.onNativeResult(" +
                JSONObject.quote(type) + "," + ok + "," + JSONObject.quote(message) + ");"
            webView.evaluateJavascript(js, null)
        }
    }

    private fun toast(msg: String) = runOnUiThread {
        Toast.makeText(this, msg, Toast.LENGTH_LONG).show()
    }

    // ---------- izin Bluetooth ----------
    private fun hasBtPermission(): Boolean =
        Build.VERSION.SDK_INT < 31 ||
            checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED

    /** Jalankan [action] setelah izin Bluetooth ada; kalau ditolak, lapor jelas ke JS. */
    private fun withBtPermission(type: String, action: () -> Unit) {
        if (hasBtPermission()) { action(); return }
        pendingAfterPermission = action
        requestPermissions(arrayOf(Manifest.permission.BLUETOOTH_CONNECT), REQ_BT)
        // hasil ditangani onRequestPermissionsResult; kegagalan dilaporkan di sana per type terakhir
        pendingType = type
    }
    private var pendingType: String = "print"

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQ_BT) {
            val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
            val action = pendingAfterPermission
            pendingAfterPermission = null
            if (granted) action?.invoke()
            else sendResult(pendingType, false, "Izin Bluetooth ditolak. Izinkan Bluetooth untuk aplikasi ini di Pengaturan, lalu coba lagi.")
        } else if (requestCode == REQ_STORAGE) {
            val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
            val action = pendingAfterPermission
            pendingAfterPermission = null
            if (granted) action?.invoke()
            else sendResult("save", false, "Izin penyimpanan ditolak, label tidak tersimpan.")
        }
    }

    private fun btAdapter(): BluetoothAdapter? =
        (getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter

    // ---------- pilih printer ----------
    private fun choosePrinter() {
        withBtPermission("printer") {
            val adapter = btAdapter()
            when {
                adapter == null ->
                    sendResult("printer", false, "HP ini tidak punya Bluetooth.")
                !adapter.isEnabled ->
                    sendResult("printer", false, "Bluetooth mati. Nyalakan Bluetooth dulu, lalu pilih printer lagi.")
                else -> {
                    val bonded = try { adapter.bondedDevices?.toList() ?: emptyList() }
                                 catch (e: SecurityException) { emptyList() }
                    if (bonded.isEmpty()) {
                        sendResult("printer", false,
                            "Belum ada printer ter-pair. Pair dulu printer PUTIAN POS di Pengaturan Bluetooth HP, lalu kembali ke sini.")
                    } else {
                        val names = bonded.map { d ->
                            val n = try { d.name } catch (e: SecurityException) { null }
                            (n ?: "Perangkat Bluetooth") + "\n" + d.address
                        }.toTypedArray()
                        runOnUiThread {
                            AlertDialog.Builder(this)
                                .setTitle("Pilih Printer")
                                .setItems(names) { _, which ->
                                    val d = bonded[which]
                                    val n = try { d.name } catch (e: SecurityException) { null } ?: "Printer"
                                    prefs.edit()
                                        .putString("printer_address", d.address)
                                        .putString("printer_name", n)
                                        .apply()
                                    sendResult("printer", true, "Printer dipilih: $n")
                                }
                                .setNegativeButton("Batal", null)
                                .show()
                        }
                    }
                }
            }
        }
    }

    // ---------- cetak Bluetooth ESC/POS ----------
    private fun printLabel(b64: String, paperMm: Int) {
        withBtPermission("print") {
            val adapter = btAdapter()
            when {
                adapter == null -> { sendResult("print", false, "HP ini tidak punya Bluetooth."); return@withBtPermission }
                !adapter.isEnabled -> { sendResult("print", false, "Bluetooth mati. Nyalakan Bluetooth, lalu tap CETAK lagi."); return@withBtPermission }
            }
            val address = prefs.getString("printer_address", null)
            if (address.isNullOrEmpty()) {
                sendResult("print", false, "Printer belum dipilih. Tap Pilih Printer dulu.")
                choosePrinter()
                return@withBtPermission
            }
            val device: BluetoothDevice = try { adapter!!.getRemoteDevice(address) }
                catch (e: Exception) {
                    sendResult("print", false, "Printer tersimpan tidak valid. Pilih printer lagi.")
                    return@withBtPermission
                }
            val printerName = prefs.getString("printer_name", "printer") ?: "printer"

            thread(name = "bengkel-print") {
                var socket: BluetoothSocket? = null
                try {
                    val bytes = Base64.decode(b64, Base64.DEFAULT)
                    val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                        ?: throw IllegalStateException("Gambar label tidak terbaca")
                    val targetW = if (paperMm == 58) 384 else 576
                    val scaled = scaleToWidth(bmp, targetW)
                    val payload = escPosRaster(scaled)

                    try { adapter!!.cancelDiscovery() } catch (e: SecurityException) { }
                    socket = device.createRfcommSocketToServiceRecord(SPP_UUID)
                    socket.connect()
                    val out = socket.outputStream
                    // Kirim per potongan supaya buffer printer tidak penuh.
                    var off = 0
                    while (off < payload.size) {
                        val len = minOf(4096, payload.size - off)
                        out.write(payload, off, len)
                        out.flush()
                        off += len
                        Thread.sleep(30)
                    }
                    Thread.sleep(400)
                    sendResult("print", true, "Label terkirim ke $printerName. Cek kertasnya ya.")
                } catch (e: SecurityException) {
                    sendResult("print", false, "Izin Bluetooth ditolak. Izinkan Bluetooth untuk aplikasi ini, lalu coba lagi.")
                } catch (e: Exception) {
                    sendResult("print", false,
                        "Gagal cetak ke $printerName: ${e.message ?: "koneksi gagal"}. " +
                        "Pastikan printer nyala, kertas ada, dan masih ter-pair.")
                } finally {
                    try { socket?.close() } catch (e: Exception) { }
                }
            }
        }
    }

    private fun scaleToWidth(bmp: Bitmap, targetW: Int): Bitmap {
        val flat = Bitmap.createBitmap(bmp.width, bmp.height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(flat)
        canvas.drawColor(Color.WHITE)
        canvas.drawBitmap(bmp, 0f, 0f, null)
        if (flat.width == targetW) return flat
        val h = (flat.height.toFloat() * targetW / flat.width).toInt().coerceAtLeast(1)
        return Bitmap.createScaledBitmap(flat, targetW, h, true)
    }

    /** ESC/POS: init, raster GS v 0 per 128 baris, feed, potong sebagian bila didukung. */
    private fun escPosRaster(bmp: Bitmap): ByteArray {
        val w = bmp.width
        val h = bmp.height
        val bytesPerRow = (w + 7) / 8
        val pixels = IntArray(w * h)
        bmp.getPixels(pixels, 0, w, 0, 0, w, h)

        val out = ByteArrayOutputStream()
        out.write(byteArrayOf(0x1B, 0x40))              // ESC @ init
        out.write(byteArrayOf(0x1B, 0x61, 0x01))        // ESC a 1 rata tengah

        var y = 0
        while (y < h) {
            val rows = minOf(128, h - y)
            out.write(byteArrayOf(
                0x1D, 0x76, 0x30, 0x00,                 // GS v 0 normal
                (bytesPerRow and 0xFF).toByte(), ((bytesPerRow shr 8) and 0xFF).toByte(),
                (rows and 0xFF).toByte(), ((rows shr 8) and 0xFF).toByte()
            ))
            for (row in 0 until rows) {
                val base = (y + row) * w
                for (xb in 0 until bytesPerRow) {
                    var b = 0
                    for (bit in 0 until 8) {
                        val x = xb * 8 + bit
                        if (x < w) {
                            val p = pixels[base + x]
                            val lum = (Color.red(p) * 299 + Color.green(p) * 587 + Color.blue(p) * 114) / 1000
                            if (lum < 160) b = b or (0x80 shr bit)
                        }
                    }
                    out.write(b)
                }
            }
            y += rows
        }
        out.write(byteArrayOf(0x1B, 0x64, 0x04))        // ESC d 4 feed 4 baris
        out.write(byteArrayOf(0x1D, 0x56, 0x42, 0x00))  // GS V B 0 potong (diabaikan printer tanpa cutter)
        return out.toByteArray()
    }

    // ---------- simpan label ----------
    private fun saveLabel(b64: String, filename: String) {
        val safeName = filename.replace(Regex("[^A-Za-z0-9._-]"), "-")
            .ifEmpty { "label-bengkel.png" }
        thread(name = "bengkel-save") {
            try {
                val bytes = Base64.decode(b64, Base64.DEFAULT)
                if (Build.VERSION.SDK_INT >= 29) {
                    val values = ContentValues().apply {
                        put(MediaStore.Images.Media.DISPLAY_NAME, safeName)
                        put(MediaStore.Images.Media.MIME_TYPE, "image/png")
                        put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/SistemBengkelMobil")
                    }
                    val uri = contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
                        ?: throw IllegalStateException("Galeri menolak file")
                    contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
                        ?: throw IllegalStateException("Tidak bisa menulis ke galeri")
                    sendResult("save", true, "Tersimpan di Galeri: $safeName")
                } else {
                    if (checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
                        runOnUiThread {
                            pendingAfterPermission = { saveLabel(b64, filename) }
                            pendingType = "save"
                            requestPermissions(arrayOf(Manifest.permission.WRITE_EXTERNAL_STORAGE), REQ_STORAGE)
                        }
                        return@thread
                    }
                    @Suppress("DEPRECATION")
                    val dir = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES), "SistemBengkelMobil")
                    dir.mkdirs()
                    val f = File(dir, safeName)
                    FileOutputStream(f).use { it.write(bytes) }
                    sendResult("save", true, "Tersimpan: ${f.absolutePath}")
                }
            } catch (e: Exception) {
                sendResult("save", false, "Gagal menyimpan label: ${e.message ?: "error tidak dikenal"}")
            }
        }
    }

    // ---------- cek update ----------
    private fun checkUpdate() {
        thread(name = "bengkel-update") {
            try {
                val conn = (URL("$UPDATE_BASE/version.json").openConnection() as HttpURLConnection).apply {
                    connectTimeout = 10000; readTimeout = 10000
                    setRequestProperty("Cache-Control", "no-cache")
                }
                if (conn.responseCode != 200) throw IllegalStateException("Server update menjawab ${conn.responseCode}")
                val json = JSONObject(conn.inputStream.bufferedReader().readText())
                val remoteCode = json.optInt("versionCode", 0)
                val remoteName = json.optString("versionName", "")
                val apkUrl = json.optString("apkUrl", "$UPDATE_BASE/app.apk")
                val sha256 = json.optString("sha256", "")
                val notes = json.optString("notes", "")
                val localCode = currentVersionCode()
                if (remoteCode > localCode) {
                    runOnUiThread {
                        AlertDialog.Builder(this)
                            .setTitle("Update Tersedia")
                            .setMessage("Versi baru $remoteName sudah ada." +
                                if (notes.isNotEmpty()) "\n\n$notes" else "")
                            .setPositiveButton("Update Sekarang") { _, _ -> downloadAndInstall(apkUrl, sha256) }
                            .setNegativeButton("Nanti", null)
                            .show()
                    }
                } else {
                    sendResult("update", true, "Aplikasi sudah versi terbaru (${currentVersionName()}).")
                }
            } catch (e: Exception) {
                sendResult("update", false, "Cek update gagal: ${e.message ?: "tidak ada internet"}. Aplikasi tetap bisa dipakai.")
            }
        }
    }

    private fun downloadAndInstall(apkUrl: String, expectedSha256: String) {
        toast("Mengunduh update...")
        thread(name = "bengkel-download") {
            val dir = File(cacheDir, "update").apply { mkdirs() }
            val apk = File(dir, "app.apk")
            val part = File(dir, "app.apk.part")
            try {
                val conn = (URL(apkUrl).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 15000; readTimeout = 60000
                    instanceFollowRedirects = true
                    setRequestProperty("Cache-Control", "no-cache")
                }
                if (conn.responseCode != 200) throw IllegalStateException("Unduhan menjawab ${conn.responseCode}")
                val expected = conn.contentLengthLong
                // Unduh ke file sementara dulu. File final app.apk hanya
                // diganti setelah unduhan terbukti utuh, supaya installer
                // tidak pernah menerima file setengah jalan ("package invalid").
                conn.inputStream.use { input ->
                    FileOutputStream(part).use { output -> input.copyTo(output) }
                }
                if (part.length() < 100_000 || (expected > 0 && part.length() != expected)) {
                    throw IllegalStateException("Unduhan tidak utuh, coba lagi")
                }
                if (expectedSha256.isNotEmpty() &&
                    !sha256Hex(part).equals(expectedSha256, ignoreCase = true)) {
                    throw IllegalStateException("File update tidak cocok dengan server, coba unduh lagi")
                }
                val info = packageManager.getPackageArchiveInfo(part.absolutePath, 0)
                if (info == null || info.packageName != packageName) {
                    throw IllegalStateException("File update rusak, coba unduh lagi")
                }
                if (apk.exists()) apk.delete()
                if (!part.renameTo(apk)) {
                    part.copyTo(apk, overwrite = true)
                    part.delete()
                }
                runOnUiThread { installApk() }
            } catch (e: Exception) {
                part.delete()
                sendResult("update", false, "Gagal mengunduh update: ${e.message ?: "error"}. Coba lagi nanti.")
            }
        }
    }

    private fun sha256Hex(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(64 * 1024)
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                digest.update(buf, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun installApk() {
        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
            toast("Izinkan instal aplikasi dari Sistem Bengkel Mobil, lalu tap Cek Update lagi.")
            try {
                startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:$packageName")))
            } catch (e: Exception) {
                sendResult("update", false, "Tidak bisa membuka pengaturan izin instal.")
            }
            return
        }
        val uri = Uri.parse("content://com.bengkel.sistemmobil.files/app.apk")
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            startActivity(intent)
        } catch (e: Exception) {
            sendResult("update", false, "Tidak bisa membuka installer: ${e.message}")
        }
    }

    private fun currentVersionCode(): Int = try {
        val pi = packageManager.getPackageInfo(packageName, 0)
        if (Build.VERSION.SDK_INT >= 28) pi.longVersionCode.toInt() else @Suppress("DEPRECATION") pi.versionCode
    } catch (e: Exception) { 0 }

    private fun currentVersionName(): String = try {
        packageManager.getPackageInfo(packageName, 0).versionName ?: "?"
    } catch (e: Exception) { "?" }

    // ---------- bridge untuk UI web ----------
    inner class Bridge {
        @JavascriptInterface
        fun printLabel(b64: String, paperMm: Int) = this@MainActivity.printLabel(b64, paperMm)

        @JavascriptInterface
        fun saveLabel(b64: String, filename: String) = this@MainActivity.saveLabel(b64, filename)

        @JavascriptInterface
        fun choosePrinter() = this@MainActivity.choosePrinter()

        @JavascriptInterface
        fun getPrinterName(): String = prefs.getString("printer_name", "") ?: ""

        @JavascriptInterface
        fun getAppInfo(): String = JSONObject()
            .put("versionName", currentVersionName())
            .put("versionCode", currentVersionCode())
            .toString()

        @JavascriptInterface
        fun checkUpdate() = this@MainActivity.checkUpdate()
    }
}

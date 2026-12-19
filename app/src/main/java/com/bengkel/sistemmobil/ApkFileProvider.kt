package com.bengkel.sistemmobil

import android.content.ContentProvider
import android.content.ContentValues
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import java.io.File
import java.io.FileNotFoundException

/**
 * Penyaji satu file APK update dari cache aplikasi ke installer Android.
 * Pengganti androidx FileProvider supaya aplikasi tanpa dependency eksternal.
 * Hanya file tetap cacheDir/update/app.apk yang bisa diakses lewat URI ini.
 */
class ApkFileProvider : ContentProvider() {

    override fun onCreate(): Boolean = true

    private fun apkFile(): File = File(context!!.cacheDir, "update/app.apk")

    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        val f = apkFile()
        if (!f.exists()) throw FileNotFoundException("APK update belum diunduh")
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY)
    }

    override fun getType(uri: Uri): String = "application/vnd.android.package-archive"

    // Installer Android (terutama Samsung) menanyakan nama + ukuran file lewat
    // OpenableColumns sebelum memasang. Cursor null bisa membuatnya menolak
    // paket sebagai "package invalid" walau APK-nya utuh, jadi jawab lengkap.
    override fun query(uri: Uri, p: Array<out String>?, s: String?, a: Array<out String>?, o: String?): Cursor {
        val f = apkFile()
        val cursor = MatrixCursor(arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE))
        cursor.addRow(arrayOf<Any>("Sistem-Bengkel-Mobil.apk", if (f.exists()) f.length() else 0L))
        return cursor
    }
    override fun insert(uri: Uri, values: ContentValues?): Uri? = null
    override fun delete(uri: Uri, s: String?, a: Array<out String>?): Int = 0
    override fun update(uri: Uri, v: ContentValues?, s: String?, a: Array<out String>?): Int = 0
}

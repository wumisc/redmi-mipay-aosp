package com.xiaomi.milab.hdr;

import android.graphics.Bitmap;
import android.os.Handler;

/** Minimal no-op HDR renderer stub used by Xiaomi MiDrive on non-MIUI ROMs. */
public class HdrRender {
    public HdrRender() {}

    public Bitmap setHdrBitmap(Bitmap bitmap, int width, int height, Handler handler) {
        return bitmap;
    }

    public void close() {}
}

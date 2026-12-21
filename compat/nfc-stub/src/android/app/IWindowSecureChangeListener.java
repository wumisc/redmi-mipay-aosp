package android.app;

import android.os.Binder;
import android.os.IBinder;
import android.os.IInterface;
import android.os.RemoteException;

/**
 * Minimal HyperOS compatibility stub for android.app.IWindowSecureChangeListener.
 *
 * NQNfcNci (warsaw HyperOS) references this hidden framework interface from
 * ListenConfig (new ListenConfig$1 extends IWindowSecureChangeListener$Stub).
 * AOSP 17 does not define it, so loading NfcService aborts with
 * NoClassDefFoundError before NFC service registration.
 *
 * The listener is only registered when ro.vendor.nfc.secure_display_optim=1
 * (unset / "0" on this ROM), so a minimal Binder-based stub is sufficient.
 */
public interface IWindowSecureChangeListener extends IInterface {
    String DESCRIPTOR = "android.app.IWindowSecureChangeListener";

    void onSecureChangeCallback(String windowName, boolean hasSecure) throws RemoteException;

    abstract class Stub extends Binder implements IWindowSecureChangeListener {
        public Stub() {
            attachInterface(this, DESCRIPTOR);
        }

        public static IWindowSecureChangeListener asInterface(IBinder obj) {
            if (obj == null) {
                return null;
            }
            IInterface iin = obj.queryLocalInterface(DESCRIPTOR);
            if (iin instanceof IWindowSecureChangeListener) {
                return (IWindowSecureChangeListener) iin;
            }
            return null;
        }

        @Override
        public IBinder asBinder() {
            return this;
        }

        @Override
        public boolean onTransact(int code, android.os.Parcel data, android.os.Parcel reply, int flags)
                throws RemoteException {
            return super.onTransact(code, data, reply, flags);
        }
    }
}

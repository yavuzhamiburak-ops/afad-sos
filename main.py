import json
import math
import random
import string
import struct
import threading
import time
from pathlib import Path
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.utils import platform

if platform == 'android':
    from android.permissions import request_permissions, Permission
    from jnius import autoclass, PythonJavaClass, java_method

    class BleCallback(PythonJavaClass):
        __javainterfaces__ = ['android/bluetooth/le/AdvertiseCallback']
        __javacontext__ = 'app'

        @java_method('(Landroid/bluetooth/le/AdvertiseSettings;)V')
        def onStartSuccess(self, s):
            pass

        @java_method('(I)V')
        def onStartFailure(self, e):
            pass


class SinirliInput(TextInput):
    def insert_text(self, substring, from_undo=False):
        kalan = 8 - len(self.text)
        if kalan > 0:
            super().insert_text(substring[:kalan], from_undo=from_undo)


class KazazedeApp(App):
    def build(self):
        self.dosya = Path(self.user_data_dir) / "p.json"
        self.yayin = False
        self.siren = False
        self.adv = None
        self.cb = None
        self.adp = None
        self.eski_ad = None
        self.wl = None
        self.oid = ''.join(random.choices(string.ascii_uppercase + string.digits, k=2))
        self.kanlar = {'0rh+': '1', '0rh-': '2', 'arh+': '3', 'arh-': '4', 'brh+': '5', 'brh-': '6', 'abrh+': '7', 'abrh-': '8'}

        if platform == 'android':
            request_permissions([
                Permission.BLUETOOTH_CONNECT,
                Permission.BLUETOOTH_ADVERTISE,
                Permission.ACCESS_FINE_LOCATION,
                Permission.POST_NOTIFICATIONS
            ])

        ana = BoxLayout(orientation='vertical', padding=20, spacing=15)
        self.ad_in = SinirliInput(hint_text="Ad Soyad (Maks 8)", multiline=False, size_hint_y=None, height=50)
        self.kan_sp = Spinner(text='Kan Grubu', values=tuple(self.kanlar.keys()), size_hint_y=None, height=50)
        self.btn_siren = Button(text="ACIL SIREN CAL", background_color=(0.9, 0.5, 0, 1), font_size=18, bold=True)
        self.btn_sos = Button(text="SOS BASLAT", background_color=(0.8, 0.1, 0.1, 1), font_size=20, bold=True)

        self.btn_siren.bind(on_press=self.siren_bas)
        self.btn_sos.bind(on_press=self.sos_bas)

        ana.add_widget(Label(text="AFAD ACIL SINYAL", font_size=20, bold=True, size_hint_y=None, height=40))
        ana.add_widget(self.ad_in)
        ana.add_widget(self.kan_sp)
        ana.add_widget(self.btn_siren)
        ana.add_widget(self.btn_sos)

        if self.dosya.exists():
            try:
                d = json.loads(self.dosya.read_text(encoding="utf-8"))
                self.ad_in.text = d.get("a", "")[:8]
                self.kan_sp.text = d.get("k", "Kan Grubu")
            except Exception:
                pass
        return ana

    def maskele(self, m):
        t = m.lower().translate(str.maketrans("ığüşöç", "igusoc"))
        return "".join("-" if c == " " else chr(ord(c) + 1) for c in t if c == " " or c.isalnum())

    def bildirim(self, ac):
        if platform != 'android':
            return
        try:
            Act = autoclass('org.kivy.android.PythonActivity').mActivity
            Ctx = autoclass('android.content.Context')
            NB = autoclass('android.app.Notification$Builder')
            NC = autoclass('android.app.NotificationChannel')
            NM = autoclass('android.app.NotificationManager')
            PM = autoclass('android.os.PowerManager')
            nm = Act.getSystemService(Ctx.NOTIFICATION_SERVICE)

            if ac:
                if not self.wl:
                    self.wl = Act.getSystemService(Ctx.POWER_SERVICE).newWakeLock(PM.PARTIAL_WAKE_LOCK, "AFAD::SOS")
                if not self.wl.isHeld():
                    self.wl.acquire()
                if autoclass('android.os.Build$VERSION').SDK_INT >= 26:
                    nm.createNotificationChannel(NC("sos", "SOS", NM.IMPORTANCE_HIGH))
                    b = NB(Act, "sos")
                else:
                    b = NB(Act)
                b.setContentTitle("AFAD SOS AKTIF").setContentText("Sinyal gonderiliyor.").setSmallIcon(Act.getApplicationInfo().icon).setOngoing(True)
                nm.notify(1001, b.build())
            else:
                nm.cancel(1001)
                if self.wl and self.wl.isHeld():
                    self.wl.release()
        except Exception:
            pass

    def siren_bas(self, _):
        self.siren = not self.siren
        self.btn_siren.text = "SIRENI DURDUR" if self.siren else "ACIL SIREN CAL"
        self.btn_siren.background_color = (0.1, 0.6, 0.1, 1) if self.siren else (0.9, 0.5, 0, 1)
        if self.siren:
            threading.Thread(target=self.ses_cal, daemon=True).start()

    def ses_cal(self):
        if platform != 'android':
            return
        try:
            Act = autoclass('org.kivy.android.PythonActivity').mActivity
            AM = autoclass('android.media.AudioManager')
            AT = autoclass('android.media.AudioTrack')
            AF = autoclass('android.media.AudioFormat')
            AA = autoclass('android.media.AudioAttributes')
            am = Act.getSystemService(autoclass('android.content.Context').AUDIO_SERVICE)
            try:
                am.setStreamVolume(AM.STREAM_ALARM, am.getStreamMaxVolume(AM.STREAM_ALARM), 0)
            except Exception:
                pass
            sr = 16000
            buf = bytearray()
            for i in range(8000):
                f = 2600 + 1200 * abs(math.sin(math.pi * i / 8000))
                buf.extend(struct.pack('<h', int(32767 * math.sin(2 * math.pi * f * i / sr))))
            veri = bytes(buf)
            tr = AT(
                autoclass('android.media.AudioAttributes$Builder')().setUsage(AA.USAGE_ALARM).build(),
                autoclass('android.media.AudioFormat$Builder')().setEncoding(AF.ENCODING_PCM_16BIT).setSampleRate(sr).setChannelMask(AF.CHANNEL_OUT_MONO).build(),
                len(veri), AT.MODE_STREAM, AM.AUDIO_SESSION_ID_GENERATE
            )
            tr.play()
            while self.siren:
                tr.write(veri, 0, len(veri))
                time.sleep(0.05)
            tr.stop()
            tr.release()
        except Exception:
            pass

    def durdur(self):
        if platform == 'android':
            try:
                if self.adv and self.cb:
                    self.adv.stopAdvertising(self.cb)
                if self.adp and self.eski_ad:
                    self.adp.setName(self.eski_ad)
            except Exception:
                pass
        self.bildirim(False)
        self.yayin = False

    def sos_bas(self, _):
        if self.yayin:
            self.durdur()
            self.btn_sos.text = "SOS BASLAT"
            self.btn_sos.background_color = (0.8, 0.1, 0.1, 1)
            return

        ad = self.ad_in.text.strip()
        kan = self.kan_sp.text
        if not ad or kan not in self.kanlar:
            self.btn_sos.text = "BILGILERI GIRIN!"
            return

        self.dosya.write_text(json.dumps({"a": ad, "k": kan}), encoding="utf-8")
        sinyal = f"SOS_{self.maskele(ad)}{self.kanlar[kan]}{self.oid}"

        if platform == 'android':
            try:
                BA = autoclass('android.bluetooth.BluetoothAdapter')
                AS = autoclass('android.bluetooth.le.AdvertiseSettings')
                AD = autoclass('android.bluetooth.le.AdvertiseData')
                self.adp = BA.getDefaultAdapter()
                if not self.eski_ad:
                    self.eski_ad = self.adp.getName()
                self.adp.setName(sinyal)
                time.sleep(0.3)
                self.adv = self.adp.getBluetoothLeAdvertiser()
                if not self.adv:
                    self.btn_sos.text = "BLE DESTEGI YOK!"
                    return
                st = autoclass('android.bluetooth.le.AdvertiseSettings$Builder')().setAdvertiseMode(AS.ADVERTISE_MODE_LOW_LATENCY).setTxPowerLevel(AS.TX_POWER_HIGH).setConnectable(False).build()
                dt = autoclass('android.bluetooth.le.AdvertiseData$Builder')().setIncludeDeviceName(True).build()
                self.cb = BleCallback()
                self.adv.startAdvertising(st, dt, self.cb)
            except Exception:
                self.btn_sos.text = "BLUETOOTH HATASI!"
                return

        self.bildirim(True)
        self.yayin = True
        self.btn_sos.text = "YAYIN AKTIF (DURDUR)"
        self.btn_sos.background_color = (0.1, 0.6, 0.1, 1)

    def on_stop(self):
        self.siren = False
        self.durdur()


if __name__ == '__main__':
    KazazedeApp().run()

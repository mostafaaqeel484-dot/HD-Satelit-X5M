# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-only
"""HD Satelit X5M signed, inactive-slot rootfs updater."""
import threading

from enigma import eTimer
from Components.ActionMap import ActionMap
from Components.Button import Button
from Components.Label import Label
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen

from Components.HdsX5mRootfsOTA import X5MRootfsOTA, OTAError


class HdsX5mRootfsOTA(Screen):
    skin = """
    <screen name="HdsX5mRootfsOTA" position="center,center" size="1120,560" title="HD Satelit X5M OTA">
      <widget name="status" position="35,35" size="1050,90" font="Regular;32" valign="center" />
      <widget name="details" position="35,140" size="1050,300" font="Regular;26" valign="top" />
      <widget name="key_green" position="35,475" size="300,55" font="Regular;26" halign="center" valign="center" backgroundColor="#1f771f" transparent="0" />
      <widget name="key_red" position="365,475" size="300,55" font="Regular;26" halign="center" valign="center" backgroundColor="#9f1313" transparent="0" />
    </screen>
    """

    def __init__(self, session):
        Screen.__init__(self, session)
        self.setTitle(_("HD Satelit X5M - تحديث النظام"))
        self["status"] = Label(_("جاري فحص تحديث X5M الموقّع..."))
        self["details"] = Label(_("يتم التحقق من التوقيع، الموديل، إصدار النواة ومساحة التخزين قبل التثبيت."))
        self["key_green"] = Button("")
        self["key_red"] = Button(_("إغلاق"))
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
            "ok": self.install,
            "green": self.install,
            "red": self.close,
            "cancel": self.close,
        }, -2)
        self.service = X5MRootfsOTA(log=lambda message: print("[HdsX5mRootfsOTA] " + str(message)))
        self.manifest = None
        self.result = None
        self.error = None
        self.progress = (0, 0)
        self.settings_text = None
        self.phase = "check"
        self.worker = None
        self.timer = eTimer()
        try:
            self._timer_link = self.timer.timeout.connect(self.refresh)
        except AttributeError:
            self.timer.callback.append(self.refresh)
        self.onLayoutFinish.append(self.start_check)
        self.onClose.append(self.stop_timer)

    def stop_timer(self):
        self.timer.stop()

    def start_check(self):
        self.phase = "check"
        self["key_green"].setText("")
        self.worker = threading.Thread(target=self.check_worker, name="x5m-ota-check", daemon=True)
        self.worker.start()
        self.timer.start(500, False)

    def check_worker(self):
        try:
            self.manifest = self.service.check()
        except Exception as error:
            self.error = str(error)
        self.phase = "checked"

    def install(self):
        if self.phase != "checked" or not self.manifest:
            return
        text = _("سيتم تنزيل النظام %s وتثبيته في قسم Slot غير نشط. لن يتم مسح إعدادات القنوات أو قسم Android. بعد ذلك سيعاد تشغيل الرسيفر. متابعة؟") % self.manifest["version"]
        self.session.openWithCallback(
            self.confirm_install, MessageBox, text,
            type=MessageBox.TYPE_YESNO, default=False, timeout=0
        )

    def confirm_install(self, answer):
        if not answer or self.phase != "checked":
            return
        try:
            from Screens import HdsSoftwareUpdate
            self.settings_text = HdsSoftwareUpdate._textSetari()
        except Exception as error:
            self["status"].setText(_("لم يبدأ التحديث؛ تعذّر تجهيز نسخة إعدادات الرسيفر"))
            self["details"].setText(str(error))
            return
        self.phase = "install"
        self.error = None
        self.result = None
        self.progress = (0, self.manifest["rootfs"]["size"])
        self["key_green"].setText("")
        self["status"].setText(_("جاري تنزيل وتثبيت النظام... لا تفصل الكهرباء."))
        self["details"].setText(_("التحقق من SHA-256 ثم تجهيز Slot احتياطي."))
        self.worker = threading.Thread(target=self.install_worker, name="x5m-ota-install", daemon=True)
        self.worker.start()
        self.timer.start(500, False)

    def install_worker(self):
        try:
            self.result = self.service.install(
                progress=lambda done, total: setattr(self, "progress", (done, total)),
                settings_text=self.settings_text,
            )
        except Exception as error:
            self.error = str(error)
        self.phase = "finished"

    def refresh(self):
        if self.phase == "check":
            self["status"].setText(_("جاري التحقق من تحديث X5M..."))
            return
        if self.phase == "checked":
            if self.error:
                self["status"].setText(_("لم يتم العثور على تحديث قابل للتثبيت"))
                self["details"].setText(self.error)
                self["key_green"].setText("")
            else:
                self["status"].setText(_("يتوفر تحديث X5M"))
                self["details"].setText(
                    _("الإصدار: %s\nKernel: %s\nالحجم: %.1f MiB\nالتوقيع: صالح\nسيتم الاحتفاظ بالنظام الحالي للرجوع إليه.")
                    % (self.manifest["version"], self.manifest["kernel_release"],
                       self.manifest["rootfs"]["size"] / 1048576.0)
                )
                self["key_green"].setText(_("تثبيت التحديث"))
            self.timer.stop()
            return
        if self.phase == "install":
            done, total = self.progress
            if total:
                self["details"].setText(_("تم تنزيل %.1f من %.1f MiB.\nلا تفصل الكهرباء أثناء التثبيت.")
                                        % (done / 1048576.0, total / 1048576.0))
            return
        if self.phase == "finished":
            self.timer.stop()
            if self.error:
                self["status"].setText(_("فشل التحديث - النظام الحالي لم يتغير"))
                self["details"].setText(self.error)
                return
            self["status"].setText(_("اكتمل تجهيز التحديث"))
            self["details"].setText(_("الإصدار: %s\nSlot الجديد: linuxrootfs%d\nتم حفظ خيار الإقلاع والاحتفاظ بالنظام السابق كنسخة رجوع.")
                                    % (self.result["version"], self.result["slot"]))
            self.session.openWithCallback(
                self.reboot_answer, MessageBox,
                _("إعادة تشغيل الرسيفر الآن لتشغيل النظام الجديد؟"),
                type=MessageBox.TYPE_YESNO, default=True, timeout=0
            )

    def reboot_answer(self, answer):
        if answer:
            from Screens.Standby import TryQuitMainloop
            self.session.open(TryQuitMainloop, 2)
        else:
            self["status"].setText(_("التحديث جاهز. أعد تشغيل الرسيفر عند الاستعداد."))

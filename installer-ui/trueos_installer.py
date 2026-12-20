#!/usr/bin/env python3
"""TrueOS eco-friendly offline installer UI.

This GTK3 wizard is intentionally unprivileged. All disk operations go through
trueos_installer_helper.py over the installer-only UNIX socket.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk

from installer_ui_logic import (
    INSTALLER_LOG_PATH as LOGIC_LOG_PATH,
    InstallerClient,
    ProgressTracker,
    failure_message,
    save_log_anywhere,
)

USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
INSTALLER_LOG_PATH = str(LOGIC_LOG_PATH)


def format_size(size: int) -> str:
    value = float(size)
    for suffix in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or suffix == "TB":
            return f"{value:.1f} {suffix}"
        value /= 1024
    return str(size)


class InstallerWindow(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="Cài đặt TrueOS")
        # Never ask for more than the screen can show: at 800x600 a fixed
        # 900x650 window pushed the install button below the bottom edge and
        # the user could not start the install at all.
        screen = Gdk.Screen.get_default()
        width, height = 900, 650
        if screen is not None:
            width = min(width, max(640, screen.get_width() - 40))
            height = min(height, max(480, screen.get_height() - 40))
        self.set_default_size(width, height)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.client = InstallerClient()
        self.disks: list[dict[str, Any]] = []
        self._finished = False
        css = Gtk.CssProvider()
        css.load_from_path('/usr/lib/trueos-installer/trueos-installer.css')
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.get_style_context().add_class("trueos-installer-root")
        self.add(root)

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        header.set_margin_top(28)
        header.set_margin_start(36)
        header.set_margin_end(36)
        title = Gtk.Label(label="Cài đặt TrueOS")
        title.set_halign(Gtk.Align.START)
        title.get_style_context().add_class("title")
        subtitle = Gtk.Label(label="Hệ điều hành học tập nhẹ, riêng tư và tiết kiệm năng lượng")
        subtitle.set_halign(Gtk.Align.START)
        subtitle.get_style_context().add_class("subtitle")
        header.pack_start(title, False, False, 0)
        header.pack_start(subtitle, False, False, 0)
        root.pack_start(header, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        content.set_margin_top(24)
        content.set_margin_bottom(24)
        content.set_margin_start(36)
        content.set_margin_end(36)
        scroller.add(content)
        root.pack_start(scroller, True, True, 0)

        warning = Gtk.Label(label="Cài đặt sẽ XÓA TOÀN BỘ dữ liệu trên ổ đã chọn. Hãy sao lưu trước khi tiếp tục.")
        warning.set_halign(Gtk.Align.START)
        warning.set_line_wrap(True)
        warning.get_style_context().add_class("warning")
        content.pack_start(warning, False, False, 0)

        self.disk_combo = Gtk.ComboBoxText()
        self.disk_combo.set_hexpand(True)
        content.pack_start(self.section("1. Chọn ổ đĩa", self.disk_combo), False, False, 0)
        refresh = Gtk.Button(label="Làm mới danh sách ổ đĩa")
        refresh.connect("clicked", lambda *_: self.refresh_disks())
        content.pack_start(refresh, False, False, 0)

        # Advisory disk health (idea #24): shown under the disk chooser, never
        # blocks the install.
        self.disk_health_label = Gtk.Label(label="")
        self.disk_health_label.set_halign(Gtk.Align.START)
        self.disk_health_label.set_line_wrap(True)
        self.disk_health_label.set_visible(False)
        self.disk_health_label.get_style_context().add_class("subtitle")
        content.pack_start(self.disk_health_label, False, False, 0)
        self.disk_combo.connect("changed", self.on_disk_changed)

        self.display_entry = Gtk.Entry()
        self.display_entry.set_placeholder_text("Ví dụ: Nguyễn Minh Anh")
        self.username_entry = Gtk.Entry()
        self.username_entry.set_placeholder_text("Ví dụ: minhanh")
        self.password_entry = Gtk.Entry()
        self.password_entry.set_visibility(False)
        self.password_entry.set_placeholder_text("Ít nhất 8 ký tự")
        self.confirm_entry = Gtk.Entry()
        self.confirm_entry.set_visibility(False)
        self.confirm_entry.set_placeholder_text("Nhập lại mật khẩu")
        account_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        account_box.pack_start(self.labelled("Tên hiển thị", self.display_entry), False, False, 0)
        account_box.pack_start(self.labelled("Tên người dùng", self.username_entry), False, False, 0)
        account_box.pack_start(self.labelled("Mật khẩu", self.password_entry), False, False, 0)
        account_box.pack_start(self.labelled("Xác nhận mật khẩu", self.confirm_entry), False, False, 0)
        content.pack_start(self.section("2. Tài khoản Windows-like", account_box), False, False, 0)

        self.admin_check = Gtk.CheckButton(label="Cho phép tài khoản quản trị máy (sudo)")
        self.admin_check.set_active(True)
        self.autologin_check = Gtk.CheckButton(label="Tự động đăng nhập sau khi cài")
        self.autologin_check.set_active(True)
        self.erase_radio = Gtk.RadioButton.new_with_label_from_widget(
            None, "Xoá toàn bộ ổ đĩa và cài mới"
        )
        self.keep_radio = Gtk.RadioButton.new_with_label_from_widget(
            self.erase_radio, "Giữ dữ liệu: chỉ cài lại hệ thống, giữ nguyên /home"
        )
        self.reset_radio = Gtk.RadioButton.new_with_label_from_widget(
            self.erase_radio, "Chỉ xoá dữ liệu người dùng (giữ hệ thống và phần mềm đã cài)"
        )
        self.erase_radio.set_active(True)
        self.erase_radio.connect("toggled", self.on_mode_changed)
        options = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        options.pack_start(self.admin_check, False, False, 0)
        options.pack_start(self.autologin_check, False, False, 0)
        options.pack_start(self.erase_radio, False, False, 0)
        options.pack_start(self.keep_radio, False, False, 0)
        options.pack_start(self.reset_radio, False, False, 0)
        content.pack_start(self.section("3. Tùy chọn", options), False, False, 0)

        self.confirm_entry_disk = Gtk.Entry()
        self.confirm_entry_disk.set_placeholder_text("Gõ chính xác: ERASE /dev/...")
        confirm_section = self.section("4. Xác nhận xóa ổ đĩa", self.confirm_entry_disk)
        self.confirm_section_label = confirm_section.get_children()[0]
        content.pack_start(confirm_section, False, False, 0)

        self.status = Gtk.Label(label="Đang kiểm tra môi trường installer…")
        self.status.set_halign(Gtk.Align.START)
        self.status.set_line_wrap(True)
        content.pack_start(self.status, False, False, 0)
        self.progress = Gtk.ProgressBar()
        content.pack_start(self.progress, False, False, 0)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        footer.set_margin_bottom(24)
        footer.set_margin_start(36)
        footer.set_margin_end(36)
        self.install_button = Gtk.Button(label="Xóa ổ đĩa và cài TrueOS")
        self.install_button.get_style_context().add_class("suggested-action")
        self.install_button.connect("clicked", self.install)
        self.save_log_button = Gtk.Button(label="Lưu nhật ký")
        self.save_log_button.set_tooltip_text(
            "Sao chép nhật ký cài đặt sang USB đang cắm (hoặc thư mục nhà) để gửi hỗ trợ."
        )
        self.save_log_button.connect("clicked", self.save_log)
        footer.pack_start(self.save_log_button, False, False, 0)
        footer.pack_end(self.install_button, False, False, 0)
        root.pack_end(footer, False, False, 0)

        self.connect("destroy", Gtk.main_quit)
        self.refresh_disks()

    def section(self, title: str, child: Gtk.Widget) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        label = Gtk.Label(label=title)
        label.set_halign(Gtk.Align.START)
        label.get_style_context().add_class("section-title")
        box.pack_start(label, False, False, 0)
        box.pack_start(child, False, False, 0)
        return box

    def on_mode_changed(self, *_args: Any) -> None:
        """Keep the wording honest: a reinstall is not an erase."""
        if self.reset_radio.get_active():
            self.confirm_section_label.set_text("4. Xác nhận xoá dữ liệu người dùng")
            self.confirm_entry_disk.set_placeholder_text("Gõ chính xác: RESET /dev/...")
            self.install_button.set_label("Xoá dữ liệu người dùng")
        elif self.keep_radio.get_active():
            self.confirm_section_label.set_text("4. Xác nhận cài lại (giữ /home)")
            self.confirm_entry_disk.set_placeholder_text("Gõ chính xác: REINSTALL /dev/...")
            self.install_button.set_label("Cài lại, giữ dữ liệu")
        else:
            self.confirm_section_label.set_text("4. Xác nhận xóa ổ đĩa")
            self.confirm_entry_disk.set_placeholder_text("Gõ chính xác: ERASE /dev/...")
            self.install_button.set_label("Xóa ổ đĩa và cài TrueOS")
        # The confirmation must match the newly chosen mode.
        self.confirm_entry_disk.set_text("")

    def labelled(self, label_text: str, widget: Gtk.Widget) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        label = Gtk.Label(label=label_text)
        label.set_size_request(170, -1)
        label.set_halign(Gtk.Align.START)
        box.pack_start(label, False, False, 0)
        box.pack_start(widget, True, True, 0)
        return box

    def set_status(self, text: str, fraction: float | None = None) -> None:
        self.status.set_text(text)
        if fraction is not None:
            self.progress.set_fraction(max(0.0, min(1.0, fraction)))

    def refresh_disks(self) -> None:
        def worker() -> None:
            try:
                result = self.client.request({"command": "list_disks"})
                GLib.idle_add(self.populate_disks, result)
            except Exception as exc:
                GLib.idle_add(self.set_status, f"Không đọc được danh sách ổ đĩa: {exc}")

        threading.Thread(target=worker, daemon=True).start()

    def check_disk_health(self, device: str) -> None:
        """Advisory SMART check for the selected disk (idea #24). Never blocks."""

        def worker() -> None:
            try:
                result = self.client.request({"command": "smart", "device": device})
                GLib.idle_add(self.show_disk_health, result)
            except Exception as exc:
                GLib.idle_add(self.show_disk_health, {"level": "unknown", "message": str(exc)})

        threading.Thread(target=worker, daemon=True).start()

    def on_disk_changed(self, *_args: Any) -> None:
        index = self.disk_combo.get_active()
        if index < 0 or index >= len(self.disks):
            if getattr(self, "disk_health_label", None) is not None:
                self.disk_health_label.set_visible(False)
            return
        device = self.disks[index]["path"]
        if getattr(self, "disk_health_label", None) is not None:
            self.disk_health_label.set_text("Đang kiểm tra tình trạng ổ đĩa…")
            self.disk_health_label.set_visible(True)
        self.check_disk_health(device)

    def show_disk_health(self, result: dict[str, Any]) -> bool:
        label = getattr(self, "disk_health_label", None)
        if label is None:
            return False
        level = str(result.get("level") or "unknown")
        message = str(result.get("message") or "")
        label.set_text(message)
        context = label.get_style_context()
        for name in ("warning", "subtitle"):
            context.remove_class(name)
        context.add_class("warning" if level == "warn" else "subtitle")
        label.set_visible(bool(message))
        self.log_line(f"[smart] {level}: {message}")
        return False

    def log_line(self, text: str) -> None:
        try:
            with open(INSTALLER_LOG_PATH, "a", encoding="utf-8") as handle:
                handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
        except OSError:
            pass

    def save_log(self, *_args: Any) -> None:
        """Copy the install log somewhere a support person can pick it up (idea #21)."""
        try:
            written = save_log_anywhere(Path(INSTALLER_LOG_PATH), Path.home())
        except RuntimeError as exc:
            self.set_status(str(exc))
            self.log_line(f"log export failed: {exc}")
            return
        self.log_line(f"log saved to {written}")
        self.set_status(f"Đã lưu nhật ký vào: {written}")

    def populate_disks(self, result: dict[str, Any]) -> bool:
        self.disk_combo.remove_all()
        self.disks = result.get("disks", []) if result.get("ok") else []
        for disk in self.disks:
            self.disk_combo.append_text(f"{disk['path']} — {disk['model']} — {format_size(int(disk['size']))}")
        if self.disks:
            self.disk_combo.set_active(0)
            self.set_status("Sẵn sàng. Chọn ổ đĩa và nhập thông tin tài khoản.", 0.0)
        else:
            self.set_status(result.get("error", "Không tìm thấy ổ đĩa phù hợp."), 0.0)
        return False

    def install(self, *_args: Any) -> None:
        if self._finished:
            # After a successful install the same button becomes "restart".
            self.restart()
            return
        index = self.disk_combo.get_active()
        if index < 0 or index >= len(self.disks):
            self.set_status("Hãy chọn một ổ đĩa.")
            return
        payload = {
            "command": "install",
            "device": self.disks[index]["path"],
            "display_name": self.display_entry.get_text(),
            "username": self.username_entry.get_text(),
            "password": self.password_entry.get_text(),
            "password_confirmation": self.confirm_entry.get_text(),
            "admin": self.admin_check.get_active(),
            "autologin": self.autologin_check.get_active(),
            "keep_data": self.keep_radio.get_active(),
            "reset_data": self.reset_radio.get_active(),
            "confirmation": self.confirm_entry_disk.get_text(),
            "hostname": "trueos",
        }
        self.install_button.set_sensitive(False)
        self.progress.set_fraction(0.0)
        tracker = ProgressTracker()
        self.log_line(f"=== install start device={payload['device']} user={payload['username']} ===")

        def on_event(event: dict[str, Any]) -> None:
            message, fraction, stage = tracker.on_event(event, now=time.monotonic())
            if stage:
                self.log_line(f"[{stage}] {message}")
            GLib.idle_add(self.set_status, message, fraction)

        def worker() -> None:
            try:
                result = self.client.request(payload, on_event=on_event)
                GLib.idle_add(self.finish, result, None, tracker.stage)
            except Exception as exc:
                stage = self.client.last_stage or tracker.stage
                self.log_line(f"[{stage or '-'}] ERROR {exc!r}")
                GLib.idle_add(self.finish, {"ok": False}, exc, stage)

        threading.Thread(target=worker, daemon=True).start()

    def finish(self, result: dict[str, Any], exc: BaseException | None = None, stage: str | None = None) -> bool:
        if result.get("ok"):
            verified = result.get("verified") or []
            detail = f" Đã kiểm tra: {', '.join(verified)}." if verified else ""
            warnings = result.get("warnings") or []
            warn = (" Lưu ý: " + "; ".join(warnings) + ".") if warnings else ""
            self.set_status("Cài đặt hoàn tất. Bạn có thể khởi động lại máy." + detail + warn, 1.0)
            self._finished = True
            self.install_button.set_sensitive(True)
            self.install_button.set_label("Khởi động lại máy")
            return False

        error = exc if exc is not None else RuntimeError(str(result.get("error") or "Lỗi không xác định"))
        message = failure_message(
            error,
            stage=stage,
            keep_data=self.keep_radio.get_active() or self.reset_radio.get_active(),
        )
        self.log_line(f"[{stage or '-'}] FAILED {message}")
        # Keep the button usable: after a partial write the only recovery is a
        # fresh run of the installer on the same disk.
        self.install_button.set_sensitive(True)
        self.install_button.set_label("Thử cài lại")
        self.set_status(message)
        return False

    def restart(self) -> None:
        self.install_button.set_sensitive(False)
        self.set_status("Đang khởi động lại máy…", 1.0)
        try:
            proc = subprocess.run(
                ["systemctl", "reboot"],
                check=False,
                timeout=20,
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                detail = (proc.stderr or proc.stdout or "").strip().splitlines()
                raise RuntimeError(detail[0] if detail else f"systemctl trả mã {proc.returncode}")
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            self.install_button.set_sensitive(True)
            self.set_status(
                f"Không tự khởi động lại được ({exc}). "
                "Hãy khởi động lại máy bằng menu hệ thống hoặc nút nguồn.",
                1.0,
            )


def main() -> None:
    window = InstallerWindow()
    window.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()

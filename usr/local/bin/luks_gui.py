import gi, subprocess, threading, os, tempfile
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

os.chdir(os.path.expanduser("~"))  # avoid temp permission issues

class DriveWiper(Gtk.Window):
    def __init__(self):
        super().__init__(title="Drive Encrypt & Wipe")
        self.set_border_width(20)
        self.set_default_size(500, 300)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(vbox)

        # Drive Selector
        self.drive_combo = Gtk.ComboBoxText()
        self.populate_drives()
        vbox.pack_start(Gtk.Label(label="Select Target Drive:"), False, False, 0)
        vbox.pack_start(self.drive_combo, False, False, 0)

        # Test mode checkbox
        self.test_checkbox = Gtk.CheckButton(label="Run in Test Mode (Loopback)")
        vbox.pack_start(self.test_checkbox, False, False, 0)

        # Log view
        self.log_buffer = Gtk.TextBuffer()
        log_view = Gtk.TextView(buffer=self.log_buffer)
        log_view.set_editable(False)
        log_view.set_wrap_mode(Gtk.WrapMode.WORD)
        vbox.pack_start(log_view, True, True, 0)

        # Start button
        start_btn = Gtk.Button(label="Start Wipe")
        start_btn.connect("clicked", self.on_start)
        vbox.pack_start(start_btn, False, False, 0)

    def populate_drives(self):
        self.drive_combo.remove_all()
        result = subprocess.run(["lsblk", "-dn", "-o", "NAME,SIZE"],
                                stdout=subprocess.PIPE, text=True)
        for line in result.stdout.splitlines():
            name, size = line.split()
            self.drive_combo.append_text(f"/dev/{name} ({size})")
        self.drive_combo.set_active(0)

    def on_start(self, button):
        selected = self.drive_combo.get_active_text()
        if not selected:
            return
        drive = selected.split()[0]

        # Close old mappings (avoid "already exists" error)
        subprocess.run(["sudo", "cryptsetup", "luksClose", "secure_drive"],
                       stderr=subprocess.DEVNULL)

        if self.test_checkbox.get_active():
            GLib.idle_add(self.log_buffer.insert_at_cursor, "[TEST MODE] Creating loopback drive...\n")
            loopfile = tempfile.NamedTemporaryFile(delete=False)
            subprocess.run(["dd", "if=/dev/zero", f"of={loopfile.name}", "bs=1M", "count=100"], check=True)
            subprocess.run(["sudo", "losetup", "-fP", loopfile.name], check=True)
            out = subprocess.run(["losetup", "-a"], stdout=subprocess.PIPE, text=True)
            for line in out.stdout.splitlines():
                if loopfile.name in line:
                    drive = line.split(":")[0]  # /dev/loopX
                    break
            GLib.idle_add(self.log_buffer.insert_at_cursor, f"[TEST MODE] Using {drive}\n")

        threading.Thread(target=self.run_script, args=(drive,), daemon=True).start()

    def run_script(self, drive):
        process = subprocess.Popen(
            ["pkexec", "/usr/local/bin/encrypt_wipe.sh", drive],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        log_output = ""
        for line in iter(process.stdout.readline, ''):
            log_output += line
            GLib.idle_add(self.log_buffer.insert_at_cursor, line, priority=GLib.PRIORITY_LOW)

        process.wait()
        if process.returncode == 0:
            GLib.idle_add(self.ask_save_report, log_output)
        else:
            GLib.idle_add(self.show_done_dialog, f"❌ Error! Script exited with {process.returncode}")

    def ask_save_report(self, log_text):
        dialog = Gtk.FileChooserDialog(
            title="Save Audit Report",
            parent=self,
            action=Gtk.FileChooserAction.SAVE,
            buttons=(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
                     Gtk.STOCK_SAVE, Gtk.ResponseType.OK)
        )
        dialog.set_current_name("audit_report.pdf")
        response = dialog.run()

        if response == Gtk.ResponseType.OK:
            save_path = dialog.get_filename()
            with tempfile.NamedTemporaryFile(delete=False, suffix=".log", mode="w") as temp_log:
                temp_log.write(log_text)
                temp_log.flush()
                subprocess.run([
                    "pandoc", temp_log.name, "-o", save_path,
                    "--pdf-engine=wkhtmltopdf",
                    "--metadata", "title=Drive Wipe Audit Report"
                ], check=False)
            self.show_done_dialog(f"✅ Report saved to:\n{save_path}")
        else:
            self.show_done_dialog("ℹ️ Wipe completed, report not saved.")

        dialog.destroy()

    def show_done_dialog(self, message):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=message
        )
        dialog.run()
        dialog.destroy()

if __name__ == "__main__":
    win = DriveWiper()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


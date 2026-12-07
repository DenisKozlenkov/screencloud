import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import Gio from 'gi://Gio';

const IFACE = `
<node>
  <interface name="org.kozlenkov.ScreenCloud">
    <method name="GetPointer">
      <arg type="i" direction="out" name="x"/>
      <arg type="i" direction="out" name="y"/>
    </method>
  </interface>
</node>`;

export default class ScreenCloudPointerExtension extends Extension {
    enable() {
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, '/org/kozlenkov/ScreenCloud');
        this._nameId = Gio.bus_own_name_on_connection(
            Gio.DBus.session,
            'org.kozlenkov.ScreenCloud',
            Gio.BusNameOwnerFlags.NONE,
            null,
            null
        );
    }

    disable() {
        if (this._nameId) {
            Gio.bus_unown_name(this._nameId);
            this._nameId = 0;
        }
        if (this._dbus) {
            this._dbus.unexport();
            this._dbus = null;
        }
    }

    GetPointer() {
        const [x, y] = global.get_pointer();
        return [x, y];
    }
}

"""Read-only WLAN access. Never scan, connect or change adapter settings."""
import ctypes as c
import uuid
import threading
from contextlib import contextmanager

D, P = c.c_uint32, c.c_void_p
Guid = c.c_ubyte * 16
api = c.WinDLL("wlanapi")
ip = c.WinDLL("iphlpapi")
api.WlanFreeMemory.argtypes = [P]
api.WlanFreeMemory.restype = None

class Interface(c.Structure):
    _fields_ = [('guid', Guid), ('description', c.c_wchar * 256), ('state', D)]

class Ssid(c.Structure):
    _fields_ = [('length', D), ('data', c.c_ubyte * 32)]

    def name(self):
        if self.length > 32:
            raise OSError('invalid SSID')
        return bytes(self.data[:self.length]).decode('utf8', 'replace')

class Connection(c.Structure):
    _fields_ = [('state', D), ('mode', D), ('profile', c.c_wchar * 256), ('ssid', Ssid)]

class Network(c.Structure):
    _fields_ = [('profile', c.c_wchar * 256), ('ssid', Ssid), ('info', D * 20)]

class Notice(c.Structure):
    _fields_ = [('source', D), ('code', D), ('guid', Guid)]

Callback = c.WINFUNCTYPE(None, c.POINTER(Notice), P)

def key(g):
    return str(uuid.UUID(bytes_le=bytes(g)))

def check(rc):
    if rc:
        raise c.WinError(rc)

def rows(ptr, cls):
    count = D.from_address(ptr.value).value
    if count > 4096:
        raise OSError('invalid WLAN list')
    return [cls.from_buffer_copy(item) for item in
            (cls * count).from_address(ptr.value + 8)]

@contextmanager
def allocated(fn, *args, query=False):
    data = P()
    try:
        check(fn(*args, c.byref(data), *([None] if query else [])))
        if not data.value:
            raise OSError('empty WLAN response')
        yield data
    finally:
        if data.value:
            api.WlanFreeMemory(data)

def alias(g):
    luid = c.c_uint64()
    name = c.create_unicode_buffer(257)
    check(ip.ConvertInterfaceGuidToLuid(c.byref(g), c.byref(luid)))
    check(ip.ConvertInterfaceLuidToAlias(c.byref(luid), name, len(name)))
    return name.value

class Radio:
    def __init__(self, emit):
        self.handle = P()
        self.changed = threading.Event()
        self.guid = None
        self.lock = threading.Lock()
        check(api.WlanOpenHandle(2, None, c.byref(D()), c.byref(self.handle)))
        @Callback
        def notify(ptr, context):
            n = ptr.contents
            if n.code in (10, 13, 14, 21) and (not self.guid or key(n.guid) == self.guid):
                self.changed.set()
        self.callback = notify
        rc = api.WlanRegisterNotification(self.handle, 8, 1, notify, None, None, None)
        if rc:
            emit('WLAN 事件订阅失败 %d，保留定时复查' % rc)

    def close(self):
        if self.handle.value:
            api.WlanRegisterNotification(self.handle, 0, 1, None, None, None, None)
            api.WlanCloseHandle(self.handle, None)
            self.handle = P()

    @contextmanager
    def query(self, g, opcode):
        size = D()
        with allocated(api.WlanQueryInterface, self.handle, c.byref(g), opcode,
                       None, c.byref(size), query=True) as p:
            yield p, size.value

    def interfaces(self):
        with allocated(api.WlanEnumInterfaces, self.handle, None) as p:
            return rows(p, Interface)

    def read(self, target, guid=None):
        with self.lock:
            items = self.interfaces()
            if guid:
                items = [i for i in items if key(i.guid) == guid]
            elif len(items) > 1:
                secondary = set()
                for i in items:
                    try:
                        with self.query(i.guid, 17) as (p, size):
                            secondary.update(key(s.guid) for s in rows(p, Interface))
                    except OSError:
                        continue
                items = [i for i in items if key(i.guid) not in secondary]
            if not items:
                return None
            candidates = []
            for i in items:
                g = i.guid
                name = alias(g)
                ssid = ''
                off = False
                if i.state == 1:
                    with self.query(g, 7) as (p, size):
                        if size < c.sizeof(Connection):
                            raise OSError('short WLAN connection data')
                        ssid = Connection.from_address(p.value).ssid.name()
                        if not ssid:
                            raise OSError('empty connected SSID')
                elif i.state == 4:
                    with self.query(g, 4) as (p, size):
                        a = (D * (size // 4)).from_address(p.value)
                        off = bool(a[0] and 1 + a[0]*3 <= len(a) and
                                   all(2 in a[2+j*3:4+j*3] for j in range(a[0])))
                elif i.state == 0:
                    return None
                else:
                    raise OSError('WLAN transition %d' % i.state)
                candidates.append((key(g), name, ssid, off))
            match = [item for item in candidates if item[2] == target]
            if len(match) == 1:
                return match[0]
            if len(candidates) == 1:
                return candidates[0]
            raise OSError('ambiguous primary WLAN')

    def visible(self, guid, target):
        g = Guid.from_buffer_copy(uuid.UUID(guid).bytes_le)
        with self.lock, allocated(api.WlanGetAvailableNetworkList, self.handle,
                                  c.byref(g), 0, None) as p:
            return any(n.ssid.name() == target for n in rows(p, Network))

"""Local header accounting. Never take device paths or capture expressions from HTTP."""

import ctypes as c
import hashlib
import ipaddress
import os
import re
import socket
import struct
import time
from pathlib import Path

import psutil


def usable(raw):
    addr = ipaddress.ip_address(raw)
    return not (
        addr.is_loopback
        or addr.is_unspecified
        or addr.is_multicast
        or addr.is_link_local
        or raw == b"\xff" * 4
    )


def decode(frame, local):
    """Ethernet IPv4/IPv6 TCP/UDP. Omit fragments, extension chains and unrelated peers."""
    if len(frame) < 14:
        return None
    eth = frame[12:14]
    start = 14
    if eth in (b"\x81\x00", b"\x88\xa8"):
        eth = frame[16:18]
        start = 18
    p = frame[start:]
    if eth == b"\x08\x00" and len(p) >= 20 and p[0] >> 4 == 4:
        offset = (p[0] & 15) * 4
        if offset < 20 or int.from_bytes(p[6:8], "big") & 0x3FFF:
            return None
        proto, src, dst = p[9], p[12:16], p[16:20]
    elif eth == b"\x86\xdd" and len(p) >= 40 and p[0] >> 4 == 6:
        proto, src, dst, offset = p[6], p[8:24], p[24:40], 40
    else:
        return None
    if proto not in (6, 17) or len(p) < offset + 4:
        return None
    sport, dport = struct.unpack_from("!HH", p, offset)
    if (src in local) == (dst in local):
        return None
    incoming = dst in local
    peer, port = (src, sport) if incoming else (dst, dport)
    if not port or not usable(peer):
        return None
    return peer, ("TCP" if proto == 6 else "UDP"), port, incoming


DLL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/Npcap/wpcap.dll"


def adapters():
    if os.name != "nt" or not DLL.is_file():
        return []
    import winreg

    devices = []
    stats = psutil.net_if_stats()
    hosts = psutil.net_if_addrs()
    root = r"SYSTEM\CurrentControlSet\Control\Network\{4D36E972-E325-11CE-BFC1-08002BE10318}"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as base:
        for i in range(winreg.QueryInfoKey(base)[0]):
            try:
                guid = winreg.EnumKey(base, i)
                if not re.fullmatch(r"\{[0-9a-fA-F-]{36}\}", guid):
                    continue
                with winreg.OpenKey(base, guid + r"\Connection") as conn:
                    label = winreg.QueryValueEx(conn, "Name")[0]
                if label not in stats or not stats[label].isup:
                    continue
                local = {
                    ipaddress.ip_address(x.address.split("%")[0]).packed
                    for x in hosts[label]
                    if x.family in (socket.AF_INET, socket.AF_INET6)
                }
                if any(usable(addr) for addr in local):
                    devices.append(
                        (hashlib.sha256(guid.encode()).hexdigest()[:16], label, guid, local)
                    )
            except (KeyError, OSError, ValueError):
                continue
    return sorted(
        devices, key=lambda row: (not row[1].lower().startswith(("wi-fi", "ethernet")), row[1])
    )


def options():
    try:
        rows = adapters()
    except (OSError, psutil.Error):
        rows = []
    return [{"key": key, "label": name, "mode": "packets"} for key, name, _, _ in rows] + [
        {"key": "tcp", "label": "TCP connections", "mode": "sockets"}
    ]


class Header(c.Structure):
    _fields_ = [
        ("sec", c.c_int32),
        ("usec", c.c_int32),
        ("caplen", c.c_uint32),
        ("size", c.c_uint32),
    ]


class Packets:
    mode = "packets"

    def __init__(self, label, guid, local):
        self.label = label
        self.local = local
        self.handle = None
        self.lib = lib = c.CDLL(str(DLL))
        ptr = c.c_void_p
        string = c.c_char_p
        integer = c.c_int
        for name, returns, args in [
            ("pcap_open_live", ptr, [string, integer, integer, integer, string]),
            ("pcap_setnonblock", integer, [ptr, integer, string]),
            ("pcap_datalink", integer, [ptr]),
            ("pcap_next_ex", integer, [ptr, c.POINTER(c.POINTER(Header)), c.POINTER(ptr)]),
            ("pcap_stats", integer, [ptr, ptr]),
            ("pcap_close", None, [ptr]),
        ]:
            f = getattr(lib, name)
            f.argtypes = args
            f.restype = returns
        err = c.create_string_buffer(256)
        device = (r"\Device\NPF_" + guid).encode("ascii")
        self.handle = lib.pcap_open_live(device, 78, 0, 50, err)
        if not self.handle:
            raise PermissionError()
        if lib.pcap_datalink(self.handle) != 1 or lib.pcap_setnonblock(self.handle, 1, err) != 0:
            self.close()
            raise OSError()

    def read(self, emit):
        head = c.POINTER(Header)()
        data = c.c_void_p()
        end = time.monotonic() + 0.06
        while time.monotonic() < end:
            mode = self.lib.pcap_next_ex(self.handle, c.byref(head), c.byref(data))
            if mode == 0:
                break
            if mode < 0:
                raise OSError()
            packet = decode(c.string_at(data, min(head.contents.caplen, 78)), self.local)
            if packet:
                emit(*packet, head.contents.size)
        stats = (c.c_uint32 * 16)()
        return int(stats[1]) if self.lib.pcap_stats(self.handle, stats) == 0 else None

    def close(self):
        if self.handle:
            self.lib.pcap_close(self.handle)
            self.handle = None


class Connections:
    mode = "sockets"
    label = "TCP connections"

    def __init__(self):
        self.last = set()
        self.next_poll = 0

    def read(self, emit):
        if time.monotonic() < self.next_poll:
            return
        self.next_poll = time.monotonic() + 1
        current = set()
        for conn in psutil.net_connections(kind="tcp"):
            if not conn.raddr or conn.status != "ESTABLISHED":
                continue
            peer = ipaddress.ip_address(conn.raddr.ip.split("%")[0]).packed
            if not usable(peer):
                continue
            signature = (conn.laddr, conn.raddr)
            if signature not in self.last:
                emit(peer, "TCP", conn.raddr.port, False, 0)
            current.add(signature)
        self.last = current
        return

    def close(self):
        self.last.clear()


def open_device(key):
    if key == "tcp":
        return Connections()
    for token, label, guid, local in adapters():
        if key == token:
            return Packets(label, guid, local)
    raise ValueError("Adapter unavailable")

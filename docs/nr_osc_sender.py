#!/usr/bin/env python3
"""REVIEW ONLY: known broken sender; see ENGINE-9-10-REVIEW.md.

NR OSC test sender/listener for the UZDoom Null Run fork.

Stdlib only. Talks to the engine's /nr event bus (see docs/osc-event-bus.md).

Examples:
  python3 nr_osc_sender.py --port 23456 --event flashlight 1 200 0
  python3 nr_osc_sender.py --port 23456 --cvar sv_gravity 800
  python3 nr_osc_sender.py --port 23456 --clock tempo 120
  python3 nr_osc_sender.py --port 23456 --clock transport start
  python3 nr_osc_sender.py --listen 23456            # print inbound events
  python3 nr_osc_sender.py --port 23456 --clock-beats 100 0.5  # 100 beats at 120 bpm
"""

import argparse
import socket
import struct
import sys
import time


def pad4(b):
    return b + b"\x00" * ((4 - len(b) % 4) % 4)


def pack_message(addr, types, args):
    """Pack one OSC message: <addr> <,types> <args...>."""
    out = pad4(addr.encode("utf-8"))
    out += pad4(b"," + types.encode("ascii"))
    for t, a in zip(types, args):
        if t == "i":
            out += struct.pack(">i", int(a))
        elif t == "f":
            out += struct.pack(">f", float(a))
        elif t == "s":
            out += pad4(str(a).encode("utf-8") + b"\x00")
        else:
            raise ValueError("unsupported type %r" % t)
    return out


def parse_message(data):
    """Parse one OSC message; returns (addr, types, args) or None if malformed."""
    if len(data) < 12 or data[0:1] not in (b"/", b"#"):
        return None
    pos = data.index(b"\x00")
    addr = data[:pos].decode("utf-8", "replace")
    pos = (pos + 4) & ~3
    if pos >= len(data) or data[pos:pos + 1] != b",":
        return None
    pos += 1
    tend = data.index(b"\x00", pos)
    types = data[pos:tend].decode("ascii", "replace")
    pos = (tend + 4) & ~3
    args = []
    for t in types:
        if t == "i":
            args.append(struct.unpack(">i", data[pos:pos + 4])[0])
            pos += 4
        elif t == "f":
            args.append(struct.unpack(">f", data[pos:pos + 4])[0])
            pos += 4
        elif t == "s":
            end = data.index(b"\x00", pos)
            args.append(data[pos:end].decode("utf-8", "replace"))
            pos = (end + 4) & ~3
        else:
            return None
    return addr, types, args


def send_one(sock, target, addr, types, args):
    sock.sendto(pack_message(addr, types, args), target)


def main(argv):
    p = argparse.ArgumentParser(description="NR OSC test client")
    p.add_argument("--port", type=int, default=0, help="engine nr_osc_port")
    p.add_argument("--listen", type=int, default=0,
                   help="listen on this port and print inbound messages")
    p.add_argument("--cvar", nargs=2, metavar=("NAME", "VALUE"))
    p.add_argument("--event", nargs="+", metavar=("NAME", "A1", "A2", "A3"))
    p.add_argument("--clock", nargs="+", metavar=("SUB", "ARG"))
    p.add_argument("--clock-beats", nargs=2, type=float, metavar=("N", "INTERVAL"))
    p.add_argument("--malformed", action="store_true",
                   help="send malformed packets (negative test)")
    p.add_argument("--flood", type=int, default=0, metavar="N",
                   help="send N garbage packets as fast as possible (negative test)")
    args = p.parse_args(argv)

    if args.listen:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(("127.0.0.1", args.listen))
        print("listening on 127.0.0.1:%d" % args.listen)
        try:
            while True:
                data, peer = s.recvfrom(2048)
                msg = parse_message(data)
                if msg:
                    print("%s %s %r" % (msg[0], msg[1], msg[2]))
                else:
                    print("<malformed packet from %s>" % (peer,))
        except KeyboardInterrupt:
            print("stopped")
        return 0

    if args.port <= 0:
        p.error("--port (the engine's nr_osc_port) is required for sending")

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    target = ("127.0.0.1", args.port)

    if args.cvar:
        name, value = args.cvar
        if value.lstrip("-").isdigit():
            send_one(s, target, "/nr/cvar/" + name, "i", [int(value)])
        else:
            try:
                send_one(s, target, "/nr/cvar/" + name, "f", [float(value)])
            except ValueError:
                send_one(s, target, "/nr/cvar/" + name, "s", [value])
        print("sent cvar %s = %s" % (name, value))
        return 0

    if args.event:
        name = args.event[0]
        nums = []
        for a in args.event[1:4]:
            nums.append(int(float(a)))
        nums += [0] * (3 - len(nums))
        send_one(s, target, "/nr/event/" + name, "iii", nums)
        print("sent event %s %s" % (name, nums))
        return 0

    if args.clock:
        sub, arg = args.clock[0], " ".join(args.clock[1:])
        if sub == "transport":
            if arg in ("1", "start"):
                send_one(s, target, "/nr/clock/transport", "i", [1])
            elif arg in ("0", "stop"):
                send_one(s, target, "/nr/clock/transport", "i", [0])
            else:
                send_one(s, target, "/nr/clock/transport", "s", [arg])
        elif sub in ("bar", "beatsperbar"):
            send_one(s, target, "/nr/clock/" + sub, "i", [int(arg)])
        else:  # tempo, phase, beat
            send_one(s, target, "/nr/clock/" + sub, "f", [float(arg)])
        print("sent clock %s %s" % (sub, arg))
        return 0

    if args.clock_beats:
        n, interval = args.clock_beats
        send_one(s, target, "/nr/clock/tempo", "f", [120.0])
        send_one(s, target, "/nr/clock/transport", "i", [1])
        for i in range(int(n)):
            send_one(s, target, "/nr/clock/beat", "f", [float(i)])
            time.sleep(interval)
        return 0

    if args.malformed:
        bad = [
            b"",                                  # too short
            b"#bundle\x00\x00",                   # bundles are rejected
            b"/nr/\x00,\x00\x00\x00\x00",         # empty sub-address
            b"/nr/cvar/sv_gravity\x00,i\x00",     # truncated arg
            b"/nr/event/x\x00,iiiiiiiii\x00",     # too many types
            b"/x\x00,\x00\x00\x00",               # outside the whitelist
        ]
        for b in bad:
            s.sendto(b, target)
            print("sent malformed packet: %r" % b)
        return 0

    if args.flood > 0:
        garbage = b"\x00" * 2048
        for i in range(args.flood):
            s.sendto(garbage, target)
        print("sent %d garbage packets" % args.flood)
        return 0

    p.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small OSC v2 reference client. One ephemeral loopback socket owns replies.
Example: python3 nr_osc_monitor.py --port ENGINE_PORT --events 63
Optionally forward the received wire messages to a Pd/Rack receiver with
--forward-port RECEIVER_PORT. No audio device, launcher, or engine config is opened.
"""
import argparse
import datetime
import json
import math
import select
import socket
import struct
import time


def osc_string(text):
    data = text.encode('ascii') + b'\0'
    return data + b'\0' * (-len(data) % 4)


def encode(address, *args):
    return (osc_string(address) + osc_string(',' + ''.join(t for t, _ in args)) +
            b''.join(osc_string(v) if t == 's' else struct.pack('>' + t, v) for t, v in args))


def decode(data):
    """Reject malformed input without taking down a live listener."""
    def text(offset):
        end = data.index(0, offset)
        padded = offset + ((end - offset + 4) & ~3)
        value = data[offset:end]
        if padded > len(data) or any(data[end:padded]) or any(c < 32 or c > 126 for c in value):
            raise ValueError('noncanonical string')
        return value.decode('ascii'), padded
    try:
        address, offset = text(0)
        tags, offset = text(offset)
        if not address.startswith('/') or not tags.startswith(',') or len(tags) > 13:
            return None
        values = []
        for tag in tags[1:]:
            if tag == 's':
                value, offset = text(offset)
            elif tag in 'if':
                value = struct.unpack_from('>' + tag, data, offset)[0]
                offset += 4
                if tag == 'f' and not math.isfinite(value):
                    return None
            else:
                return None
            values.append(value)
        return (address, tags[1:], values) if offset == len(data) else None
    except (ValueError, UnicodeError, struct.error):
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, required=True, help='engine nr_osc_port, loopback only')
    parser.add_argument('--listen-port', type=int, default=0, help='0 chooses an ephemeral reply port')
    parser.add_argument('--forward-port', type=int, help='optional loopback Pd/Rack destination')
    parser.add_argument('--events', type=int, default=55, help='mask 0..63; 55 excludes chatty state events')
    parser.add_argument('--hz', type=float, default=4, help='status/clock queries per second, 0.1..10')
    parser.add_argument('--duration', type=float, default=0, help='seconds; 0 runs until Ctrl-C')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535 or not 0 <= args.listen_port <= 65535:
        parser.error('port must be 1..65535; listen-port may also be 0')
    if args.forward_port is not None and not 1 <= args.forward_port <= 65535:
        parser.error('forward-port must be 1..65535')
    if not 0 <= args.events <= 63 or not .1 <= args.hz <= 10 or args.duration < 0:
        parser.error('invalid events, hz, or duration range')
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1', args.listen_port))
        destination = ('127.0.0.1', args.port)
        def send(address, *values):
            sock.sendto(encode(address, *values), destination)
        start = next_query = time.monotonic()
        print(json.dumps({'listening': sock.getsockname(), 'engine': destination}), flush=True)
        send('/nr/hello')
        send('/nr/subscribe')
        send('/nr/cvar/nr_osc_events', ('i', args.events))
        try:
            while not args.duration or time.monotonic() - start < args.duration:
                now = time.monotonic()
                if now >= next_query:
                    send('/nr/status')
                    next_query = now + 1 / args.hz
                if not select.select([sock], [], [], min(.1, max(0, next_query - now)))[0]:
                    continue
                data, peer = sock.recvfrom(65535)
                if peer != destination:
                    continue
                message = decode(data)
                if message is None:
                    continue
                address, tags, values = message
                row = {'time': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       'monotonic': time.monotonic(), 'address': address, 'types': tags, 'args': values}
                if address == '/nr/status' and tags == 'iiiiiiiff':
                    flags = values[6]
                    row['clock'] = {'beat': values[7], 'bpm': values[8], 'running': bool(flags & 1),
                                    'external': bool(flags & 2)}
                print(json.dumps(row, allow_nan=False), flush=True)
                if args.forward_port:
                    sock.sendto(data, ('127.0.0.1', args.forward_port))
        except KeyboardInterrupt:
            pass
        finally:
            send('/nr/unsubscribe')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

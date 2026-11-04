// REVIEW ONLY: disabled; see ENGINE-9-10-REVIEW.md. Do not register or run.
/*
** nr_osc.cpp
**
** See nr_osc.h. Minimal OSC 1.0 subset: one message per datagram,
** argument types i (int32), f (float32) and s (string). No bundles,
** no timetags, no blobs. Everything is bounded and validated; malformed
** packets are dropped and reported (throttled).
**
**---------------------------------------------------------------------------
**
** Copyright 2025-2026 UZDoom Maintainers and Contributors
**
** SPDX-License-Identifier: GPL-3.0-or-later
**
**---------------------------------------------------------------------------
*/

#include "nr_osc.h"
#include "nr_clock.h"

#include "actor.h"
#include "c_console.h"
#include "c_cvars.h"
#include "d_player.h"
#include "events.h"
#include "gamestate.h"
#include "g_levellocals.h"
#include "i_net.h"
#include "i_time.h"
#include "printf.h"
#include "info.h"
#include "r_defs.h"
#include "vm.h"

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <winsock2.h>
#include <ws2tcpip.h>
typedef SOCKET NRSocket;
constexpr NRSocket NR_INVALID_SOCKET = INVALID_SOCKET;
typedef int nrsocklen_t;
#else
#include <arpa/inet.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
typedef int NRSocket;
constexpr NRSocket NR_INVALID_SOCKET = -1;
typedef socklen_t nrsocklen_t;
#endif

#include <algorithm>
#include <cmath>

EXTERN_CVAR(Int, nr_osc_port);

CVARD(Int, nr_osc_send_port, 0, 0,
	"Fixed port to send NR OSC events to. 0 replies to the most recent sender.");
CVARD(Int, nr_osc_events, 0, CVAR_ARCHIVE,
	"Bitmask of outbound game events: 1 map_load, 2 kill, 4 player_damage, 8 state, 16 room_enter, 32 player_died.");
CVARD(Bool, nr_osc_debug, false, 0,
	"Log every NR OSC packet received and sent.");

// Fixed bounds: packets per frame, messages dispatched per frame and
// outbound messages per frame. Everything beyond a cap is dropped.
static constexpr size_t NR_OSC_MAX_PACKET = 2048;
static constexpr int NR_OSC_MAX_ARGS = 8;
static constexpr size_t NR_OSC_MAX_ADDR = 255;
static constexpr int NR_OSC_MAX_PACKETS_PER_FRAME = 64;
static constexpr int NR_OSC_MAX_EVENTS_PER_FRAME = 32;
static constexpr int NR_OSC_MAX_OUT_PER_FRAME = 256;

static NRSocket Sock = NR_INVALID_SOCKET;
static bool haveSender = false;
static sockaddr_in senderAddr;
static double lastOpenAttemptMs = 0.0;
static double lastWarnMs = 0.0;

static int framePackets = 0;
static int frameEvents = 0;
static int frameOut = 0;

static void NRWarn(const char* msg)
{
	double now = I_msTimeF();
	if (now - lastWarnMs >= 1000.0)
	{
		lastWarnMs = now;
		Printf(TEXTCOLOR_YELLOW "NR_OSC: %s\n", msg);
	}
}

//----------------------------------------------------------------------------
//
// Socket
//
//----------------------------------------------------------------------------

static void EnsureSocket()
{
	if (Sock != NR_INVALID_SOCKET) return;
	int port = (int)nr_osc_port;
	if (port <= 0 || port > 65535) return;

	double now = I_msTimeF();
	if (now - lastOpenAttemptMs < 1000.0) return; // retry at most once a second
	lastOpenAttemptMs = now;
#ifdef _WIN32
	static bool winsockStarted = false;
	if (!winsockStarted)
	{
		WSADATA data;
		if (WSAStartup(MAKEWORD(2, 2), &data) != 0)
		{
			NRWarn("WSAStartup failed; OSC bus disabled");
			return;
		}
		winsockStarted = true;
	}
#endif

	NRSocket s = socket(AF_INET, SOCK_DGRAM, 0);
	if (s == NR_INVALID_SOCKET)
	{
		NRWarn("could not create UDP socket; OSC bus disabled");
		return;
	}

	sockaddr_in addr;
	memset(&addr, 0, sizeof(addr));
	addr.sin_family = AF_INET;
	addr.sin_port = htons((u_short)port);
	addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK); // 127.0.0.1 ONLY

	if (bind(s, (const sockaddr*)&addr, sizeof(addr)) != 0)
	{
#ifdef _WIN32
		closesocket(s);
#else
		close(s);
#endif
		NRWarn("could not bind 127.0.0.1 OSC port (in use?); OSC bus disabled");
		return;
	}

	// Non-blocking: the poll loop must never stall a frame.
#ifdef _WIN32
	u_long one = 1;
	ioctlsocket(s, FIONBIO, &one);
#else
	int flags = fcntl(s, F_GETFL, 0);
	fcntl(s, F_SETFL, flags | O_NONBLOCK);
#endif

	Sock = s;
	if (nr_osc_debug)
		Printf("NR_OSC: listening on 127.0.0.1:%d\n", port);
}

static void CloseSocket()
{
	if (Sock == NR_INVALID_SOCKET) return;
#ifdef _WIN32
	closesocket(Sock);
#else
	close(Sock);
#endif
	Sock = NR_INVALID_SOCKET;
	haveSender = false;
}

static void NrOscPortChanged(FIntCVar& self)
{
	CloseSocket();
	if ((int)self < 0 || (int)self > 65535)
	{
		Printf(TEXTCOLOR_YELLOW "NR_OSC: nr_osc_port must be 0..65535\n");
	}
}

CUSTOM_CVAR(Int, nr_osc_port, 0, 0)
{
	NrOscPortChanged(self);
}

//----------------------------------------------------------------------------
//
// OSC wire helpers (bounded, no allocation)
//
//----------------------------------------------------------------------------

static uint32_t ReadBE32(const uint8_t* p)
{
	return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | uint32_t(p[3]);
}

static void WriteBE32(uint8_t* p, uint32_t v)
{
	p[0] = uint8_t(v >> 24);
	p[1] = uint8_t(v >> 16);
	p[2] = uint8_t(v >> 8);
	p[3] = uint8_t(v);
}

static float ReadBEFloat(const uint8_t* p)
{
	union { uint32_t i; float f; } u;
	u.i = ReadBE32(p);
	return u.f;
}

static size_t Pad4(size_t v)
{
	return (v + 4) & ~size_t(3);
}

struct NR_OSC_Message
{
	const char* addr;				// points into the packet buffer
	char types[NR_OSC_MAX_ARGS + 1];	// NUL-terminated typetag (without comma)
	int nargs;
	int32_t i[NR_OSC_MAX_ARGS];
	double f[NR_OSC_MAX_ARGS];
	const char* s[NR_OSC_MAX_ARGS];	// points into the packet buffer
};

// Parses one OSC message from a datagram. The buffer is assumed to have a
// NUL byte at buf[n] (the poll loop guarantees this).
static bool ParsePacket(const uint8_t* buf, size_t n, NR_OSC_Message& out)
{
	memset(&out, 0, sizeof(out));
	if (n < 12) return false;
	if (buf[0] == '#') return false;	// bundles are not supported
	if (buf[0] != '/') return false;

	// Address pattern.
	size_t p = 0;
	while (p < n && buf[p] != 0)
	{
		unsigned char c = buf[p];
		if (c < 32 || c > 126) return false;
		p++;
	}
	if (p == 0 || p > NR_OSC_MAX_ADDR) return false;
	out.addr = (const char*)buf;
	p = Pad4(p);
	if (p >= n) return false;

	// Typetag.
	if (buf[p] != ',') return false;
	p++;
	int nargs = 0;
	while (p < n && buf[p] != 0)
	{
		char c = (char)buf[p];
		if (nargs >= NR_OSC_MAX_ARGS) return false;
		if (c != 'i' && c != 'f' && c != 's') return false;
		out.types[nargs++] = c;
		p++;
	}
	if (p >= n || buf[p] != 0) return false;
	out.types[nargs] = 0;
	p = Pad4(p);

	// Arguments.
	for (int i = 0; i < nargs; i++)
	{
		char c = out.types[i];
		if (c == 'i')
		{
			if (p + 4 > n) return false;
			out.i[i] = (int32_t)ReadBE32(buf + p);
			p += 4;
		}
		else if (c == 'f')
		{
			if (p + 4 > n) return false;
			out.f[i] = (double)ReadBEFloat(buf + p);
			p += 4;
		}
		else
		{
			size_t slen = 0;
			while (p + slen < n && buf[p + slen] != 0) slen++;
			if (p + slen >= n) return false;	// unterminated string
			out.s[i] = (const char*)(buf + p);
			p = Pad4(p + slen + 1);
		}
	}
	out.nargs = nargs;
	return true;
}

//----------------------------------------------------------------------------
//
// Outbound
//
//----------------------------------------------------------------------------

struct NR_OSC_OutArg
{
	int32_t i;
	double f;
	const char* s;
};

static uint8_t OutPacket[NR_OSC_MAX_PACKET];
static size_t OutPos;

static bool OutStr(const char* s)
{
	size_t len = strlen(s);
	if (OutPos + len + 1 > NR_OSC_MAX_PACKET) return false;
	memcpy(OutPacket + OutPos, s, len + 1);
	OutPos += len + 1;
	return true;
}

static bool OutPad()
{
	size_t aligned = Pad4(OutPos);
	if (aligned > NR_OSC_MAX_PACKET) return false;
	memset(OutPacket + OutPos, 0, aligned - OutPos);
	OutPos = aligned;
	return true;
}

static bool OutI32(int32_t v)
{
	if (OutPos + 4 > NR_OSC_MAX_PACKET) return false;
	WriteBE32(OutPacket + OutPos, (uint32_t)v);
	OutPos += 4;
	return true;
}

static bool OutF32(float v)
{
	union { uint32_t i; float f; } u;
	u.f = v;
	return OutI32((int32_t)u.i);
}

// Sends one OSC message. The target is the most recent inbound sender
// (reply-to-sender), or nr_osc_send_port when set. Drops silently when
// there is nothing to send to, over budget, or when it would not fit.
static void SendOSC(const char* addr, const char* types, const NR_OSC_OutArg* args, int nargs)
{
	if (Sock == NR_INVALID_SOCKET) return;
	if (frameOut >= NR_OSC_MAX_OUT_PER_FRAME) return;
	if (!haveSender) return;

	OutPos = 0;
	if (!OutStr(addr) || !OutPad()) return;

	char typetag[NR_OSC_MAX_ARGS + 2];
	typetag[0] = ',';
	for (int i = 0; i < nargs; i++) typetag[i + 1] = types[i];
	typetag[nargs + 1] = 0;
	if (!OutStr(typetag) || !OutPad()) return;

	for (int i = 0; i < nargs; i++)
	{
		char c = types[i];
		if (c == 'i' && !OutI32(args[i].i)) return;
		else if (c == 'f' && !OutF32((float)args[i].f)) return;
		else if (c == 's' && !OutStr(args[i].s ? args[i].s : "")) return;
	}

#ifdef _WIN32
	int sent = sendto(Sock, (const char*)OutPacket, (int)OutPos, 0, (const sockaddr*)&senderAddr, sizeof(senderAddr));
#else
	ssize_t sent = sendto(Sock, OutPacket, OutPos, 0, (const sockaddr*)&senderAddr, sizeof(senderAddr));
#endif
	if (sent < 0) return;

	frameOut++;
	if (nr_osc_debug)
		Printf("NR_OSC: sent %s (%d bytes)\n", addr, (int)OutPos);
}

//----------------------------------------------------------------------------
//
// Inbound dispatch
//
//----------------------------------------------------------------------------

static bool ValidName(const char* name, bool allowDot)
{
	if (*name == 0) return false;
	size_t len = 0;
	for (const char* c = name; *c; c++, len++)
	{
		unsigned char ch = (unsigned char)*c;
		if (ch >= '0' && ch <= '9') continue;
		if (ch >= 'a' && ch <= 'z') continue;
		if (ch >= 'A' && ch <= 'Z') continue;
		if (ch == '_') continue;
		if (allowDot && ch == '.') continue;
		return false;
	}
	return len <= 63;
}

static void HandleCvar(const NR_OSC_Message& m)
{
	const char* name = m.addr + 9;	// strlen("/nr/cvar/")
	if (!ValidName(name, false))
	{
		NRWarn("rejected /nr/cvar message: bad cvar name");
		return;
	}
	if (m.nargs != 1)
	{
		NRWarn("rejected /nr/cvar message: exactly one argument expected");
		return;
	}
	FBaseCVar* cvar = FindCVar(name, nullptr);
	if (cvar == nullptr || !(cvar->GetFlags() & CVAR_NROSC))
	{
		NRWarn("rejected /nr/cvar message: cvar is not OSC-writable");
		return;
	}
	if (cvar->GetFlags() & CVAR_NOSET)
	{
		NRWarn("rejected /nr/cvar message: cvar cannot be set");
		return;
	}

	char valbuf[64];
	const char* val = valbuf;
	switch (m.types[0])
	{
	case 'i':
		mysnprintf(valbuf, sizeof(valbuf), "%d", m.i[0]);
		break;
	case 'f':
		mysnprintf(valbuf, sizeof(valbuf), "%.6g", m.f[0]);
		break;
	case 's':
		if (strlen(m.s[0]) >= sizeof(valbuf))
		{
			NRWarn("rejected /nr/cvar message: string value too long");
			return;
		}
		val = m.s[0];
		break;
	}
	cvar->CmdSet(val);
	if (nr_osc_debug)
		Printf("NR_OSC: set cvar %s = %s\n", name, val);
}

static void HandleEvent(const NR_OSC_Message& m)
{
	const char* name = m.addr + 10;	// strlen("/nr/event/")
	if (!ValidName(name, true))
	{
		NRWarn("rejected /nr/event message: bad event name");
		return;
	}
	if (gamestate != GS_LEVEL && gamestate != GS_TITLELEVEL) return;

	int a1 = 0, a2 = 0, a3 = 0;
	int got = 0;
	for (int i = 0; i < m.nargs && got < 3; i++)
	{
		int v = 0;
		if (m.types[i] == 'i') v = m.i[i];
		else if (m.types[i] == 'f') v = (int)std::lround(m.f[i]);
		else continue;	// strings are ignored for event args
		if (got == 0) a1 = v; else if (got == 1) a2 = v; else a3 = v;
		got++;
	}

	// Dispatch exactly like EventHandler.SendNetworkEvent: every registered
	// StaticEventHandler gets NetworkProcess(e) with e.Name = name.
	EventManager* em = (primaryLevel != nullptr && primaryLevel->localEventManager != nullptr)
		? primaryLevel->localEventManager
		: &staticEventManager;
	em->Console(consoleplayer, name, a1, a2, a3, false, false);
	if (nr_osc_debug)
		Printf("NR_OSC: event %s %d %d %d\n", name, a1, a2, a3);
}

static void HandleClock(const NR_OSC_Message& m)
{
	const char* sub = m.addr + 10;	// strlen("/nr/clock/")
	if (!strcmp(sub, "tempo"))
	{
		if (m.nargs == 1 && m.types[0] == 'f') NRClock::FeedTempo(m.f[0]);
		else NRWarn("rejected /nr/clock/tempo: expected one float");
	}
	else if (!strcmp(sub, "phase"))
	{
		if (m.nargs == 1 && m.types[0] == 'f') NRClock::FeedPhase(m.f[0]);
		else NRWarn("rejected /nr/clock/phase: expected one float (0..1)");
	}
	else if (!strcmp(sub, "beat"))
	{
		if (m.nargs == 1 && m.types[0] == 'f') NRClock::FeedBeat(m.f[0]);
		else NRWarn("rejected /nr/clock/beat: expected one float");
	}
	else if (!strcmp(sub, "bar"))
	{
		if (m.nargs == 1 && m.types[0] == 'i') NRClock::FeedBar(m.i[0]);
		else NRWarn("rejected /nr/clock/bar: expected one int");
	}
	else if (!strcmp(sub, "transport"))
	{
		if (m.nargs == 1 && m.types[0] == 'i') NRClock::FeedTransport(m.i[0] != 0);
		else if (m.nargs == 1 && m.types[0] == 's')
		{
			if (!strcmp(m.s[0], "start") || !strcmp(m.s[0], "1")) NRClock::FeedTransport(true);
			else if (!strcmp(m.s[0], "stop") || !strcmp(m.s[0], "0")) NRClock::FeedTransport(false);
			else NRWarn("rejected /nr/clock/transport: use start/stop or 1/0");
		}
		else NRWarn("rejected /nr/clock/transport: expected int or string");
	}
	else if (!strcmp(sub, "beatsperbar"))
	{
		if (m.nargs == 1 && m.types[0] == 'i') NRClock::SetBeatsPerBar(m.i[0]);
		else NRWarn("rejected /nr/clock/beatsperbar: expected one int");
	}
	else
	{
		NRWarn("rejected message: unknown /nr/clock address");
	}
}

static void Dispatch(const NR_OSC_Message& m, const sockaddr_in& from)
{
	// Remember the sender for replies.
	haveSender = true;
	senderAddr = from;

	int sendport = (int)nr_osc_send_port;
	if (sendport > 0 && sendport <= 65535)
	{
		senderAddr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
		senderAddr.sin_port = htons((u_short)sendport);
	}

	if (!strncmp(m.addr, "/nr/cvar/", 9)) HandleCvar(m);
	else if (!strncmp(m.addr, "/nr/event/", 10)) HandleEvent(m);
	else if (!strncmp(m.addr, "/nr/clock/", 10)) HandleClock(m);
	else NRWarn("rejected message: address outside the whitelisted /nr space");
}

//----------------------------------------------------------------------------
//
// Poll (called once per frame from D_DoomLoop)
//
//----------------------------------------------------------------------------

void NR_OSC_Poll()
{
	EnsureSocket();
	if (Sock == NR_INVALID_SOCKET) return;

	framePackets = 0;
	frameEvents = 0;
	frameOut = 0;

	uint8_t buf[NR_OSC_MAX_PACKET + 1];

	for (;;)
	{
		if (framePackets >= NR_OSC_MAX_PACKETS_PER_FRAME)
		{
			NRWarn("per-frame inbound packet cap reached; dropping the rest");
			break;
		}
		sockaddr_in from;
		nrsocklen_t fromlen = sizeof(from);
#ifdef _WIN32
		int n = recvfrom(Sock, (char*)buf, NR_OSC_MAX_PACKET, 0, (sockaddr*)&from, &fromlen);
#else
		ssize_t n = recvfrom(Sock, buf, NR_OSC_MAX_PACKET, 0, (sockaddr*)&from, &fromlen);
#endif
		if (n <= 0) break;	// no more data (non-blocking)
		framePackets++;
		buf[n] = 0;			// guarantee the NUL the parser relies on

		NR_OSC_Message m;
		if (ParsePacket(buf, (size_t)n, m))
		{
			if (frameEvents >= NR_OSC_MAX_EVENTS_PER_FRAME)
			{
				NRWarn("per-frame event cap reached; dropping the rest");
				continue;
			}
			frameEvents++;
			if (nr_osc_debug)
				Printf("NR_OSC: got %s (%d args)\n", m.addr, m.nargs);
			Dispatch(m, from);
		}
		else
		{
			NRWarn("dropped malformed OSC packet");
		}
	}
}

//----------------------------------------------------------------------------
//
// Outbound game events
//
//----------------------------------------------------------------------------

static bool PrimaryLevelCheck(FLevelLocals* level)
{
	return level != nullptr && level == primaryLevel;
}

void NR_OSC_MapLoaded(FLevelLocals* level)
{
	if (!PrimaryLevelCheck(level)) return;
	if (!((int)nr_osc_events & NREV_MAPLOAD)) return;
	NR_OSC_OutArg args[1];
	args[0].s = level->MapName.GetChars();
	SendOSC("/nr/game/map_load", "s", args, 1);
}

void NR_OSC_ThingDied(AActor* actor, AActor* inflictor)
{
	(void)inflictor;
	if (!PrimaryLevelCheck(actor->Level)) return;
	if (actor->player != nullptr) return;	// players go through PlayerDied
	if (!((int)nr_osc_events & NREV_KILL)) return;
	NR_OSC_OutArg args[2];
	args[0].s = actor->GetClass()->TypeName.GetChars();
	args[1].i = actor->tid;
	SendOSC("/nr/game/kill", "si", args, 2);
}

void NR_OSC_PlayerDamaged(AActor* actor, AActor* source, int damage, FName mod)
{
	(void)source;
	if (!PrimaryLevelCheck(actor->Level)) return;
	if (actor->player == nullptr) return;
	if (!((int)nr_osc_events & NREV_PLAYERDAMAGE)) return;
	NR_OSC_OutArg args[3];
	args[0].i = actor->Level->PlayerNum(actor->player);
	args[1].i = damage;
	args[2].s = mod.GetChars();
	SendOSC("/nr/game/player_damage", "iis", args, 3);
}

void NR_OSC_PlayerDied(int playernum)
{
	if (primaryLevel == nullptr) return;
	if (!((int)nr_osc_events & NREV_PLAYERDIED)) return;
	NR_OSC_OutArg args[1];
	args[0].i = playernum;
	SendOSC("/nr/game/player_died", "i", args, 1);
}

void NR_OSC_StateChanged(AActor* actor, FState* state)
{
	if (!PrimaryLevelCheck(actor->Level)) return;
	if (!((int)nr_osc_events & NREV_STATE)) return;
	if (state == nullptr) return;
	FString statename = FState::StaticGetStateName(state, actor->GetClass());
	NR_OSC_OutArg args[3];
	args[0].s = actor->GetClass()->TypeName.GetChars();
	args[1].i = actor->tid;
	args[2].s = statename.GetChars();
	SendOSC("/nr/game/state", "sis", args, 3);
}

void NR_OSC_RoomEntered(player_t* player)
{
	if (primaryLevel == nullptr) return;
	if (player == nullptr || player->mo == nullptr) return;
	if (player->mo->Level != primaryLevel) return;
	if (!((int)nr_osc_events & NREV_ROOM)) return;

	int pnum = primaryLevel->PlayerNum(player);
	if (pnum < 0 || pnum >= MAXPLAYERS) return;
	static const sector_t* lastRoomSector[MAXPLAYERS];
	sector_t* sec = player->mo->Sector;
	if (sec == nullptr || lastRoomSector[pnum] == sec) return;
	lastRoomSector[pnum] = sec;

	NR_OSC_OutArg args[2];
	args[0].i = pnum;
	args[1].i = sec->Index();
	SendOSC("/nr/game/room_enter", "ii", args, 2);
}

void NR_OSC_SendScriptEvent(const char* name, int a1, int a2, int a3)
{
	if (!ValidName(name, true))
	{
		NRWarn("NR_OSC.SendEvent: bad event name");
		return;
	}
	NR_OSC_OutArg args[3];
	args[0].i = a1;
	args[1].i = a2;
	args[2].i = a3;
	char addr[80];
	mysnprintf(addr, sizeof(addr), "/nr/script/%s", name);
	SendOSC(addr, "iii", args, 3);
}

//==========================================================================
//
// ZScript interface (struct NR_OSC in wadsrc/static/zscript/engine/nr_osc.zs)
//
//==========================================================================

DEFINE_ACTION_FUNCTION_NATIVE0(_NR_OSC, SendEvent, nullptr)
{
	PARAM_PROLOGUE;
	PARAM_STRING(name);
	PARAM_INT(a1);
	PARAM_INT(a2);
	PARAM_INT(a3);
	NR_OSC_SendScriptEvent(name.GetChars(), a1, a2, a3);
	return 0;
}

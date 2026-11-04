// REVIEW ONLY: disabled; see ENGINE-9-10-REVIEW.md. Do not register or run.
// NR OSC example handler.
//
// Drop this into a mod's zscript (it is NOT part of the engine build) and
// register it from MAPINFO:
//
//   GameInfo { AddEventHandlers = "NR_OscExampleHandler" }
//
// Incoming OSC messages /nr/event/<name> arrive in NetworkProcess with
// e.Name = <name> and e.Args[0..2] = the first three numeric arguments.
// The example drives sector-tagged lights from the tracker:
//
//   /nr/event/light      i 1  i <tag>  i <level>   set light of tag to level
//   /nr/event/light      i 0  i <tag>  i 0         turn it off
//   /nr/event/pulse_tag  i <tag>                    pulse this tag on the bar
//   /nr/event/clock_now                             reply with clock_report
//
// It also uses the beat clock: the pulse follows the interpolated
// (possibly external) transport, so it stays locked to the bar.

class NR_OscExampleHandler : StaticEventHandler
{
	int pulseTag;

	override void OnRegister()
	{
		pulseTag = 0;
	}

	override void NetworkProcess(ConsoleEvent e)
	{
		if (e.Name == "light")
		{
			int tag = e.Args[1];
			int level = e.Args[2];
			SetTaggedLight(tag, e.Args[0] != 0 ? level : 0);
		}
		else if (e.Name == "pulse_tag")
		{
			pulseTag = e.Args[0];
		}
		else if (e.Name == "clock_now")
		{
			// Report the current clock state back over the bus as
			// /nr/script/clock_report iii.
			NR_OSC.SendEvent(
				"clock_report",
				NRClock.GetBar(),
				int(NRClock.GetBarBeat() * 1000),
				int(NRClock.GetTempo()));
		}
	}

	override void WorldTick()
	{
		if (pulseTag == 0)
			return;

		// A per-bar pulse: bright at the start of the bar, decaying to
		// zero by the first beat. GetBarBeat() is interpolated, so this
		// stays in phase with the external transport.
		double phase = NRClock.GetBarBeat() / NRClock.GetBeatsPerBar();
		int level = int(200 * (phase < 0.25 ? (1.0 - phase / 0.25) : 0.0));
		SetTaggedLight(pulseTag, level);
	}

	private void SetTaggedLight(int tag, int level)
	{
		if (tag <= 0)
			return;
		SectorTagIterator it = level.CreateSectorTagIterator(tag);
		int sec;
		while ((sec = it.Next()) >= 0)
			level.Sectors[sec].lightlevel = level;
	}
}

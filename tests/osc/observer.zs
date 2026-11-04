version "5.0"
class NROscTest : EventHandler
{
    override void WorldLoaded(WorldEvent e)
    {
        Console.Printf("NROSC_TEST_READY beat=%f bpb=%d", NRClock.GetBeat(), NRClock.GetBeatsPerBar());
    }
    override void NetworkProcess(ConsoleEvent e)
    {
        if (e.Name == "disable_bus")
        {
            CVar.GetCVar("nr_osc_port").SetInt(0);
            return;
        }
        if (e.Name == "burst")
        {
            let target = Actor.Spawn("DoomImp", players[consoleplayer].mo.Pos + (128, 0, 0));
            if (target)
            {
                for (int i = 0; i < 500; i++)
                {
                    if (i % 2 == 0) target.SetStateLabel("See", true);
                    else target.SetStateLabel("Spawn", true);
                }
                target.Destroy();
            }
            NR_OSC.SendEvent("burst_done", 500, 0, 0);
            return;
        }
        Console.Printf("NROSC_EVENT %s %d %d %d manual=%d player=%d", e.Name, e.Args[0], e.Args[1], e.Args[2], e.IsManual, e.Player);
        NR_OSC.SendEvent("echo", e.Args[0], e.Args[1], e.Args[2]);
    }
}

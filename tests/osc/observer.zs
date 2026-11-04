version "5.0"
class NROscTest : EventHandler
{
    override void WorldLoaded(WorldEvent e)
    {
        Console.Printf("NROSC_TEST_READY beat=%f bpb=%d", NRClock.GetBeat(), NRClock.GetBeatsPerBar());
    }
    override void NetworkProcess(ConsoleEvent e)
    {
        Console.Printf("NROSC_EVENT %s %d %d %d manual=%d player=%d", e.Name, e.Args[0], e.Args[1], e.Args[2], e.IsManual, e.Player);
        NR_OSC.SendEvent("echo", e.Args[0], e.Args[1], e.Args[2]);
    }
}

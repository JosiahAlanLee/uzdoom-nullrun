// Optional test/example mod, never included in the default load order.
// Register NRSlowLight in MAPINFO GameInfo.AddEventHandlers.
// /nr/event/flashlight iii: sector tag, target light (0..255), unused.
// One light-level unit each 4 tics; target reversals at most every 18 tics
// (below 2 Hz at the normal 35 Hz game clock). No autonomous pulse.
version "5.0"
class NRSlowLight : EventHandler
{
    int LightTag;
    int TargetLight;
    int PendingLight;
    bool HaveTarget;
    override void NetworkProcess(ConsoleEvent e)
    {
        if (e.Name != "flashlight") return;
        LightTag = e.Args[0];
        PendingLight = clamp(e.Args[1], 0, 255);
        if (!HaveTarget) TargetLight = PendingLight;
        HaveTarget = true;
        NR_OSC.SendEvent("light_target", LightTag, PendingLight, 0);
    }
    override void WorldTick()
    {
        if (!HaveTarget) return;
        if (level.Time % 18 == 0) TargetLight = PendingLight;
        if (level.Time % 4 != 0) return;
        SetTaggedLight(LightTag, TargetLight);
    }
    void SetTaggedLight(int tag, int wanted)
    {
        if (tag <= 0) return;
        let iterator = level.CreateSectorTagIterator(tag);
        int index;
        while ((index = iterator.Next()) >= 0)
        {
            let target = level.Sectors[index];
            int old = target.GetLightLevel();
            target.SetLightLevel(old + clamp(wanted - old, -1, 1));
        }
    }
}

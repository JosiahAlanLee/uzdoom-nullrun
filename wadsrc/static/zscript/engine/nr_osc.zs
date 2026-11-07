// Loopback OSC protocol v2; incoming events reach NetworkProcess.
struct NRPlate native { native static void SetDrive(double beat, double sub, bool playing, int mood); native static double GetPhase(); native static double GetSub(); }
struct NRClock native
{
    native static double GetBeat();
    native static double GetPhase();
    native static double GetBarBeat();
    native static int GetBar();
    native static double GetTempo();
    native static double GetTransportTime();
    native static int GetBeatsPerBar();
    native static bool IsRunning();
    native static bool IsExternal();
}
struct NR_OSC native
{
    native static void SendEvent(String name, int arg1 = 0, int arg2 = 0, int arg3 = 0);
}

struct NRHeavy native { native static void SetInputs(double section,double intensity,double menace,double room,double seed); native static void SetGain(double gain); native static double GetBeat(); native static bool IsPlaying(); }

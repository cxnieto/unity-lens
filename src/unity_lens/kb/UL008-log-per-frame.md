# UL008 log-per-frame: Debug.Log inside Update

`Debug.Log` builds a string, captures a stack trace and writes to the log file. It is not removed from release builds by default, so a log line in `Update` costs time and fills the player log in the shipped game.

## Fix

Log only when something changes, or route debug output through a helper marked `[System.Diagnostics.Conditional("UNITY_EDITOR")]` so calls are stripped from builds.

```csharp
using System.Diagnostics;

static class Dev
{
    [Conditional("UNITY_EDITOR")]
    public static void Log(object message) => UnityEngine.Debug.Log(message);
}
```

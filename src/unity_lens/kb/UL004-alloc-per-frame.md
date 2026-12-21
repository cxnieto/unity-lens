# UL004 alloc-per-frame: heap allocations inside Update

Every `new List<T>()`, `new T[n]`, LINQ query (`Where`, `Select`, `ToList`, ...) or interpolated string (`$"..."`) creates garbage on the managed heap. Doing it every frame makes the garbage collector run more often, which shows up as periodic frame spikes.

Structs such as `Vector3` or `Quaternion` are not heap allocations and are not flagged.

## Fix

- Keep one collection as a field and call `Clear()` before reusing it.
- Replace LINQ in hot paths with a `for` loop.
- Use the non-allocating physics APIs (`Physics.OverlapSphereNonAlloc` or the `List<T>` overloads).
- Rebuild UI strings only when the value changes:

```csharp
int lastScore = -1;

void Update()
{
    if (score == lastScore) return;
    lastScore = score;
    label.text = score.ToString();
}
```
